/*
 * Myanmar WiFi — Starter Firmware Template
 * Replace the contents of this file with your own Arduino sketch,
 * then double-click build_and_flash.bat (or click Compile & Flash in the Web Uploader).
 */

#include <Arduino.h>
#include <Wire.h>
#include <U8g2lib.h>
#include <Adafruit_NeoPixel.h>

#include "hardware_pins.h"

U8G2_SSD1306_128X64_NONAME_F_HW_I2C u8g2(U8G2_R0, U8X8_PIN_NONE);
Adafruit_NeoPixel pixel(NEOPIXEL_COUNT, NEOPIXEL_PIN, NEO_GRB + NEO_KHZ800);

void setup() {
  Serial.begin(115200);
  pinMode(BTN_UP_PIN, INPUT_PULLUP);
  pinMode(BTN_OK_PIN, INPUT_PULLUP);
  pinMode(BTN_DOWN_PIN, INPUT_PULLUP);
  pinMode(BTN_RIGHT_PIN, INPUT_PULLUP);
  pinMode(BTN_LEFT_PIN, INPUT_PULLUP);

  pixel.begin();
  pixel.setPixelColor(0, pixel.Color(0, 20, 24));
  pixel.show();

  Wire.begin(OLED_SDA_PIN, OLED_SCL_PIN, 400000);
  u8g2.setI2CAddress(OLED_I2C_ADDR << 1);
  u8g2.begin();
  u8g2.setPowerSave(0);
  u8g2.setContrast(255);

  u8g2.clearBuffer();
  u8g2.setFont(u8g2_font_7x14B_tr);
  u8g2.drawStr(14, 24, "MYANMAR WIFI");
  u8g2.setFont(u8g2_font_5x8_tr);
  u8g2.drawStr(8, 42, "Ready for your firmware!");
  u8g2.drawStr(8, 56, "Edit my_firmware.ino");
  u8g2.sendBuffer();

  Serial.println("[READY] Starter template booted cleanly.");
}

void loop() {
  delay(50);
}
