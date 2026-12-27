// Driver for the YINMIK BLE-9908 water quality meter (pH, EC, TDS and temperature).
// For ESP32 boards with Bluetooth LE. Needs NimBLE-Arduino 2.x.
#pragma once
#include <Arduino.h>
#include <NimBLEDevice.h>

#include "BLE9908Frame.h"

class BLE9908 {
 public:
  // address: "aa:bb:cc:dd:ee:ff" picks one meter; empty uses the first one found.
  explicit BLE9908(uint32_t intervalMs = 1000, const char *address = "")
      : interval_(intervalMs), address_(address) {}

  void begin();

  // Call it often from loop(). Returns true when a new reading arrives.
  // Searching and connecting can block for up to about 15 seconds.
  bool update();

  const BLE9908Reading &reading() const { return reading_; }  // last good reading
  bool hasReading() const { return hasReading_; }
  uint32_t ageMs() const { return millis() - readAt_; }  // age of the last reading
  bool connected() const { return client_ && client_->isConnected(); }
  const char *status() const { return status_; }

  // Turns the display backlight on or off, and keeps it that way after a reconnection.
  void setLight(bool on);
  // Experimental: taken from the official app, not yet confirmed on a real meter.
  bool hold() { return send(BLE9908Command::hold()); }
  bool setClock(uint16_t year, uint8_t month, uint8_t day, uint8_t hour, uint8_t minute,
                uint8_t second) {
    return send(BLE9908Command::setClock(year, month, day, hour, minute, second));
  }
  // Queues a command. One is sent after each reading. Returns false if the queue is full.
  bool send(const BLE9908Command &command);

  void end();  // disconnects and turns Bluetooth off

 private:
  static const uint8_t QUEUE = 4;

  bool connect();
  void fail(const char *text);
  void sendNext();

  uint32_t interval_;
  String address_;
  NimBLEClient *client_ = nullptr;
  NimBLERemoteCharacteristic *data_ = nullptr;
  BLE9908Reading reading_;
  BLE9908Command queue_[QUEUE];
  uint8_t queued_ = 0;
  const char *status_ = "stopped";
  uint32_t readAt_ = 0, waitFrom_ = 0, wait_ = 0;
  uint8_t failures_ = 0, bad_ = 0, lightSends_ = 0;
  int8_t light_ = -1;  // requested backlight: 1, 0 or -1 (leave it)
  bool hasReading_ = false;
};
