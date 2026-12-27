"""The BLE-9908 meter: readings and commands.

update() never blocks: each call does one small step. Call it often from your main loop.
The connection stays open and the meter is read every interval_ms.
"""

import time
from micropython import const
from .link import Link
from .frame import Reading, HOLD, LIGHT_ON, LIGHT_OFF, REQUEST_DATA, set_clock

_BAD_MS = const(400)         # pause before reading again after a bad frame
_MAX_BAD = const(30)         # this many bad frames in a row: reconnect
_LIGHT_MS = const(3000)      # time for the frame to show the new state


class BLE9908(Link):
    """A BLE-9908 meter.

    address      'aa:bb:cc:dd:ee:ff' to pick one meter; None uses the first one found
    interval_ms  pause between readings
    """

    def __init__(self, address=None, interval_ms=1000, name='BLE-9908'):
        super().__init__(address, name)
        self.reading = None          # last good Reading, or None
        self._read_at = 0
        self._interval = self._pause = interval_ms
        self._light = None           # requested backlight: True, False or None (leave it)
        self._light_sends = 0
        self._queue = []
        self._bad = 0

    def update(self):
        """Do the next step. Returns True when a new reading arrives."""
        try:
            return self._step() and self._got_frame()
        except OSError as e:
            self._fail('Bluetooth error: %r' % e)
            return False

    def read(self, timeout_ms=30000):
        """Wait for a new reading. Returns it, or None on timeout."""
        end = time.ticks_add(time.ticks_ms(), timeout_ms)
        while time.ticks_diff(end, time.ticks_ms()) > 0:
            if self.update():
                return self.reading
            time.sleep_ms(20)
        return None

    def age_ms(self):
        """Age of the last reading in ms, or None if there is none yet."""
        if self.reading is None:
            return None
        return time.ticks_diff(time.ticks_ms(), self._read_at)

    def set_light(self, on):
        """Turn the display backlight on or off, and keep it that way after a reconnection."""
        self._light = bool(on)
        self._light_sends = 0

    def hold(self):
        """Send the hold command of the official app. Experimental."""
        self.send(HOLD)

    def set_clock(self, year, month, day, hour, minute, second):
        """Set the date and time of the meter. Experimental."""
        self.send(set_clock(year, month, day, hour, minute, second))

    def send(self, command):
        """Queue raw command bytes. One is sent after each reading."""
        self._queue.append(bytes(command))

    def _got_frame(self):
        try:
            self.reading = Reading(self._frame or b'')
        except ValueError as e:
            self._bad += 1
            if self._bad >= _MAX_BAD:
                self._bad = 0
                self._fail('invalid frames: %s' % e)
            else:
                self._go('open', _BAD_MS)
            return False
        self._bad = self._failures = 0
        self._read_at = time.ticks_ms()
        self._pause = self._interval
        self._go('open', self._interval)
        if self.status != 'reading':
            self.status = 'reading'
            # Subscribe to FF02 like an app would. It is fine if the meter refuses.
            try:
                self._write(b'\x01\x00', 1)
            except OSError:
                pass
        elif self._queue:
            self._write(self._queue.pop(0))
        elif self.reading.light == self._light:
            self._light_sends = 0
        elif self._light is not None and self._light_sends < 3:
            # light, data request (the official app sends it on connecting), light again
            data = LIGHT_ON if self._light else LIGHT_OFF
            if self._light_sends == 1:
                data = REQUEST_DATA
            self._light_sends += 1
            self._pause = _LIGHT_MS
            self._write(data)
        return True
