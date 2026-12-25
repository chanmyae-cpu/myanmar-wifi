"""Instant ESP32 Compiler & Firmware Uploader for Myanmar WiFi."""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

import serial.tools.list_ports

from setup_env import CLI_YAML_PATH, REPO_ROOT, find_arduino_cli, load_config, write_arduino_yaml


def list_serial_ports() -> tuple[list[dict], Optional[str]]:
    ports = []
    default_port = None
    for p in serial.tools.list_ports.comports():
        info = {"device": p.device, "description": p.description or "", "hwid": p.hwid or ""}
        ports.append(info)
        hwid_u = info["hwid"].upper()
        desc_u = info["description"].upper()
        if default_port is None and any(k in hwid_u or k in desc_u for k in ("10C4:EA60", "CP210", "CH340", "CH343", "1A86:")):
            default_port = p.device
    if default_port is None and ports:
        default_port = ports[0]["device"]
    return ports, default_port


def detect_port(requested: Optional[str] = None) -> str:
    if requested:
        return requested
    _, default_port = list_serial_ports()
    if default_port:
        return default_port
    raise RuntimeError("No serial COM port detected. Plug in your ESP32 via USB.")


def find_esptool_cmd() -> list[str]:
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        matches = sorted(glob.glob(os.path.join(local_app, "Arduino15", "packages", "esp32", "tools", "esptool_py", "*", "esptool.exe")))
        if matches:
            for m in matches:
                if "4.5.1" in m:
                    return [m]
            return [matches[-1]]
    return [sys.executable, "-m", "esptool"]


def find_boot_app0() -> Optional[Path]:
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        matches = sorted(glob.glob(os.path.join(local_app, "Arduino15", "packages", "esp32", "hardware", "esp32", "*", "tools", "partitions", "boot_app0.bin")))
        if matches:
            return Path(matches[-1])
    return None


def resolve_flash_plan(bin_dir: Path, explicit_bin: Optional[Path] = None) -> tuple[str, list[tuple[str, Path]]]:
    """Return (mode_label, [(offset_hex, path), ...]) for esptool write_flash."""
    if explicit_bin is not None:
        if not explicit_bin.is_file():
            raise FileNotFoundError(f"Binary not found: {explicit_bin}")
        name_l = explicit_bin.name.lower()
        if "merged" in name_l or "full" in name_l:
            return "merged@0x0", [("0x0", explicit_bin)]
        return "app@0x10000", [("0x10000", explicit_bin)]

    # 1) Full 4-file Arduino export layout
    bl = bin_dir / "bootloader.bin"
    pt = bin_dir / "partitions.bin"
    ba = bin_dir / "boot_app0.bin"
    fw = bin_dir / "firmware.bin"
    if bl.is_file() and pt.is_file() and fw.is_file():
        segs: list[tuple[str, Path]] = [("0x1000", bl), ("0x8000", pt)]
        if ba.is_file():
            segs.append(("0xe000", ba))
        segs.append(("0x10000", fw))
        return "full-4part", segs

    # 2) Merged single binary at 0x0
    for cand in sorted(bin_dir.glob("*.bin")):
        if "merged" in cand.name.lower() or "full" in cand.name.lower():
            return "merged@0x0", [("0x0", cand)]

    # 3) Single app .bin at 0x10000
    bins = sorted(bin_dir.glob("*.bin"))
    if bins:
        return "app@0x10000", [("0x10000", bins[0])]

    raise FileNotFoundError(f"No .bin files found in {bin_dir}. Put your exported .bin there or run --compile first.")


