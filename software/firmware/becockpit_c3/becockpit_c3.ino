// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// ESP32-C3 mini: riceve comandi dal Raspberry via cavo USB (seriale) e li invia al PC
// come tastiera Bluetooth LE. Il C3 non puo' fare da tastiera USB.
// Core "esp32" 2.0.9. Scheda: ESP32C3 Dev Module, USB CDC On Boot: Enabled
//
// Una riga per comando, una riga di risposta:
//   PING               OK
//   STATUS             STATUS pc=0|1 abbinamento=0|1 dispositivi=N acceso=0|1
//   ON | OFF           OK               (radio accesa o spenta, resta cosi' anche al riavvio)
//   PAIR               PASSKEY nnnnnn   (abbinamento aperto per 3 minuti)
//   FORGET             OK               (dimentica tutti i PC)
//   K e3,06            OK | ERR ...     (codici HID esadecimali premuti insieme)
//   C 00cd             OK | ERR ...     (tasto multimediale)
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEHIDDevice.h>
#include <BLE2902.h>
#include <HIDTypes.h>
#include <esp_gap_ble_api.h>
#include <Preferences.h>

const uint32_t PAIR_MS = 180000;
const int MAX_FAILURES = 3;

const uint8_t REPORT_MAP[] = {
  0x05, 0x01, 0x09, 0x06, 0xA1, 0x01, 0x85, 0x01,              // tastiera, rapporto 1
  0x05, 0x07, 0x19, 0xE0, 0x29, 0xE7, 0x15, 0x00, 0x25, 0x01,  // modificatori
  0x75, 0x01, 0x95, 0x08, 0x81, 0x02,
  0x75, 0x08, 0x95, 0x01, 0x81, 0x01,                          // riservato
  0x19, 0x00, 0x29, 0xA4, 0x15, 0x00, 0x26, 0xA4, 0x00,        // 6 tasti
  0x75, 0x08, 0x95, 0x06, 0x81, 0x00, 0xC0,
  0x05, 0x0C, 0x09, 0x01, 0xA1, 0x01, 0x85, 0x02,              // multimediale, rapporto 2
  0x19, 0x00, 0x2A, 0xFF, 0x03, 0x15, 0x00, 0x26, 0xFF, 0x03,
  0x75, 0x10, 0x95, 0x01, 0x81, 0x00, 0xC0,
};

BLEServer *server;
BLECharacteristic *keys, *media;
volatile bool linked = false;   // collegamento cifrato con un PC abbinato
volatile bool pairing = false;
volatile bool closePairing = false;
volatile bool restartAdvertising = false;
volatile bool connected = false;
volatile bool radioOn = true;   // spenta: il C3 non si vede e chiude il collegamento
Preferences memory;
volatile int failures = 0;
uint32_t pairStart = 0;
String line;

// Il codice cambia a ogni uso; fuori dall'abbinamento non viene comunicato a nessuno.
uint32_t newPasskey() {
  uint32_t key = esp_random() % 1000000;
  esp_ble_gap_set_security_param(ESP_BLE_SM_SET_STATIC_PASSKEY, &key, sizeof(key));
  return key;
}

void enableNotify(BLECharacteristic *c) {  // al ricollegamento il PC non lo richiede di nuovo
  BLE2902 *d = (BLE2902 *)c->getDescriptorByUUID(BLEUUID((uint16_t)0x2902));
  if (d) d->setNotifications(true);
}

class ServerEvents : public BLEServerCallbacks {
  void onConnect(BLEServer *) override {
    linked = false;
    connected = true;
  }
  void onDisconnect(BLEServer *) override {
    linked = connected = false;
    restartAdvertising = true;
  }
};

class SecurityEvents : public BLESecurityCallbacks {
  uint32_t onPassKeyRequest() override { return esp_random() % 1000000; }
  void onPassKeyNotify(uint32_t) override {}
  bool onSecurityRequest() override { return true; }
  bool onConfirmPIN(uint32_t) override { return false; }
  void onAuthenticationComplete(esp_ble_auth_cmpl_t result) override {
    if (result.success) {
      enableNotify(keys);
      enableNotify(media);
      linked = true;
      closePairing = true;
    } else {
      linked = false;
      if (pairing && ++failures >= MAX_FAILURES) closePairing = true;
      esp_ble_gap_disconnect(result.bd_addr);
    }
  }
};

void setSecurity() {
  esp_ble_auth_req_t auth = ESP_LE_AUTH_REQ_SC_MITM_BOND;
  esp_ble_io_cap_t io = ESP_IO_CAP_OUT;
  uint8_t size = 16, only = ESP_BLE_ONLY_ACCEPT_SPECIFIED_AUTH_ENABLE;
  uint8_t dist = ESP_BLE_ENC_KEY_MASK | ESP_BLE_ID_KEY_MASK;
  esp_ble_gap_set_security_param(ESP_BLE_SM_AUTHEN_REQ_MODE, &auth, sizeof(auth));
  esp_ble_gap_set_security_param(ESP_BLE_SM_IOCAP_MODE, &io, sizeof(io));
  esp_ble_gap_set_security_param(ESP_BLE_SM_MAX_KEY_SIZE, &size, sizeof(size));
  esp_ble_gap_set_security_param(ESP_BLE_SM_ONLY_ACCEPT_SPECIFIED_SEC_AUTH, &only, sizeof(only));
  esp_ble_gap_set_security_param(ESP_BLE_SM_SET_INIT_KEY, &dist, sizeof(dist));
  esp_ble_gap_set_security_param(ESP_BLE_SM_SET_RSP_KEY, &dist, sizeof(dist));
  newPasskey();
}

