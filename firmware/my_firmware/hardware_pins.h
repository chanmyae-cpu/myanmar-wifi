#pragma once

// ============================================================
// Verified Hardware Pinout (ESP32-D0WD-V3 / node32s / COM6)
// Same hardware setup — drop your own code into my_firmware.ino
// ============================================================

// OLED Display: 128x64 SSD1306 (Hardware I2C, stable up to 800 kHz)
#define OLED_SDA_PIN    21
#define OLED_SCL_PIN    22
#define OLED_I2C_ADDR   0x3C
#define OLED_I2C_FAST   800000

// Shared VSPI Bus for nRF24L01+ Modules
#define SPI_SCK_PIN     18
#define SPI_MISO_PIN    19
#define SPI_MOSI_PIN    23

// nRF24L01+ Radios (A & C verified OK; B check wiring)
#define CE_PIN_A        5
#define CSN_PIN_A       17
#define CE_PIN_B        16
#define CSN_PIN_B       4
#define CE_PIN_C        15
#define CSN_PIN_C       2   // ESP32 strapping pin

// 5-Way Navigation Buttons (INPUT_PULLUP; LOW = pressed)
#define BTN_UP_PIN      26
#define BTN_OK_PIN      32
#define BTN_DOWN_PIN    33
#define BTN_RIGHT_PIN   27
#define BTN_LEFT_PIN    25

// NeoPixel RGB LED (1x WS2812B, NEO_GRB + NEO_KHZ800)
#define NEOPIXEL_PIN    14
#define NEOPIXEL_COUNT  1
