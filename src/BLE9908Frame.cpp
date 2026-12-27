#include "BLE9908Frame.h"

#include <math.h>

// Undoes the scrambling: each byte is rebuilt from bits of its neighbours.
static uint8_t plainByte(const uint8_t *raw, size_t length, size_t i) {
  uint8_t high, low;
  if (i == 0) {
    high = raw[0] << 1;
    low = ~raw[1];
  } else {
    if (i == length - 1)
      high = raw[i] << 1;
    else if (i == length - 2)
      high = ~raw[i + 1];
    else
      high = raw[i + 1] << 1;
    low = raw[i - 1] >> 1;
  }
  return ~((high & 0xAA) | (low & 0x55));
}

static uint16_t plainWord(const uint8_t *raw, size_t length, size_t i) {
  return (uint16_t)(plainByte(raw, length, i) << 8) | plainByte(raw, length, i + 1);
}

bool BLE9908Reading::parse(const uint8_t *raw, size_t length) {
  if (!raw || length < 18) return false;
  const uint8_t flags = plainByte(raw, length, 17);
  if (plainByte(raw, length, 0) != 1 || flags & 0x40) return false;  // not a reading
  const uint16_t phX100 = plainWord(raw, length, 3);
  uint32_t ecUs = plainWord(raw, length, 5);
  uint32_t tdsPpm = plainWord(raw, length, 7);
  const uint16_t tempX10 = plainWord(raw, length, 13);
  const bool water = ecUs || tdsPpm;
  // The meter changes units by itself: EC in uS/cm, 0.01 or 0.1 mS/cm; TDS in ppm or 0.1 ppt.
  if (flags & 0x01) ecUs *= flags & 0x02 ? 100 : 10;
  if (flags & 0x04) tdsPpm *= 100;
  // Out of the water the meter sends a meaningless, jumping pH.
  if ((water && phX100 > 1400) || ecUs > 20000 || tdsPpm > 9990 || tempX10 == 0 || tempX10 > 600)
    return false;
  inWater = water;
  ph = water ? phX100 / 100.0f : NAN;
  ec = ecUs / 1000.0f;
  tds = tdsPpm;
  temperature = tempX10 / 10.0f;
  light = flags & 0x08;
  hold = flags & 0x10;
  const int percent = plainWord(raw, length, 15) / 8 - 275;
  battery = percent < 0 ? 0 : percent > 100 ? 100 : percent;
  return true;
}

BLE9908Command BLE9908Command::light(bool on) {
  if (on) return {{0x01, 0x00, 0x01, 0x00}, 4};
  return {{0x01, 0x00, 0x00, 0x01}, 4};
}

BLE9908Command BLE9908Command::hold() { return {{0x01, 0x01, 0x00}, 3}; }

BLE9908Command BLE9908Command::requestData() {
  return {{0x01, 0x02, 0x00, 0x00, 0x00, 0x03}, 6};
}

BLE9908Command BLE9908Command::setClock(uint16_t year, uint8_t month, uint8_t day, uint8_t hour,
                                        uint8_t minute, uint8_t second) {
  if (year < 2000 || year > 2099 || month < 1 || month > 12 || day < 1 || day > 31 || hour > 23 ||
      minute > 59 || second > 59)
    return {{0}, 0};
  BLE9908Command c = {{0x0B, 0x02, (uint8_t)(year - 2000), month, day, hour, minute, second, 0}, 9};
  for (int i = 0; i < 8; i++) c.data[8] ^= c.data[i];
  return c;
}
