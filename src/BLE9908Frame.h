// Frame decoding and command building for the BLE-9908. Does not use Bluetooth.
#pragma once
#include <stddef.h>
#include <stdint.h>

struct BLE9908Reading {
  float ph = 0;             // 0 to 14; NAN while the probe is out of the water
  float ec = 0;             // mS/cm
  uint16_t tds = 0;         // ppm
  float temperature = 0;    // degrees Celsius
  bool light = false;       // display backlight is on
  bool inWater = false;     // false while EC and TDS are zero
  bool hold = false;        // display is on hold
  uint8_t battery = 0;      // percent, by the formula of the official app

  // Decodes the bytes read from characteristic FF02. Returns false and leaves the reading
  // unchanged if the frame is short or holds values outside the range of the meter.
  bool parse(const uint8_t *raw, size_t length);
};

struct BLE9908Command {
  uint8_t data[9];
  uint8_t size;

  static BLE9908Command light(bool on);
  static BLE9908Command hold();
  static BLE9908Command requestData();
  // size is 0 if the date or time is not valid.
  static BLE9908Command setClock(uint16_t year, uint8_t month, uint8_t day, uint8_t hour,
                                 uint8_t minute, uint8_t second);
};
