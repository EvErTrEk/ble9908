"""Bluetooth connection to the meter, without blocking and with automatic retries.

A frame has 29 bytes and a default Bluetooth packet carries 22, so the MTU is negotiated
before reading. Without that, the read never completes on MicroPython.
"""

import gc
import time
from micropython import const
import bluetooth

_SCAN_RESULT = const(5)
_SCAN_DONE = const(6)
_CONNECT = const(7)
_DISCONNECT = const(8)
_CHAR_RESULT = const(11)
_CHAR_DONE = const(12)
_READ_RESULT = const(15)
_READ_DONE = const(16)
_WRITE_DONE = const(17)
_MTU_DONE = const(21)

_SCAN_MS = const(8000)
_CONNECT_MS = const(10000)
_STEP_MS = const(12000)      # deadline of each step
_SHORT_MS = const(3000)      # longest wait for the answers that are optional
_RETRY_MS = const(5000)      # pause after a failure; doubles up to _RETRY_MAX_MS
_RETRY_MAX_MS = const(120000)


def _has_name(adv, name):
    i = 0
    while i + 1 < len(adv) and adv[i]:
        if adv[i + 1] in (8, 9) and bytes(adv[i + 2:i + 1 + adv[i]]).startswith(name):
            return True
        i += 1 + adv[i]
    return False


class Link:
    """Finds the meter, connects and exchanges bytes through characteristic FF02."""

    def __init__(self, address, name):
        self.status = 'stopped'      # text to show or log
        self.address = None          # address of the meter that was found
        self._want = address.lower() if address else None
        self._name = name.encode()
        self._ble = None
        self._events = bytearray(32)
        self._failures = 0
        self._reset()
        self._go('pause', 0)

    def connected(self):
        return self._phase in ('open', 'read', 'write')

    def close(self):
        """Disconnect and turn Bluetooth off. The next update() starts again."""
        ble, self._ble = self._ble, None
        self._reset()
        self._go('pause', 0)
        self.status = 'stopped'
        if ble is not None:
            try:
                ble.active(False)
            except OSError:
                pass

    def _reset(self):
        self._target = self._conn = self._handle = self._frame = None
        for i in range(len(self._events)):
            self._events[i] = 0

    def _go(self, phase, ms=_STEP_MS):
        self._phase = phase
        self._until = time.ticks_add(time.ticks_ms(), ms)

    def _expired(self):
        return time.ticks_diff(time.ticks_ms(), self._until) >= 0

    def _took(self, event):
        if self._events[event]:
            self._events[event] = 0
            return True
        return False

    def _fail(self, text):
        self.close()
        self.status = text
        # Retrying without a pause when the radio does not start (low RAM) can reset the board.
        self._go('pause', min(_RETRY_MS << min(self._failures, 5), _RETRY_MAX_MS))
        self._failures += 1

    def _irq(self, event, data):
        # Only takes notes; _step() does the work. Data is copied because MicroPython
        # reuses the buffers after the irq returns.
        if event == _SCAN_RESULT:
            if self._target is None:
                mac = ':'.join('%02x' % b for b in bytes(data[1]))
                if mac == self._want if self._want else _has_name(data[4], self._name):
                    self._target = (data[0], bytes(data[1]))
                    self.address = mac
            return
        if event == _CONNECT:
            self._conn = data[0]
        elif event == _DISCONNECT:
            self._conn = None
        elif event == _CHAR_RESULT:
            self._handle = data[2]
        elif event == _READ_RESULT:
            self._frame = bytes(data[2])
        if event < 32:
            self._events[event] = 1

    def _read(self):
        self._frame = None
        self._took(_READ_DONE)
        self._ble.gattc_read(self._conn, self._handle)
        self._go('read')

    def _write(self, data, offset=0):
        self._took(_WRITE_DONE)
        self._ble.gattc_write(self._conn, self._handle + offset, data, 1)
        self._go('write', _SHORT_MS)

    def _step(self):
        """Do the next step. Returns True when self._frame holds a new frame."""
        phase = self._phase
        if phase == 'pause':
            if self._expired():
                self._reset()
                gc.collect()
                self._ble = bluetooth.BLE()
                self._ble.active(True)
                self._ble.config(mtu=185)
                self._ble.irq(self._irq)
                self._ble.gap_scan(_SCAN_MS, 30000, 30000, True)
                self._go('scan')
                self.status = 'searching'
        elif phase == 'scan':
            if self._target is not None:
                self._ble.gap_scan(None)
                self._go('stop scan')
            elif self._took(_SCAN_DONE) or self._expired():
                self._fail('meter not found')
        elif phase == 'stop scan':
            if self._took(_SCAN_DONE) or self._expired():
                self._ble.gap_connect(self._target[0], self._target[1], _CONNECT_MS)
                self._go('connect')
                self.status = 'connecting'
        elif self._took(_DISCONNECT):
            self._fail('meter disconnected')
        elif phase == 'connect' and self._took(_CONNECT):
            self._go('mtu', _SHORT_MS)
            try:
                self._ble.gattc_exchange_mtu(self._conn)
            except OSError:              # the meter already negotiated it
                pass
        elif phase == 'mtu':
            if self._took(_MTU_DONE) or self._expired():
                self._ble.gattc_discover_characteristics(
                    self._conn, 1, 0xFFFF, bluetooth.UUID(0xFF02))
                self._go('discover')
        elif phase == 'discover' and self._took(_CHAR_DONE):
            if self._handle is None:
                self._fail('device without characteristic FF02')
            else:
                self._read()
        elif phase == 'read' and self._took(_READ_DONE):
            return True
        elif phase == 'write':
            if self._took(_WRITE_DONE) or self._expired():
                self._go('open', self._pause)
        elif self._expired():
            if phase == 'open':
                self._read()
            else:
                self._fail('timeout: ' + phase)
        return False
