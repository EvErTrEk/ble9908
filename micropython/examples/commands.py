"""Turn the backlight off and set the clock of the meter from the clock of the board."""
import time
from ble9908 import BLE9908

meter = BLE9908(interval_ms=2000)
meter.set_light(False)
if time.localtime()[0] >= 2026:        # only if the board has the right time (NTP, RTC)
    meter.set_clock(*time.localtime()[:6])

while True:
    if meter.update():
        print(meter.reading, '| light', 'on' if meter.reading.light else 'off')
    time.sleep_ms(20)
