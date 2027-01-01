// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// ESP32-S3 mini: riceve comandi via WiFi e li invia al PC come tastiera USB.
// Arduino IDE, core "esp32" (compilato con 2.0.9). Scheda: ESP32S3 Dev Module
//   USB Mode: USB-OTG (TinyUSB)     USB CDC On Boot: Enabled
#include <WiFi.h>
#include <ESPmDNS.h>
#include <USB.h>
#include <USBHIDKeyboard.h>
#include <USBHIDConsumerControl.h>
#include <mbedtls/md.h>
#include "secrets.h"
#ifndef DEVICE_NAME  // nome in rete: in secrets.h, per distinguere piu' chiavette
#define DEVICE_NAME "becockpit-s3"
#endif

// Chiavetta LilyGO T-Dongle-S3: togliere le due barre qui sotto (../compila.sh dongle lo fa da solo).
// #define T_DONGLE_S3
#ifdef T_DONGLE_S3
#include "display.h"
#endif

#if ARDUINO_USB_MODE
#error "Imposta Strumenti > USB Mode su USB-OTG (TinyUSB)"
#endif

USBHIDKeyboard keyboard;
USBHIDConsumerControl consumer;
WiFiServer server(4210);
WiFiClient client;
char nonce[33];
uint32_t lastSeq = 0;
String line;
bool trusted = false, badToken = false;  // esito dell'ultima firma

enum State { NONE, NO_WIFI, WAITING, BAD_TOKEN, READY };

// Mostra lo stato quando cambia. Sulle schede senza schermo non fa nulla.
void showState() {
#ifdef T_DONGLE_S3
  static State shown = NONE;
  static uint32_t checked = 0;
  if (shown != NONE && millis() - checked < 250) return;
  checked = millis();
  State now = WiFi.status() != WL_CONNECTED ? NO_WIFI
            : badToken ? BAD_TOKEN
            : client.connected() && trusted ? READY : WAITING;
  if (now == shown) return;
  shown = now;
  String address = WiFi.localIP().toString();
  switch (now) {
    case NO_WIFI:
      display::led(255, 0, 0);
      display::show(display::RED, "Cerco Wi-Fi", String(WIFI_SSID).substring(0, 26), "solo reti a 2,4 GHz");
      break;
    case BAD_TOKEN:
      display::led(255, 0, 0);
      display::show(display::RED, "Token errato", "Controlla secrets.h", address);
      break;
    case WAITING:
      display::led(255, 90, 0);
      display::show(display::AMBER, "In attesa", "del Raspberry", address);
      break;
    default:
      display::led(0, 255, 0);
      display::show(display::GREEN, "Pronto", "Raspberry collegato", address);
  }
#endif
}

String hmacHex(const String &msg) {
  uint8_t out[32];
  mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),
                  (const uint8_t *)DEVICE_TOKEN, strlen(DEVICE_TOKEN),
                  (const uint8_t *)msg.c_str(), msg.length(), out);
  char hex[65];
  for (int i = 0; i < 32; i++) sprintf(hex + 2 * i, "%02x", out[i]);
  return String(hex);
}

bool sameText(const String &a, const String &b) {
  if (a.length() != b.length()) return false;
  uint8_t diff = 0;
  for (size_t i = 0; i < a.length(); i++) diff |= a[i] ^ b[i];
  return diff == 0;
}

// Il rapporto HID è composto qui: pressRaw() sbaglia i modificatori nel core 2.x.
bool sendChord(const String &list) {
  KeyReport report = {};
  int n = 0, keys = 0, start = 0;
  while (start < (int)list.length()) {
    int comma = list.indexOf(',', start);
    if (comma < 0) comma = list.length();
    long code = strtol(list.substring(start, comma).c_str(), nullptr, 16);
    if (code >= 0xE0 && code <= 0xE7) report.modifiers |= 1 << (code - 0xE0);
    else if (code > 0 && code < 0xA5 && keys < 6) report.keys[keys++] = code;
    else return false;
    n++;
    start = comma + 1;
  }
  if (n == 0) return false;
  keyboard.sendReport(&report);
  delay(20);
  KeyReport empty = {};
  keyboard.sendReport(&empty);
  delay(10);
  return true;
}

// Riga: "<seq> <comando> <hmac di 'nonce seq comando'>"
const char *handle(const String &text) {
  int first = text.indexOf(' '), last = text.lastIndexOf(' ');
  if (first < 0 || last <= first) return "ERR formato";
  uint32_t seq = strtoul(text.substring(0, first).c_str(), nullptr, 10);
  String command = text.substring(first + 1, last);
  String expected = hmacHex(String(nonce) + " " + String(seq) + " " + command);
  trusted = sameText(expected, text.substring(last + 1));
  badToken = !trusted;
  if (!trusted) return "ERR firma";
  if (seq <= lastSeq) return "ERR sequenza";
  lastSeq = seq;
  if (command == "PING") return "OK";
  if (command.startsWith("K ")) return sendChord(command.substring(2)) ? "OK" : "ERR tasti";
  if (command.startsWith("C ")) {
    consumer.press(strtol(command.substring(2).c_str(), nullptr, 16));
    delay(20);
    consumer.release();
    return "OK";
  }
  return "ERR comando";
}

void setup() {
  keyboard.begin();
  consumer.begin();
  USB.productName("BeCockpit S3");
  USB.begin();
#ifdef T_DONGLE_S3
  display::begin();
#endif
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);  // risposta più rapida
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) {
    showState();
    delay(250);
  }
  MDNS.begin(DEVICE_NAME);
  server.begin();
}

void loop() {
  WiFiClient incoming = server.accept();
  if (incoming) {  // il nuovo collegamento sostituisce il precedente
    client.stop();
    client = incoming;
    for (int i = 0; i < 4; i++) sprintf(nonce + 8 * i, "%08lx", (unsigned long)esp_random());
    lastSeq = 0;
    trusted = false;
    line = "";
    client.printf("HELLO %s\n", nonce);
  }
  while (client && client.available()) {
    char c = client.read();
    if (c == '\n') {
      client.println(handle(line));
      line = "";
    } else if (line.length() < 200) {
      line += c;
    } else {
      client.stop();
      line = "";
    }
  }
  showState();
  delay(2);
}
