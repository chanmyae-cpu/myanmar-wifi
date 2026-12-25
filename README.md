# Myanmar WiFi — 1-Click ESP32 Flasher

Everything (ESP32 board URL, core, libraries, and hardware pinout) is pre-configured. Just put your `.ino` file in and click **FLASH ESP32**.

## How to Use
1. **Put your `.ino` file** into `firmware/` (or drag & drop it onto the web page).
2. Double-click **`build_and_flash.bat`** — *or* double-click **`start_uploader.bat`** and click the big **`FLASH ESP32`** button at `http://127.0.0.1:8766` (also hosted at https://chanmyae-cpu.github.io/myanmar-wifi/).
3. **Update anytime:** Click **`Update`** in the top-right (or double-click **`update_repo.bat`**) to pull repo updates and refresh Arduino cores/libraries automatically.

## Pre-Configured Hardware Pinout (`firmware/my_firmware/hardware_pins.h`)
- **OLED (SSD1306 `128×64`, `0x3C`):** `SDA = 21`, `SCL = 22`
- **Buttons (`INPUT_PULLUP`, Active LOW):** `UP = 26`, `OK = 32`, `DOWN = 33`, `RIGHT = 27`, `LEFT = 25`
- **SPI (`SCK 18, MISO 19, MOSI 23`):** Radio A (`5, 17`), Radio B (`16, 4`), Radio C (`15, 2`)
- **NeoPixel:** `GPIO 14`
