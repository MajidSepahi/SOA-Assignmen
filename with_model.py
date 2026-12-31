"""Start llama-server for a single demo, then stop only the process we started."""
import argparse
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen


def launch():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", required=True, type=Path, help="Path to llama-server executable")
    parser.add_argument("--weights", required=True, type=Path, help="Qwen3-0.6B-Q8_0.gguf")
    args, rest = parser.parse_known_args()
    for path in [args.server, args.weights]:
        if not path.is_file():
            parser.error(f"Cannot find {path}")
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", 8088)) == 0:
            parser.error("Port 8088 is in use. If the correct model is running, use main.py.")
    name = "Qwen3-0.6B"
    cmd = [str(args.server.resolve()), "--model", str(args.weights.resolve()),
           "--host", "127.0.0.1", "--port", "8088", "--threads", "5",
           "-c", "4096", "--alias", name, "--jinja"]
    process = subprocess.Popen(cmd)
    try:
        for _ in range(120):
            if process.poll() is not None:
                raise SystemExit("llama-server exited during startup. Check the log above.")
            try:
                with urlopen("http://127.0.0.1:8088/health", timeout=2) as res:
                    if json.load(res).get("status") == "ok":
                        break
            except OSError:
                pass
            time.sleep(1)
        else:
            raise SystemExit("Model startup timed out")
        app = Path(__file__).with_name("main.py")
        return subprocess.call([sys.executable, str(app), *rest, "--model", name, "--port", "8088"])
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    sys.exit(launch())
