// Copyright (C) 2026 Bartolomeo SANTORO IZ0BEC
// SPDX-License-Identifier: GPL-3.0-or-later
// Schermo (ST7735 160x80) e luce (APA102) della chiavetta LilyGO T-Dongle-S3.
// Pin e sequenza di avvio dagli esempi del produttore: github.com/Xinyuan-LilyGO/T-Dongle-S3
#pragma once
#include <SPI.h>
#include <Adafruit_GFX.h>  // libreria "Adafruit GFX Library"

namespace display {
const int RST = 1, DC = 2, MOSI_PIN = 3, CS = 4, CLK = 5, BACKLIGHT = 38, LED_CLK = 39, LED_DATA = 40;
const uint16_t WHITE = 0xFFFF, GREY = 0x8410, RED = 0xF9E7, AMBER = 0xFD20, GREEN = 0x07E8;
GFXcanvas16 canvas(160, 80);

void command(uint8_t code, const uint8_t *data = nullptr, size_t size = 0) {
  digitalWrite(DC, LOW);
  SPI.write(code);
  digitalWrite(DC, HIGH);
  if (size) SPI.writeBytes(data, size);
}

void led(uint8_t r, uint8_t g, uint8_t b) {
  const uint8_t frame[12] = {0, 0, 0, 0, 0xE0 | 2, b, g, r, 0xFF, 0xFF, 0xFF, 0xFF};  // luminosita' 2 su 31
  for (uint8_t value : frame) shiftOut(LED_DATA, LED_CLK, MSBFIRST, value);
}

void begin() {
  for (int pin : {RST, DC, CS, BACKLIGHT, LED_CLK, LED_DATA}) pinMode(pin, OUTPUT);
  digitalWrite(BACKLIGHT, HIGH);  // spento finche' non c'e' un'immagine (acceso = LOW)
  digitalWrite(LED_CLK, LOW);
  digitalWrite(CS, HIGH);
  digitalWrite(RST, LOW);
  delay(20);
  digitalWrite(RST, HIGH);
  delay(150);
  SPI.begin(CLK, -1, MOSI_PIN, -1);
  SPI.beginTransaction(SPISettings(20000000, MSBFIRST, SPI_MODE0));
  digitalWrite(CS, LOW);  // sul bus c'e' solo lo schermo
  static const uint8_t setup[] = {  // comando, numero di dati, dati
    0xB1, 3, 0x05, 0x3A, 0x3A,
    0xB2, 3, 0x05, 0x3A, 0x3A,
    0xB3, 6, 0x05, 0x3A, 0x3A, 0x05, 0x3A, 0x3A,
    0xB4, 1, 0x03,
    0xC0, 3, 0x62, 0x02, 0x04,
    0xC1, 1, 0xC0,
    0xC2, 2, 0x0D, 0x00,
    0xC3, 2, 0x8D, 0x6A,
    0xC4, 2, 0x8D, 0xEE,
    0xC5, 1, 0x0E,
    0xE0, 16, 0x10, 0x0E, 0x02, 0x03, 0x0E, 0x07, 0x02, 0x07, 0x0A, 0x12, 0x27, 0x37, 0x00, 0x0D, 0x0E, 0x10,
    0xE1, 16, 0x10, 0x0E, 0x03, 0x03, 0x0F, 0x06, 0x02, 0x08, 0x0A, 0x13, 0x26, 0x36, 0x00, 0x0D, 0x0E, 0x10,
    0x3A, 1, 0x05,  // 16 bit per punto
    0x36, 1, 0xA8,  // orizzontale, colori BGR
    0x21, 0,        // colori invertiti, come vuole questo pannello
  };
  command(0x11);  // esce dal riposo
  delay(120);
  for (size_t i = 0; i < sizeof(setup); i += 2 + setup[i + 1]) command(setup[i], setup + i + 2, setup[i + 1]);
  command(0x13);
  command(0x29);
  delay(100);
}

// Titolo: al massimo 13 caratteri; righe: 26. Senza lettere accentate.
void show(uint16_t color, const char *title, const String &line1, const String &line2) {
  canvas.fillScreen(0);
  canvas.fillRect(0, 0, 160, 4, color);
  canvas.setTextWrap(false);
  canvas.setTextColor(GREY);
  canvas.setTextSize(1);
  canvas.setCursor(2, 10);
  canvas.print("BeCockpit");
  canvas.setTextColor(color);
  canvas.setTextSize(2);
  canvas.setCursor(2, 25);
  canvas.print(title);
  canvas.setTextColor(WHITE);
  canvas.setTextSize(1);
  canvas.setCursor(2, 50);
  canvas.print(line1);
  canvas.setCursor(2, 64);
  canvas.print(line2);
  const uint8_t columns[] = {0, 1, 0, 160}, rows[] = {0, 26, 0, 105};  // il pannello parte da 1, 26
  command(0x2A, columns, 4);
  command(0x2B, rows, 4);
  command(0x2C);
  SPI.writePixels(canvas.getBuffer(), 160 * 80 * 2);
  digitalWrite(BACKLIGHT, LOW);
}
}  // namespace display
