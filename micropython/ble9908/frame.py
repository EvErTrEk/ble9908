"""Frame decoding and command building for the BLE-9908. Does not use Bluetooth."""

LIGHT_ON = b'\x01\x00\x01\x00'
LIGHT_OFF = b'\x01\x00\x00\x01'
HOLD = b'\x01\x01\x00'
REQUEST_DATA = b'\x01\x02\x00\x00\x00\x03'


def set_clock(year, month, day, hour, minute, second):
    """Command that sets the meter's date and time."""
    if not (2000 <= year <= 2099 and 1 <= month <= 12 and 1 <= day <= 31
            and 0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        raise ValueError('invalid date or time')
    data = bytearray((0x0B, 0x02, year - 2000, month, day, hour, minute, second, 0))
    for byte in data[:-1]:
        data[-1] ^= byte
    return bytes(data)


def descramble(raw):
    """Undo the scrambling: each byte is rebuilt from bits of its neighbours."""
    n = len(raw)
    if n < 3:
        raise ValueError('short frame: %d bytes' % n)
    out = bytearray(n)
    for i in range(n):
        if i == n - 1:
            high = raw[i] << 1
        elif i == n - 2:
            high = ~raw[i + 1]
        else:
            high = raw[i + 1] << 1
        low = raw[i - 1] >> 1
        if i == 0:
            high, low = raw[0] << 1, ~raw[1]
        out[i] = ~(high & 0xAA | low & 0x55) & 0xFF
    return out


class Reading:
    """One measurement.

    ph           0 to 14, or None while EC and TDS are zero (probe out of the water)
    ec           mS/cm
    tds          ppm
    temperature  degrees Celsius
    light        True while the display backlight is on
    battery      percent, by the formula of the official app
    hold         True while the display is on hold
    in_water     False while EC and TDS are zero
    """

    def __init__(self, raw):
        """raw: bytes read from characteristic FF02. Raises ValueError if unusable."""
        if len(raw) < 18:
            raise ValueError('short frame: %d bytes' % len(raw))
        d = descramble(raw)
        flags = d[17]
        if d[0] != 1 or flags & 0x40:
            raise ValueError('not a reading')
        ph, ec, tds, temp, battery = (d[i] << 8 | d[i + 1] for i in (3, 5, 7, 13, 15))
        self.in_water = bool(ec or tds)
        # The meter changes units by itself: EC in uS/cm, 0.01 or 0.1 mS/cm; TDS in ppm or 0.1 ppt.
        if flags & 0x01:
            ec *= 100 if flags & 0x02 else 10
        if flags & 0x04:
            tds *= 100
        # Out of the water the meter sends a meaningless, jumping pH.
        if (self.in_water and ph > 1400) or ec > 20000 or tds > 9990 or not 0 < temp <= 600:
            raise ValueError('values outside the range of the meter')
        self.ph = ph / 100 if self.in_water else None
        self.ec = ec / 1000
        self.tds = tds
        self.temperature = temp / 10
        self.light = bool(flags & 0x08)
        self.hold = bool(flags & 0x10)
        self.battery = min(max(battery // 8 - 275, 0), 100)

    def __repr__(self):
        ph = '--' if self.ph is None else '%.2f' % self.ph
        return 'pH %s | EC %.3f mS/cm | TDS %d ppm | %.1f C' % (
            ph, self.ec, self.tds, self.temperature)