def compile_sketch(cfg: Optional[dict] = None) -> tuple[bool, str]:
    cfg = cfg or load_config()
    cli = find_arduino_cli()
    yaml_path = write_arduino_yaml(cfg)
    raw_sketch = str(cfg.get("sketch_dir", "firmware/my_firmware")).strip()
    sketch_path = Path(raw_sketch)
    sketch_dir = sketch_path.resolve() if sketch_path.is_absolute() else (REPO_ROOT / sketch_path).resolve()
    if sketch_dir.is_file() and sketch_dir.suffix.lower() == ".ino":
        sketch_dir = sketch_dir.parent
    if not sketch_dir.is_dir():
        return False, f"Sketch folder not found: {sketch_dir}"

    bin_dir = (REPO_ROOT / cfg.get("bin_dir", "bin")).resolve()
    build_dir = REPO_ROOT / "build"
    bin_dir.mkdir(parents=True, exist_ok=True)
    build_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        cli, "--config-file", str(yaml_path),
        "compile",
        "--fqbn", cfg["fqbn"],
        "--export-binaries",
        "--build-path", str(build_dir),
        str(sketch_dir),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    if proc.returncode != 0:
        return False, out

    # Export compiled binaries into bin/ with clean standard names
    ino_name = sketch_dir.name + ".ino"
    mapping = {
        f"{ino_name}.bootloader.bin": "bootloader.bin",
        f"{ino_name}.partitions.bin": "partitions.bin",
        f"{ino_name}.bin": "firmware.bin",
    }
    for src_name, dst_name in mapping.items():
        src = build_dir / src_name
        if src.is_file():
            shutil.copy2(src, bin_dir / dst_name)
    boot_app0 = find_boot_app0()
    if boot_app0 and boot_app0.is_file():
        shutil.copy2(boot_app0, bin_dir / "boot_app0.bin")

    return True, out


def flash_device(port: Optional[str] = None, explicit_bin: Optional[Path] = None, cfg: Optional[dict] = None) -> tuple[bool, str, str]:
    cfg = cfg or load_config()
    target_port = detect_port(port)
    bin_dir = (REPO_ROOT / cfg.get("bin_dir", "bin")).resolve()
    mode, segments = resolve_flash_plan(bin_dir, explicit_bin)

    cmd = find_esptool_cmd() + [
        "--chip", "esp32",
        "--port", target_port,
        "--baud", str(cfg.get("baud", 921600)),
        "--before", "default_reset",
        "--after", "hard_reset",
        "write_flash", "-z",
        "--flash_mode", str(cfg.get("flash_mode", "dio")),
        "--flash_freq", str(cfg.get("flash_freq", "80m")),
        "--flash_size", str(cfg.get("flash_size", "4MB")),
    ]
    for offset, path in segments:
        cmd.extend([offset, str(path)])

    proc = subprocess.run(cmd, capture_output=True, text=True)
    combined = f"[MODE: {mode}] " + ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    if proc.returncode != 0:
        if "PermissionError" in combined or "Access is denied" in combined:
            return False, target_port, f"Port {target_port} is busy. Close Arduino Serial Monitor or browser tabs using {target_port}.\n{combined}"
        if "No serial data received" in combined or "Failed to connect to ESP32" in combined:
            return False, target_port, f"ESP32 did not respond on {target_port}. Turn ON power switch or hold the BOOT button for 2s while flashing.\n{combined}"
        return False, target_port, combined
    return True, target_port, combined


def main() -> int:
    parser = argparse.ArgumentParser(description="Myanmar WiFi — Instant ESP32 Compiler & Uploader")
    parser.add_argument("--compile", action="store_true", help="Compile firmware/my_firmware using config.json")
    parser.add_argument("--flash", action="store_true", help="Flash compiled/dropped .bin files to ESP32")
    parser.add_argument("--port", default=None, help="COM port (auto-detected if omitted)")
    parser.add_argument("--bin", default=None, help="Optional explicit .bin file path to flash")
    args = parser.parse_args()

    if not args.compile and not args.flash:
        args.flash = True

    cfg = load_config()
    if args.compile:
        print(f"Compiling {cfg.get('sketch_dir')} for {cfg.get('fqbn')}...")
        ok, out = compile_sketch(cfg)
        print(out)
        if not ok:
            print("COMPILE FAILED.", file=sys.stderr)
            return 1
        print("COMPILE OK — exported to bin/\n")

    if args.flash:
        explicit = Path(args.bin).resolve() if args.bin else None
        print("Flashing ESP32...")
        ok, target_port, out = flash_device(args.port, explicit, cfg)
        print(out)
        if not ok:
            print(f"FLASH FAILED on {target_port}.", file=sys.stderr)
            return 1
        print(f"\nSUCCESS: Flashed ESP32 on {target_port}!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
