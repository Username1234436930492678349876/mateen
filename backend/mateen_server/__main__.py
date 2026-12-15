"""python -m mateen_server [--lan] [--port N] [--engine faster-whisper|nemo|none] [--model NAME]"""
from __future__ import annotations

import argparse
import logging
import socket
import sys

import uvicorn

from .app import create_app
from .config import ROOT, Settings, load_env_file


def _lan_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))   # no packets are sent; picks the LAN interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main() -> None:
    ap = argparse.ArgumentParser(description="Mateen local recognition backend")
    ap.add_argument("--lan", action="store_true",
                    help="listen on the local network (needed for the Android app). Off by default.")
    ap.add_argument("--port", type=int)
    ap.add_argument("--engine", choices=["faster-whisper", "nemo", "none"])
    ap.add_argument("--model")
    ap.add_argument("--device", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--compute-type")
    ap.add_argument("--offline", action="store_true", help="never download models (use the local cache)")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    env_keys = load_env_file(ROOT / ".env")
    if env_keys:
        logging.getLogger("mateen").info("settings from .env: %s", ", ".join(env_keys))
    s = Settings.from_env()
    if args.lan:
        s.host = "0.0.0.0"  # noqa: S104 - explicit opt-in via --lan, documented in SECURITY.md
    if args.port:
        s.port = args.port
    if args.engine:
        s.engine = args.engine
    if args.model:
        s.model = args.model
    if args.device:
        s.device = args.device
    if args.compute_type:
        s.compute_type = args.compute_type
    if args.offline:
        s.local_files_only = True
    token = s.ensure_token()
    app = create_app(s)
    print("=" * 66)
    print(" Mateen backend")
    print(f"   web client : http://127.0.0.1:{s.port}/")
    if args.lan:
        print(f"   LAN address: http://{_lan_ip()}:{s.port}   (enter this in the Android app)")
        print(f"   access token: {token}")
        print("   WARNING: reachable by devices on your network. Use only on a trusted Wi-Fi;")
        print("            never forward this port on your router.")
    print(f"   engine     : {s.engine} / {s.model} / device={s.device}")
    print("=" * 66)
    sys.stdout.flush()
    uvicorn.run(app, host=s.host, port=s.port, log_level="info", ws_max_size=1_048_576)


if __name__ == "__main__":
    main()
