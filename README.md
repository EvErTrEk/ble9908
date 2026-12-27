# BLE9908

[Português](README.pt-BR.md)

Read the **YINMIK BLE-9908** water quality meter from an **ESP32**, over Bluetooth LE and without
the vendor app. Two libraries with the same features: **Arduino** and **MicroPython**.

- pH, EC, TDS and temperature, about once per second
- display backlight on and off
- automatic reconnection, with growing pauses while the meter is away
- several meters nearby? pick one by its address

## Arduino

Needs the [esp32 core](https://github.com/espressif/arduino-esp32) and
[NimBLE-Arduino](https://github.com/h2zero/NimBLE-Arduino) 2.x. Download this repository as a ZIP
and use *Sketch > Include Library > Add .ZIP Library*.

```cpp
#include <BLE9908.h>

BLE9908 meter;

void setup() {
  Serial.begin(115200);
  meter.begin();
}

void loop() {
  if (meter.update()) {
    const BLE9908Reading &r = meter.reading();
    Serial.printf("pH %.2f, EC %.3f mS/cm\n", r.ph, r.ec);
  }
}
```

## MicroPython

Copy the folder `micropython/ble9908` to the board:

```sh
mpremote cp -r micropython/ble9908 :
```

```python
import time
from ble9908 import BLE9908

meter = BLE9908()
while True:
    if meter.update():
        print(meter.reading.ph, meter.reading.ec)
    time.sleep_ms(20)
```

For a script that only needs one value, `meter.read()` waits for a reading.

## Before you start

1. Hold ON/OFF on the meter until the Bluetooth symbol appears.
2. Close the YINMIK app. The meter accepts one connection at a time.

## Reference

| Arduino | MicroPython | What it does |
|---|---|---|
| `BLE9908(intervalMs, address)` | `BLE9908(address, interval_ms)` | Pause between readings and, optionally, which meter to use |
| `begin()` | not needed | Starts Bluetooth |
| `update()` | `update()` | Does the work; true when a new reading arrives. Call it often |
| not available | `read(timeout_ms)` | Waits for a reading; `None` on timeout |
| `reading()`, `hasReading()` | `reading` | Last good reading (`None` in MicroPython if there is none yet) |
| `ageMs()` | `age_ms()` | Age of the last reading |
| `connected()`, `status()` | `connected()`, `status` | State of the connection |
| `setLight(on)` | `set_light(on)` | Display backlight |
| `hold()` | `hold()` | Hold command (experimental) |
| `setClock(...)` | `set_clock(...)` | Date and time of the meter (experimental) |
| `send(command)` | `send(command)` | Sends any other command |
| `end()` | `close()` | Disconnects and turns Bluetooth off |

| Reading | Arduino | MicroPython |
|---|---|---|
| pH | `ph` (`NAN` out of the water) | `ph` (`None` out of the water) |
| EC in mS/cm | `ec` | `ec` |
| TDS in ppm | `tds` | `tds` |
| Temperature in °C | `temperature` | `temperature` |
| Backlight | `light` | `light` |
| Probe in the water | `inWater` | `in_water` |
| Battery in percent | `battery` | `battery` |
| Display on hold | `hold` | `hold` |

In MicroPython `update()` never blocks. In Arduino, searching and connecting can block for up to
about 15 seconds; after that, `update()` is quick.

## What has been tested

| | Status |
|---|---|
| Arduino library | Compiles for the ESP32 (core 3.3.13, NimBLE-Arduino 2.3.6); not yet run on a board |
| MicroPython library | Runs on an ESP32 with a real BLE-9908: readings, backlight on and off, reconnection |
| Hold, clock, data request, battery percent, automatic change of units | Found in the official app; not yet confirmed on a real meter |

Reports from other meters and boards are welcome.

## Troubleshooting

- **Meter not found:** check the Bluetooth symbol on the display and close the phone app.
- **The meter turns itself off:** no command to prevent this is known.
- **MicroPython, `OSError` when Bluetooth starts:** the board is low on memory. Import the library
  early or precompile the files with `mpy-cross`.
- **pH is empty while EC is zero:** the probe is out of the water, and the meter sends a
  meaningless pH in that case.
- **ESP32-S2 and ESP8266** have no Bluetooth LE and cannot be used.

Do not rely on a single sensor for automatic dosing. Calibrate the meter regularly.

## Protocol

See [docs/PROTOCOL.md](docs/PROTOCOL.md).

## Credits and license

[MIT](LICENSE). The scrambling used by this family of meters is documented by
[jdeath/BLE-YC01](https://github.com/jdeath/BLE-YC01) and its contributors.

Independent project for interoperability, not affiliated with or endorsed by YINMIK. It contains no
code from the official app. Product names belong to their owners.
