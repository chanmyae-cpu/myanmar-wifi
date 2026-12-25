"""Unit tests for Myanmar WiFi uploader configuration and .bin layout resolution."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

from setup_env import load_config, find_arduino_cli
from uploader import resolve_flash_plan


def test_config_schema():
    cfg = load_config()
    assert cfg["board_manager_urls"], "board_manager_urls must not be empty"
    assert cfg["fqbn"].startswith("esp32:esp32:"), f"Unexpected FQBN: {cfg['fqbn']}"
    assert isinstance(cfg["libraries"], list) and len(cfg["libraries"]) >= 3
    print("PASS test_config_schema")


def test_resolve_flash_plans():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        # 1) Single app .bin
        app = d / "custom.bin"
        app.write_bytes(b"\xE9" + b"\x00" * 64)
        mode, segs = resolve_flash_plan(d)
        assert mode == "app@0x10000" and segs == [("0x10000", app)]

        # 2) Merged .bin takes priority over single app .bin
        merged = d / "my_merged.bin"
        merged.write_bytes(b"\xE9" + b"\x00" * 64)
        mode, segs = resolve_flash_plan(d)
        assert mode == "merged@0x0" and segs == [("0x0", merged)]

        # 3) Full 4-part set takes top priority
        for name in ("bootloader.bin", "partitions.bin", "boot_app0.bin", "firmware.bin"):
            (d / name).write_bytes(b"\x00" * 32)
        mode, segs = resolve_flash_plan(d)
        assert mode == "full-4part" and [o for o, _ in segs] == ["0x1000", "0x8000", "0xe000", "0x10000"]
    print("PASS test_resolve_flash_plans")


def test_arduino_cli_found():
    cli = find_arduino_cli()
    assert Path(cli).is_file(), f"arduino-cli missing at {cli}"
    print(f"PASS test_arduino_cli_found ({cli})")


if __name__ == "__main__":
    test_config_schema()
    test_resolve_flash_plans()
    test_arduino_cli_found()
    print("ALL UPLOADER TESTS PASSED")
