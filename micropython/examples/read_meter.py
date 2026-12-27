"""Print the readings of a BLE-9908."""
import time
from ble9908 import BLE9908

meter = BLE9908()
status = None
while True:
    if meter.update():
        print(meter.reading)
    if meter.status != status:
        status = meter.status
        print('->', status)
    time.sleep_ms(20)
