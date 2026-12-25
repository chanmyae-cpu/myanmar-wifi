"""Reproducible Arduino CLI board URL, core, and library setup from config.json."""

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "config.json"
CLI_YAML_PATH = REPO_ROOT / "arduino-cli.yaml"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def find_arduino_cli() -> str:
    # 1) Bundled with Arduino IDE 2.x on Windows
    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        os.path.join(local_app, "Programs", "Arduino IDE", "resources", "app", "lib", "backend", "resources", "arduino-cli.exe"),
        r"C:\Program Files\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe",
    ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    # 2) On PATH
    found = shutil.which("arduino-cli")
    if found:
        return found
    raise FileNotFoundError(
        "arduino-cli not found. Install Arduino IDE 2.x or add arduino-cli to PATH."
    )


def write_arduino_yaml(cfg: dict) -> Path:
    urls = cfg.get("board_manager_urls", [])
    lines = ["board_manager:", "  additional_urls:"]
    for u in urls:
        lines.append(f"    - {u}")
    CLI_YAML_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return CLI_YAML_PATH


def run_step(cmd: list[str], title: str) -> tuple[bool, str]:
    print(f"==> {title}")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    if out:
        print(out)
    return proc.returncode == 0, out


def setup_environment(install_core: bool = True, install_libs: bool = True) -> tuple[bool, str]:
    cfg = load_config()
    cli = find_arduino_cli()
    yaml_path = write_arduino_yaml(cfg)
    logs: list[str] = [f"Using arduino-cli: {cli}", f"Wrote {yaml_path}"]

    ok, out = run_step([cli, "--config-file", str(yaml_path), "core", "update-index"], "Updating board index")
    logs.append(out)
    if not ok:
        return False, "\n".join(logs)

    if install_core and cfg.get("core"):
        core = cfg["core"]
        ok, out = run_step([cli, "--config-file", str(yaml_path), "core", "install", core], f"Ensuring core {core}")
        logs.append(out)
        if not ok:
            return False, "\n".join(logs)

    if install_libs:
        for lib in cfg.get("libraries", []):
            ok, out = run_step([cli, "--config-file", str(yaml_path), "lib", "install", lib], f"Ensuring library {lib}")
            logs.append(out)
            if not ok:
                return False, "\n".join(logs)

    return True, "\n".join(logs)


def main() -> int:
    ok, _ = setup_environment()
    if ok:
        print("\nSUCCESS: Arduino board URLs, ESP32 core, and libraries are ready!")
        return 0
    print("\nFAILED: See output above.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
