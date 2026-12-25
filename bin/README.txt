# Place exported Arduino .bin files here to flash instantly with flash_bin.bat or the Web Uploader.
#
# Supported layouts:
#   1) Full 4-file set: bootloader.bin + partitions.bin + boot_app0.bin + firmware.bin
#   2) Single merged binary: merged.bin (flashed at 0x0)
#   3) Single app binary: any *.bin (flashed at 0x10000)
