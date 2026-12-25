"""Clean Local Bridge for Myanmar WiFi 1-Click ESP32 Flasher (http://127.0.0.1:8766)."""

from __future__ import annotations

import argparse
import json
import re
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from setup_env import CONFIG_PATH, REPO_ROOT, load_config, setup_environment
from uploader import (
    auto_detect_sketch_dir,
    check_repo_update,
    compile_sketch,
    flash_device,
    list_serial_ports,
    update_repo_and_tools,
)

INDEX_HTML = REPO_ROOT / "index.html"
op_lock = threading.Lock()


class UploaderHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print(f"[UPLOADER] {self.address_string()} - {fmt % args}")

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")

    def _json(self, data: dict, status: int = 200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            if not INDEX_HTML.is_file():
                self._json({"ok": False, "error": "index.html missing"}, 404)
                return
            raw = INDEX_HTML.read_bytes()
            self.send_response(200)
            self._cors()
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if parsed.path == "/api/status":
            cfg = load_config()
            ports, default_port = list_serial_ports()
            sk = auto_detect_sketch_dir(cfg)
            ino_files = sorted(p.name for p in sk.glob("*.ino")) if sk.is_dir() else []
            bin_dir = (REPO_ROOT / cfg.get("bin_dir", "bin")).resolve()
            bins = [{"name": f.name, "size": f.stat().st_size} for f in sorted(bin_dir.glob("*.bin"))] if bin_dir.is_dir() else []
            self._json({
                "ok": True,
                "ports": ports,
                "default_port": default_port,
                "sketch_name": ino_files[0] if ino_files else sk.name,
                "sketch_dir": str(sk.relative_to(REPO_ROOT)) if str(sk).startswith(str(REPO_ROOT)) else str(sk),
                "bins": bins,
                "config": cfg,
            })
            return

        if parsed.path == "/api/update_check":
            self._json(check_repo_update())
            return

        if parsed.path == "/api/ports":
            ports, default_port = list_serial_ports()
            self._json({"ok": True, "ports": ports, "default": default_port})
            return

        if parsed.path == "/api/config":
            self._json({"ok": True, "config": load_config()})
            return

        if parsed.path == "/api/bins":
            cfg = load_config()
            bin_dir = (REPO_ROOT / cfg.get("bin_dir", "bin")).resolve()
            files = [{"name": f.name, "size": f.stat().st_size} for f in sorted(bin_dir.glob("*.bin"))] if bin_dir.is_dir() else []
            self._json({"ok": True, "files": files})
            return

        self._json({"ok": False, "error": "not_found"}, 404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        req_port = qs.get("port", [None])[0]

        if parsed.path == "/api/config":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                incoming = json.loads(self.rfile.read(length).decode("utf-8"))
                cfg = load_config()
                for key in ("board_manager_urls", "core", "fqbn", "baud", "flash_mode", "flash_freq", "flash_size", "sketch_dir", "libraries"):
                    if key in incoming:
                        cfg[key] = incoming[key]
                CONFIG_PATH.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
                self._json({"ok": True, "config": cfg})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 400)
            return

        if parsed.path == "/api/update":
            with op_lock:
                ok, out = update_repo_and_tools()
            self._json({"ok": ok, "output": out[-3000:]}, 200 if ok else 500)
            return

        if parsed.path == "/api/setup":
            with op_lock:
                ok, out = setup_environment()
            self._json({"ok": ok, "output": out[-3000:]}, 200 if ok else 500)
            return

        if parsed.path == "/api/compile":
            with op_lock:
                ok, out = compile_sketch()
            self._json({"ok": ok, "output": out[-3000:]}, 200 if ok else 500)
            return

        if parsed.path == "/api/flash":
            bin_name = qs.get("bin", [None])[0]
            try:
                cfg = load_config()
                explicit = None
                if bin_name:
                    safe = re.sub(r"[^a-zA-Z0-9._-]+", "", bin_name)
                    explicit = (REPO_ROOT / cfg.get("bin_dir", "bin") / safe).resolve()
                with op_lock:
                    ok, used_port, out = flash_device(req_port, explicit, cfg)
                self._json({"ok": ok, "port": used_port, "output": out[-3000:]}, 200 if ok else 500)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
            return

        if parsed.path in ("/api/compile_flash", "/api/flash_now"):
            try:
                with op_lock:
                    ok_c, out_c = compile_sketch()
                    if not ok_c:
                        self._json({"ok": False, "stage": "compile", "output": out_c[-3000:]}, 500)
                        return
                    ok_f, used_port, out_f = flash_device(req_port)
                self._json({"ok": ok_f, "port": used_port, "output": (out_c[-1200:] + "\n--- FLASH ---\n" + out_f[-1800:])}, 200 if ok_f else 500)
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
            return

        if parsed.path == "/api/upload_sketch":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1:
                    self._json({"ok": False, "error": "Empty sketch file"}, 400)
                    return
                raw_name = qs.get("name", ["sketch.ino"])[0]
                safe = re.sub(r"[^a-zA-Z0-9._-]+", "_", raw_name)
                cfg = load_config()
                if safe.lower().endswith(".ino"):
                    stem = Path(safe).stem
                    target_dir = (REPO_ROOT / "firmware" / stem).resolve()
                    target_dir.mkdir(parents=True, exist_ok=True)
                    (target_dir / safe).write_bytes(self.rfile.read(length))
                    cfg["sketch_dir"] = f"firmware/{stem}"
                    CONFIG_PATH.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
                    self._json({"ok": True, "name": safe, "sketch_dir": cfg["sketch_dir"], "size": length})
                else:
                    cur = auto_detect_sketch_dir(cfg)
                    cur.mkdir(parents=True, exist_ok=True)
                    (cur / safe).write_bytes(self.rfile.read(length))
                    self._json({"ok": True, "name": safe, "sketch_dir": cfg["sketch_dir"], "size": length})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
            return

        if parsed.path == "/api/upload_bin":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 16:
                    self._json({"ok": False, "error": "Empty .bin payload"}, 400)
                    return
                raw_name = qs.get("name", ["firmware.bin"])[0]
                safe = re.sub(r"[^a-zA-Z0-9._-]+", "_", raw_name)
                if not safe.lower().endswith(".bin"):
                    safe += ".bin"
                cfg = load_config()
                bin_dir = (REPO_ROOT / cfg.get("bin_dir", "bin")).resolve()
                bin_dir.mkdir(parents=True, exist_ok=True)
                (bin_dir / safe).write_bytes(self.rfile.read(length))
                self._json({"ok": True, "name": safe, "size": length})
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
            return

        self._json({"ok": False, "error": "not_found"}, 404)


def main():
    parser = argparse.ArgumentParser(description="Myanmar WiFi 1-Click Flasher Bridge")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    server = ThreadingHTTPServer((args.host, args.port), UploaderHandler)
    ports, default_port = list_serial_ports()
    print(f"Myanmar WiFi Flasher running at {url} (ports: {[p['device'] for p in ports]}, default: {default_port})")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
