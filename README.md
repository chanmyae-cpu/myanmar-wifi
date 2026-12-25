# Myanmar WiFi — ESP32 Instant Firmware Uploader & Setup

Self-contained Arduino Board/Library setup + 1-click ESP32 Compiler & `.bin` Flasher tailored to your verified ESP32 hardware setup (`ESP32-D0WD-V3`, `COM6` CP210x, `128×64` SSD1306 OLED, 5-way buttons, NeoPixel, and nRF24 pinout).

## Quick Start

1. **Customize Your Board URL, Core, FQBN & Libraries** in [`config.json`](config.json) (or edit them inside the Web Uploader UI):
   - Board Manager URLs (`board_manager_urls`)
   - Core version (`core`, e.g. `esp32:esp32@2.0.11`)
   - Board & Partition Scheme (`fqbn`, e.g. `esp32:esp32:node32s:UploadSpeed=921600,FlashFreq=80,PartitionScheme=no_ota`)
   - Libraries (`libraries`: `U8g2`, `RF24`, `Adafruit NeoPixel`, etc.)
2. **Run 1-Click Arduino Environment Setup:**
   - Double-click **`setup_arduino.bat`** to write `arduino-cli.yaml` and install your exact board core & libraries.
3. **Add Your Code or `.bin` Files & Flash Instantly:**
   - **Option A (From Source `.ino`):** Put your sketch code inside `firmware/my_firmware/my_firmware.ino` (using `#include "hardware_pins.h"`), then double-click **`build_and_flash.bat`**.
   - **Option B (From Exported `.bin`):** Drop your `.bin` file(s) from Arduino IDE (*Sketch → Export Compiled Binary*) into `bin/`, then double-click **`flash_bin.bat`**.
   - **Option C (Browser Web UI):** Double-click **`start_uploader.bat`** (opens `http://127.0.0.1:8766`, or open the GitHub Pages URL while the bridge is running) to drag-and-drop `.bin` files, edit board/library config, and compile/flash in 1 click.

## Verified Hardware Pinout (`firmware/my_firmware/hardware_pins.h`)
- **OLED (SSD1306 128×64, `0x3C`, up to `800 kHz`):** `SDA = 21`, `SCL = 22`
- **SPI Bus:** `SCK = 18`, `MISO = 19`, `MOSI = 23`
- **nRF24L01+:** Radio A (`CE=5, CSN=17`), Radio B (`CE=16, CSN=4`), Radio C (`CE=15, CSN=2`)
- **Buttons (`INPUT_PULLUP`, Active LOW):** `UP=26`, `OK=32`, `DOWN=33`, `RIGHT=27`, `LEFT=25`
- **NeoPixel (1 LED):** `GPIO 14`