void sendReport(BLECharacteristic *c, uint8_t *data, size_t size) {
  c->setValue(data, size);
  c->notify();
}

String sendChord(const String &list) {
  uint8_t report[8] = {};
  int count = 0, start = 0;
  while (start < (int)list.length()) {
    int comma = list.indexOf(',', start);
    if (comma < 0) comma = list.length();
    long code = strtol(list.substring(start, comma).c_str(), nullptr, 16);
    if (code >= 0xE0 && code <= 0xE7) report[0] |= 1 << (code - 0xE0);
    else if (code > 0 && code < 0xA5 && count < 6) report[2 + count++] = code;
    else return "ERR tasti";
    start = comma + 1;
  }
  if (!report[0] && !count) return "ERR tasti";
  if (!linked) return "ERR nessun PC collegato";
  sendReport(keys, report, sizeof(report));
  delay(20);
  memset(report, 0, sizeof(report));
  sendReport(keys, report, sizeof(report));
  delay(10);
  return "OK";
}

String sendMedia(const String &text) {
  long usage = strtol(text.c_str(), nullptr, 16);
  if (usage <= 0 || usage > 0x3FF) return "ERR tasti";
  if (!linked) return "ERR nessun PC collegato";
  uint8_t report[2] = {(uint8_t)usage, (uint8_t)(usage >> 8)};
  sendReport(media, report, sizeof(report));
  delay(20);
  report[0] = report[1] = 0;
  sendReport(media, report, sizeof(report));
  return "OK";
}

void forgetAll() {
  int count = esp_ble_get_bond_device_num();
  if (count <= 0) return;
  esp_ble_bond_dev_t *list = (esp_ble_bond_dev_t *)malloc(count * sizeof(esp_ble_bond_dev_t));
  if (!list) return;
  esp_ble_get_bond_device_list(&count, list);
  for (int i = 0; i < count; i++) esp_ble_remove_bond_device(list[i].bd_addr);
  free(list);
}

void setRadio(bool on) {
  if (on == radioOn) return;
  radioOn = on;
  memory.putBool("acceso", on);
  if (on) {
    restartAdvertising = true;
  } else {
    closePairing = true;
    linked = false;
    server->getAdvertising()->stop();
  }
}

String handle(const String &command) {
  if (command == "PING") return "OK";
  if (command == "STATUS")
    return "STATUS pc=" + String(linked ? 1 : 0) + " abbinamento=" + String(pairing ? 1 : 0) +
           " dispositivi=" + String(esp_ble_get_bond_device_num()) + " acceso=" + String(radioOn ? 1 : 0);
  if (command == "ON" || command == "OFF") {
    setRadio(command == "ON");
    return "OK";
  }
  if (command == "PAIR") {
    char text[16];
    setRadio(true);  // chi abbina vuole usarla
    failures = 0;
    closePairing = false;
    pairStart = millis();
    snprintf(text, sizeof(text), "PASSKEY %06lu", (unsigned long)newPasskey());
    pairing = true;
    return text;
  }
  if (command == "FORGET") {
    forgetAll();
    return "OK";
  }
  if (!radioOn) return "ERR tastiera Bluetooth spenta";
  if (command.startsWith("K ")) return sendChord(command.substring(2));
  if (command.startsWith("C ")) return sendMedia(command.substring(2));
  return "ERR comando";
}

void setup() {
  Serial.begin(115200);
  Serial.setTxTimeoutMs(50);
  memory.begin("becockpit");
  radioOn = memory.getBool("acceso", true);
  BLEDevice::init("BeCockpit");
  BLEDevice::setEncryptionLevel(ESP_BLE_SEC_ENCRYPT_MITM);
  BLEDevice::setSecurityCallbacks(new SecurityEvents());
  server = BLEDevice::createServer();
  server->setCallbacks(new ServerEvents());
  BLEHIDDevice *hid = new BLEHIDDevice(server);
  keys = hid->inputReport(1);
  media = hid->inputReport(2);
  hid->manufacturer()->setValue("BeCockpit");
  hid->pnp(0x02, 0x303A, 0x0002, 0x0100);
  hid->hidInfo(0x00, 0x03);
  hid->reportMap((uint8_t *)REPORT_MAP, sizeof(REPORT_MAP));
  hid->startServices();
  hid->setBatteryLevel(100);
  setSecurity();
  BLEAdvertising *adv = server->getAdvertising();
  adv->setAppearance(HID_KEYBOARD);
  adv->addServiceUUID(hid->hidService()->getUUID());
  adv->setScanResponse(true);
  if (radioOn) adv->start();
}

void loop() {
  if (pairing && (closePairing || millis() - pairStart > PAIR_MS)) {
    pairing = false;
    newPasskey();
  }
  if (restartAdvertising) {
    restartAdvertising = false;
    delay(100);
    if (radioOn && !connected) server->getAdvertising()->start();
  }
  if (!radioOn && connected) {  // anche se un PC si e' collegato proprio mentre si spegneva
    server->disconnect(server->getConnId());
    delay(100);
  }
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') {
      line.trim();
      if (line.length()) Serial.println(handle(line));
      line = "";
    } else if (line.length() < 100) {
      line += c;
    }
  }
  delay(2);
}
