"""Instant ESP32 Auto-Setup, Compiler, Updater & Flasher for Myanmar WiFi."""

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

from setup_env import CLI_YAML_PATH, REPO_ROOT, find_arduino_cli, load_config, setup_environment, write_arduino_yaml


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
    raise RuntimeError("No ESP32 USB port found. Plug in your ESP32 via USB.")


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


def auto_detect_sketch_dir(cfg: Optional[dict] = None) -> Path:
    """Resolve active sketch dir; auto-wraps a loose .ino placed directly in firmware/."""
    cfg = cfg or load_config()
    fw_root = REPO_ROOT / "firmware"
    fw_root.mkdir(parents=True, exist_ok=True)

    # If user dropped a loose *.ino directly in firmware/, move it into firmware/<stem>/<stem>.ino
    loose = sorted(fw_root.glob("*.ino"))
    if loose:
        ino = loose[0]
        dest_dir = fw_root / ino.stem
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(ino), str(dest_dir / ino.name))
        return dest_dir

    raw = str(cfg.get("sketch_dir", "firmware/my_firmware")).strip()
    cand = Path(raw)
    resolved = cand.resolve() if cand.is_absolute() else (REPO_ROOT / cand).resolve()
    if resolved.is_file() and resolved.suffix.lower() == ".ino":
        resolved = resolved.parent
    if resolved.is_dir() and list(resolved.glob("*.ino")):
        return resolved

    # Fallback: pick first subfolder in firmware/ containing an .ino
    for sub in sorted(fw_root.iterdir()):
        if sub.is_dir() and list(sub.glob("*.ino")):
            return sub
    return resolved


def check_repo_update() -> dict:
    """Check if local repo is behind origin/main."""
    try:
        subprocess.run(["git", "-C", str(REPO_ROOT), "fetch", "origin", "main", "--quiet"], capture_output=True, timeout=10)
        local_sha = subprocess.check_output(["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "HEAD"], text=True).strip()
        remote_sha = subprocess.check_output(["git", "-C", str(REPO_ROOT), "rev-parse", "--short", "origin/main"], text=True).strip()
        return {"ok": True, "local": local_sha, "remote": remote_sha, "out_of_date": local_sha != remote_sha}
    except Exception as e:
        return {"ok": False, "local": "?", "remote": "?", "out_of_date": False, "error": str(e)}


def update_repo_and_tools() -> tuple[bool, str]:
    """Pull latest repo updates and refresh Arduino core/libraries if needed."""
    logs: list[str] = []
    try:
        proc = subprocess.run(["git", "-C", str(REPO_ROOT), "pull", "--ff-only", "origin", "main"], capture_output=True, text=True, timeout=25)
        logs.append("[GIT] " + ((proc.stdout or "") + (proc.stderr or "")).strip())
    except Exception as e:
        logs.append(f"[GIT] Skip/Error: {e}")

    ok_env, out_env = setup_environment(install_core=True, install_libs=True)
    logs.append(out_env)
    return ok_env, "\n".join(logs)


def resolve_flash_plan(bin_dir: Path, explicit_bin: Optional[Path] = None) -> tuple[str, list[tuple[str, Path]]]:
    if explicit_bin is not None:
        if not explicit_bin.is_file():
            raise FileNotFoundError(f"Binary not found: {explicit_bin}")
        name_l = explicit_bin.name.lower()
        if "merged" in name_l or "full" in name_l:
            return "merged@0x0", [("0x0", explicit_bin)]
        return "app@0x10000", [("0x10000", explicit_bin)]

    bl, pt, ba, fw = bin_dir / "bootloader.bin", bin_dir / "partitions.bin", bin_dir / "boot_app0.bin", bin_dir / "firmware.bin"
    if bl.is_file() and pt.is_file() and fw.is_file():
        segs: list[tuple[str, Path]] = [("0x1000", bl), ("0x8000", pt)]
        if ba.is_file():
            segs.append(("0xe000", ba))
        segs.append(("0x10000", fw))
        return "full-4part", segs

    for cand in sorted(bin_dir.glob("*.bin")):
        if "merged" in cand.name.lower() or "full" in cand.name.lower():
            return "merged@0x0", [("0x0", cand)]

    bins = sorted(bin_dir.glob("*.bin"))
    if bins:
        return "app@0x10000", [("0x10000", bins[0])]

    raise FileNotFoundError(f"No .bin files found in {bin_dir}. Put your .ino in firmware/ and click Flash.")


def compile_sketch(cfg: Optional[dict] = None) -> tuple[bool, str]:
    cfg = cfg or load_config()
    cli = find_arduino_cli()
    yaml_path = write_arduino_yaml(cfg)
    sketch_dir = auto_detect_sketch_dir(cfg)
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

    # Auto-install missing libraries / core once if compile reports missing header/platform
    if proc.returncode != 0 and ("No such file or directory" in out or "Platform" in out or "not installed" in out):
        ok_s, out_s = setup_environment(install_core=True, install_libs=True)
        if ok_s:
            proc = subprocess.run(cmd, capture_output=True, text=True)
            out = "[AUTO-SETUP RAN]\n" + ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()

    if proc.returncode != 0:
        return False, out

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
        if "PermissionError" in combined or "Access is denied" in combined or "the port doesn't exist" in combined:
            return False, target_port, f"Port {target_port} is busy. Close Arduino IDE / Serial Monitor and try again.\n{combined}"
        if "No serial data received" in combined or "Failed to connect to ESP32" in combined:
            return False, target_port, f"ESP32 did not respond on {target_port}. Turn ON power or hold BOOT for 2s while flashing.\n{combined}"
        return False, target_port, combined
    return True, target_port, combined


def main() -> int:
    parser = argparse.ArgumentParser(description="Myanmar WiFi — 1-Click ESP32 Flasher")
    parser.add_argument("--compile", action="store_true")
    parser.add_argument("--flash", action="store_true")
    parser.add_argument("--update", action="store_true")
    parser.add_argument("--port", default=None)
    parser.add_argument("--bin", default=None)
    args = parser.parse_args()

    if args.update:
        ok, out = update_repo_and_tools()
        print(out)
        return 0 if ok else 1

    if not args.compile and not args.flash:
        args.compile = True
        args.flash = True

    cfg = load_config()
    if args.compile:
        print(f"Compiling {auto_detect_sketch_dir(cfg).name}...")
        ok, out = compile_sketch(cfg)
        print(out)
        if not ok:
            print("COMPILE FAILED.", file=sys.stderr)
            return 1
        print("COMPILE OK!\n")

    if args.flash:
        explicit = Path(args.bin).resolve() if args.bin else None
        ok, target_port, out = flash_device(args.port, explicit, cfg)
        print(out)
        if not ok:
            print(f"FLASH FAILED on {target_port}.", file=sys.stderr)
            return 1
        print(f"\nSUCCESS: Flashed ESP32 on {target_port}!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
