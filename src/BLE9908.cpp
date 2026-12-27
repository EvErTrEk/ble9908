#include "BLE9908.h"

static const char *const NAME = "BLE-9908";
static const uint16_t SERVICE = 0xFF01;
static const uint16_t DATA = 0xFF02;
static const uint32_t SCAN_MS = 5000;
static const uint32_t CONNECT_MS = 8000;
static const uint32_t LIGHT_MS = 3000;  // time for the frame to show the new state
static const uint8_t MAX_BAD = 30;      // this many bad frames in a row: reconnect

void BLE9908::begin() {
  if (!NimBLEDevice::isInitialized()) NimBLEDevice::init("");
  NimBLEDevice::setMTU(185);  // a frame has 29 bytes; a default packet carries 22
  status_ = "waiting";
}

void BLE9908::end() {
  data_ = nullptr;
  client_ = nullptr;
  if (NimBLEDevice::isInitialized()) NimBLEDevice::deinit(true);
  status_ = "stopped";
}

void BLE9908::setLight(bool on) {
  light_ = on;
  lightSends_ = 0;
}

void BLE9908::fail(const char *text) {
  data_ = nullptr;
  if (client_) {
    NimBLEDevice::deleteClient(client_);  // also disconnects
    client_ = nullptr;
  }
  status_ = text;
  wait_ = min<uint32_t>(5000UL << min<uint8_t>(failures_, 5), 120000UL);
  if (failures_ < 255) failures_++;
  waitFrom_ = millis();
}

bool BLE9908::connect() {
  status_ = "searching";
  NimBLEScan *scan = NimBLEDevice::getScan();
  scan->setActiveScan(true);
  NimBLEScanResults found = scan->getResults(SCAN_MS, false);
  const NimBLEAdvertisedDevice *target = nullptr;
  for (int i = 0; i < found.getCount() && !target; i++) {
    const NimBLEAdvertisedDevice *device = found.getDevice(i);
    const bool match = address_.length()
                           ? address_.equalsIgnoreCase(device->getAddress().toString().c_str())
                           : device->getName().rfind(NAME, 0) == 0;
    if (match) target = device;
  }
  if (!target) {
    scan->clearResults();
    fail("meter not found");
    return false;
  }
  status_ = "connecting";
  client_ = NimBLEDevice::createClient();
  if (client_) client_->setConnectTimeout(CONNECT_MS);
  const bool ok = client_ && client_->connect(target);
  scan->clearResults();  // target is not valid from here on
  if (!ok) {
    fail("connection refused");
    return false;
  }
  NimBLERemoteService *service = client_->getService(NimBLEUUID(SERVICE));
  data_ = service ? service->getCharacteristic(NimBLEUUID(DATA)) : nullptr;
  if (!data_) {
    fail("device without characteristic FF02");
    return false;
  }
  // Subscribe like an app would. It is fine if the meter refuses.
  if (data_->canNotify()) data_->subscribe(true);
  bad_ = 0;
  lightSends_ = 0;
  return true;
}

bool BLE9908::update() {
  if (!NimBLEDevice::isInitialized() || millis() - waitFrom_ < wait_) return false;
  if (client_ && !client_->isConnected()) {
    fail("meter disconnected");
    return false;
  }
  if (!data_ && !connect()) return false;

  NimBLEAttValue frame = data_->readValue();
  waitFrom_ = millis();
  if (!reading_.parse(frame.data(), frame.size())) {
    wait_ = min<uint32_t>(interval_, 400);
    if (++bad_ >= MAX_BAD) fail("invalid frames");
    return false;
  }
  wait_ = interval_;
  bad_ = failures_ = 0;
  readAt_ = waitFrom_;
  hasReading_ = true;
  status_ = "reading";
  sendNext();
  return true;
}

bool BLE9908::send(const BLE9908Command &command) {
  if (!command.size || queued_ == QUEUE) return false;
  queue_[queued_++] = command;
  return true;
}

void BLE9908::sendNext() {
  BLE9908Command command;
  if (queued_) {
    command = queue_[0];
    queued_--;
    for (uint8_t i = 0; i < queued_; i++) queue_[i] = queue_[i + 1];
  } else {
    if (light_ < 0) return;
    if (reading_.light == (light_ == 1)) {
      lightSends_ = 0;
      return;
    }
    if (lightSends_ >= 3) return;  // the meter did not obey: stop until asked again
    // light, data request (the official app sends it on connecting), light again
    command = lightSends_ == 1 ? BLE9908Command::requestData() : BLE9908Command::light(light_);
    lightSends_++;
    wait_ = LIGHT_MS;
  }
  data_->writeValue(command.data, command.size, true);
  waitFrom_ = millis();
}
