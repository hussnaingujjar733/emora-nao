"""Start the local EMORA site and Webots simulator with paid APIs disabled."""
import argparse
import os
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


def require_free(port):
    with socket.socket() as check:
        if os.name != "nt":
            check.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            check.bind(("127.0.0.1", port))
        except OSError as error:
            raise RuntimeError(f"Port {port} is already in use. Close the other Studio instance first.") from error


def ready(url, children, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        exited = next((name for name, child in children if child.poll() is not None), None)
        if exited:
            raise RuntimeError(f"{exited} stopped. See the startup message above.")
        try:
            with urlopen(url, timeout=1):
                return
        except (URLError, TimeoutError):
            time.sleep(0.25)
    raise RuntimeError(f"Timed out waiting for {url}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--webots", help="Path to the Webots executable if it is not on PATH.")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    webots = args.webots or os.getenv("WEBOTS_EXECUTABLE") or shutil.which("webots")
    node = shutil.which("node")
    vite = root / "frontend/node_modules/vite/bin/vite.js"
    if not webots:
        parser.error("Install Webots and pass --webots with the full executable path.")
    if not node or not vite.is_file():
        parser.error("Install Node.js and run npm --prefix frontend ci.")
    world = root / "simulation/webots/worlds/emora_nao.wbt"
    settings = {**os.environ, "EMORA_ENABLE_PAID_API": "0",
                "EMORA_SIMULATOR_TOKEN": secrets.token_urlsafe(),
                "EMORA_SIMULATOR_API": "http://127.0.0.1:8765"}
    children = []

    def start(name, command, directory=root):
        child = subprocess.Popen(command, cwd=directory, env=settings, start_new_session=os.name != "nt")
        children.append((name, child))

    try:
        require_free(8765)
        require_free(3000)
        start("Backend", [sys.executable, "-m", "uvicorn", "backend.main:create_app", "--factory", "--port", "8765"])
        ready("http://127.0.0.1:8765/api/health", children, 15)
        start("Frontend", [node, str(vite), "--host", "127.0.0.1"], root / "frontend")
        ready("http://127.0.0.1:3000/api/health", children, 15)
        start("Webots", [str(webots), "--batch", "--mode=realtime", "--stdout", "--stderr", str(world)])
        print("Studio: http://localhost:3000 — wait for Virtual controller connected.", flush=True)
        if not args.no_browser:
            webbrowser.open("http://localhost:3000")
        while all(child.poll() is None for _, child in children):
            time.sleep(0.5)
        stopped = next(name for name, child in children if child.poll() is not None)
        print(f"{stopped} closed. Stopping this Studio run.")
    except KeyboardInterrupt:
        pass
    except (OSError, RuntimeError) as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        for _, child in reversed(children):
            if child.poll() is not None:
                continue
            if os.name == "nt":
                child.terminate()
            else:
                os.killpg(child.pid, signal.SIGTERM)
        for _, child in children:
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
