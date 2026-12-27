# Tests with a simulated meter: no board needed. Runs on CPython or MicroPython.
# From the micropython/ folder:  python ../tests/test_micropython.py
import sys
import time
sys.path.insert(0, '.')

if not hasattr(time, 'ticks_ms'):          # CPython
    time.ticks_ms = lambda: int(time.monotonic() * 1000)
    time.ticks_add = lambda a, b: a + b
    time.ticks_diff = lambda a, b: a - b
    time.sleep_ms = lambda ms: time.sleep(ms / 1000)
    sys.modules['micropython'] = type('M', (), {'const': staticmethod(lambda x: x)})

now = 0                                    # simulated clock: the tests never wait


class Clock:
    ticks_ms = staticmethod(lambda: now)
    ticks_add = staticmethod(lambda a, b: a + b)
    ticks_diff = staticmethod(lambda a, b: a - b)

    @staticmethod
    def sleep_ms(ms):
        global now
        now += ms


# Published frames of two meters of the same family: BLE-9901 and BLE-YC01.
A = b'\xFF\xA9\xFC\xF7\xFC\x7C\xFF\xC3\xFF\x87\xFF\xAD\xFD\xF7\xFF\x7C\xFA\xE8\x71\xFC\xA6\x56\xFE\x55'
B = (b'\xff\xa1\xfc\xfa\xf6\xfe\xff\x30\xfe\x7d\xfe\x88\xfd\x75\xff\xe0\xfa\xb8\x35\xfe'
     b'\x2d\xfe\xaa\xff\xff\xff\xff\x5f\x51')


class FakeBLE:
    """A meter that always answers with frame and records what is written to it."""
    present = True
    fail_radio = False
    frame = A
    writes = []
    activations = 0

    def active(self, on):
        if on:
            FakeBLE.activations += 1
            if FakeBLE.fail_radio:
                raise OSError(5)

    def config(self, mtu):
        assert mtu >= 32

    def irq(self, handler):
        self.handler = handler

    def gap_scan(self, ms, *args):
        if ms is not None and self.present:
            self.handler(5, (0, b'\x01\x02\x03\x04\x05\x06', 0, -60, b'\x02\x01\x06\x09\x09BLE-9908'))
        else:
            self.handler(6, ())

    def gap_connect(self, kind, addr, ms):
        self.handler(7, (0, kind, addr))

    def gattc_exchange_mtu(self, conn):
        self.handler(21, (conn, 185))

    def gattc_discover_characteristics(self, conn, start, end, uuid):
        self.handler(11, (conn, 9, 8, 0x1A, uuid))
        self.handler(12, (conn, 0))

    def gattc_read(self, conn, handle):
        assert handle == 8
        self.handler(15, (conn, handle, memoryview(self.frame)))
        self.handler(16, (conn, handle, 0))

    def gattc_write(self, conn, handle, data, mode):
        FakeBLE.writes.append((handle, bytes(data)))
        self.handler(17, (conn, handle, 0))


class FakeModule:
    BLE = FakeBLE
    UUID = staticmethod(lambda x: x)


sys.modules['bluetooth'] = FakeModule
from ble9908 import frame, link, meter
from ble9908.frame import Reading
meter.time = link.time = Clock


def rejects(call, arg):
    try:
        call(arg)
    except ValueError:
        return True
    return False


r = Reading(A)
assert (r.ph, r.ec, r.tds, r.temperature, r.battery) == (7.74, 0.361, 180, 26.2, 58)
r = Reading(B)
assert (r.ph, r.ec, r.tds, r.temperature) == (7.7, 1.162, 581, 36.7)
xor = 0
for byte in frame.descramble(B):           # on the BLE-YC01 the last byte is the XOR of the others
    xor ^= byte
assert xor == 0
for bad in (b'', A[:17], bytes(29)):
    assert rejects(Reading, bad)
# the same frame edited: other units, a frame to skip and a calibration frame
MS = b'\xff\xa9\xfc\xf7\xf4\xfe\xdd\xfb\xfb\xc3\xff\xad\xfd\xf7\xff|\xd8\xe8u\xfc\xa6V\xfeU'
MS10 = b'\xff\xa9\xfc\xf7\xfe\xfc\xff?\xff\xd7\xff\xad\xfd\xf7\xff|\xf0\xe8t\xfc\xa6V\xfeU'
IGNORE = b'\xff\xa9\xfc\xf7\xfc|\xff\xc3\xff\x87\xff\xad\xfd\xf7\xff|z\xe8q\xfc\xa6V\xfeU'
CAL = b'\xfe\xa8\xfc\xf7\xfc|\xff\xc3\xff\x87\xff\xad\xfd\xf7\xff|\xfa\xe8q\xfc\xa6V\xfeU'
r = Reading(MS)
assert (r.ec, r.tds, r.hold, r.light) == (12.88, 6440, True, False)
r = Reading(MS10)
assert (r.ec, r.tds, r.hold) == (12.9, 6400, False)
assert rejects(Reading, IGNORE) and rejects(Reading, CAL)
assert frame.set_clock(2026, 12, 27, 13, 5, 9) == b'\x0b\x02\x1a\x0c\x1b\x0d\x05\x09\x05'
assert rejects(lambda month: frame.set_clock(2026, month, 1, 0, 0, 0), 13)

# reading and backlight; this meter never obeys, so it gets light, data request, light
m = meter.BLE9908()
r = m.read()
assert r.ph == 7.74 and m.connected() and m.address == '01:02:03:04:05:06'
assert FakeBLE.writes == [] or FakeBLE.writes == [(9, b'\x01\x00')]
m.set_light(not r.light)
for _ in range(1000):
    m.update()
    Clock.sleep_ms(20)
cmd = frame.LIGHT_OFF if r.light else frame.LIGHT_ON
assert [w for w in FakeBLE.writes if w[0] == 8] == [(8, cmd), (8, frame.REQUEST_DATA), (8, cmd)]

# queued commands go one after each reading
FakeBLE.writes.clear()
m.hold()
m.set_clock(2026, 12, 27, 13, 5, 9)
for _ in range(200):
    m.update()
    Clock.sleep_ms(20)
assert FakeBLE.writes == [(8, frame.HOLD), (8, frame.set_clock(2026, 12, 27, 13, 5, 9))]

# lost connection: reconnects by itself
m._irq(8, (0, 0, b''))
assert not m.update() and not m.connected()
assert m.read() is not None
m.close()
assert not m.connected()

# choice by address
assert meter.BLE9908(address='01:02:03:04:05:06').read() is not None
assert meter.BLE9908(address='ff:ff:ff:ff:ff:ff').read(3000) is None

# bad frames never become a reading
FakeBLE.frame = bytes(29)
assert meter.BLE9908().read(5000) is None
FakeBLE.frame = A

# without a meter, or with a failing radio, the pause between attempts grows
for name in ('present', 'fail_radio'):
    setattr(FakeBLE, name, name == 'fail_radio')
    FakeBLE.activations = 0
    m = meter.BLE9908()
    assert m.read(600000) is None
    assert 6 <= FakeBLE.activations <= 12, FakeBLE.activations
    setattr(FakeBLE, name, name == 'present')
print('ok')
