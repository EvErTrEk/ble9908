// Prints the readings of a BLE-9908 on the Serial Monitor (115200 baud).
#include <BLE9908.h>

BLE9908 meter;

void setup() {
  Serial.begin(115200);
  meter.begin();
}

void loop() {
  if (meter.update()) {
    const BLE9908Reading &r = meter.reading();
    Serial.printf("pH %.2f | EC %.3f mS/cm | TDS %u ppm | %.1f C\n", r.ph, r.ec, r.tds,
                  r.temperature);
  }
  static String last;
  if (last != meter.status()) {
    last = meter.status();
    Serial.println("-> " + last);
  }
  delay(10);
}
