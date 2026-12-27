// Type a letter on the Serial Monitor (115200 baud):
//   a  backlight off     b  backlight on     h  hold     c  set the clock
#include <BLE9908.h>

BLE9908 meter;

void setup() {
  Serial.begin(115200);
  meter.begin();
}

void loop() {
  if (meter.update()) {
    const BLE9908Reading &r = meter.reading();
    Serial.printf("pH %.2f | EC %.3f mS/cm | light %s\n", r.ph, r.ec, r.light ? "on" : "off");
  }
  switch (Serial.read()) {
    case 'a': meter.setLight(false); break;
    case 'b': meter.setLight(true); break;
    case 'h': meter.hold(); break;
    case 'c': meter.setClock(2027, 1, 1, 12, 0, 0); break;
  }
  delay(10);
}
