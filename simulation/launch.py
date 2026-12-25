"""Start the local EMORA site and Webots simulator with paid APIs disabled."""
import argparse
import os
import secrets
import select
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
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


def positive_env_int(name, default):
    value = os.getenv(name, str(default))
    if not value.isascii() or not value.isdecimal() or int(value) < 1:
        raise RuntimeError(f"{name} must be a positive integer.")
    return int(value)


def local_model_command(llama, model, alias, port, context_size, threads):
    return [
        llama, "--model", str(model.resolve()),
        "--alias", alias,
        "--host", "127.0.0.1", "--port", str(port),
        "--ctx-size", str(context_size),
        "--threads", str(threads), "--threads-batch", str(threads),
        "--batch-size", "128", "--ubatch-size", "64",
        "--parallel", "1", "--reasoning", "off", "--no-webui",
    ]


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
    parser.add_argument("--virtual-display", action="store_true", help="Run the simulator on a Linux Xvfb display.")
    parser.add_argument("--serve", action="store_true", help="Serve the built Studio and Webots view on one port.")
    parser.add_argument("--port", type=int, help="HTTP port used with --serve. Defaults to PORT or 7860.")
    parser.add_argument("--local-model", type=Path, help="Start a CPU language model from this GGUF file.")
    parser.add_argument("--llama-server", help="Path to llama-server if it is not on PATH.")
    parser.add_argument("--local-model-port", type=int, default=9091, help="Private loopback port used by llama-server.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    webots = args.webots or os.getenv("WEBOTS_EXECUTABLE") or shutil.which("webots")
    node = shutil.which("node")
    vite = root / "frontend/node_modules/vite/bin/vite.js"
    if not webots:
        parser.error("Install Webots and pass --webots with the full executable path.")
    if not args.serve and (not node or not vite.is_file()):
        parser.error("Install Node.js and run npm --prefix frontend ci.")
    dist = root / "frontend/dist"
    if args.serve and not (dist / "index.html").is_file():
        parser.error("Build the Studio first with npm --prefix frontend run build.")
    llama = args.llama_server or shutil.which("llama-server")
    if args.local_model and (not llama or not args.local_model.is_file()):
        parser.error("Local model mode requires llama-server and a GGUF model file.")
    api_port = 8765
    if args.serve:
        try:
            api_port = args.port if args.port is not None else int(os.getenv("PORT", "7860"))
        except ValueError:
            parser.error("PORT must be an integer.")
        if not 1 <= api_port <= 65535:
            parser.error("The HTTP port must be between 1 and 65535.")
    api_url = f"http://127.0.0.1:{api_port}"
    frame_dir = tempfile.TemporaryDirectory(prefix="emora-webots-view-")
    world = root / "simulation/webots/worlds/emora_nao.wbt"
    settings = {**os.environ, "EMORA_ENABLE_PAID_API": "0",
                "EMORA_SIMULATOR_TOKEN": secrets.token_urlsafe(),
                "EMORA_SIMULATOR_API": api_url,
                "EMORA_SIMULATOR_VIEW_DIR": frame_dir.name}
    if args.serve:
        settings["EMORA_FRONTEND_DIR"] = str(dist)
    if args.local_model:
        if not 1 <= args.local_model_port <= 65535 or args.local_model_port in {api_port, 3000}:
            parser.error("Choose an unused local model port separate from the Studio ports.")
        settings["EMORA_LOCAL_MODEL_PORT"] = str(args.local_model_port)
        settings.setdefault("EMORA_LOCAL_MODEL_ID", args.local_model.stem)
    children = []

    def start(name, command, directory=root, **options):
        child = subprocess.Popen(command, cwd=directory, env=settings,
                                 start_new_session=os.name != "nt", **options)
        children.append((name, child))

    def start_display():
        xvfb = shutil.which("Xvfb")
        if not xvfb or os.name != "posix":
            raise RuntimeError("The virtual display requires Xvfb on Linux.")
        reader, writer = os.pipe()
        try:
            try:
                start("Virtual display", [xvfb, "-displayfd", str(writer), "+extension", "GLX", "+render", "-screen", "0",
                                          "1024x768x24", "-noreset", "-nolisten", "tcp"], pass_fds=(writer,))
            finally:
                os.close(writer)
            deadline = time.monotonic() + 15
            report = b""
            # Xvfb can write the display number and newline separately.
            while not report.endswith(b"\n") and len(report) < 16:
                timeout = max(0, deadline - time.monotonic())
                if not select.select([reader], [], [], timeout)[0]:
                    raise RuntimeError("The virtual display did not start.")
                chunk = os.read(reader, 16 - len(report))
                if not chunk:
                    break
                report += chunk
            if not report.endswith(b"\n") or not report[:-1].isdigit():
                raise RuntimeError("Xvfb did not provide a display number.")
            settings["DISPLAY"] = ":" + report[:-1].decode("ascii")
        finally:
            os.close(reader)

    def shutdown(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, shutdown)
    try:
        require_free(api_port)
        if not args.serve:
            require_free(3000)
        if args.local_model:
            require_free(args.local_model_port)
            context_size = positive_env_int("EMORA_LLM_CTX_SIZE", 1024)
            threads = positive_env_int("EMORA_LLM_THREADS", 2)
            print(f"Local model memory settings: context={context_size}, threads={threads}, "
                  "batch=128, ubatch=64", flush=True)
            start("Local model", local_model_command(
                llama, args.local_model, settings["EMORA_LOCAL_MODEL_ID"],
                args.local_model_port, context_size, threads,
            ))
            ready(f"http://127.0.0.1:{args.local_model_port}/v1/models", children, 60)
        host = "0.0.0.0" if args.serve else "127.0.0.1"
        start("Backend", [sys.executable, "-m", "uvicorn", "backend.main:create_app", "--factory",
                          "--host", host, "--port", str(api_port)])
        ready(api_url + "/api/health", children, 15)
        studio_url = api_url
        if not args.serve:
            start("Frontend", [node, str(vite), "--host", "127.0.0.1"], root / "frontend")
            studio_url = "http://127.0.0.1:3000"
            ready(studio_url + "/api/health", children, 15)
        if args.virtual_display:
            start_display()
        webots_args = [str(webots), "--batch", "--mode=realtime", "--stdout", "--stderr"]
        if args.serve and args.virtual_display:
            webots_args.extend(["--minimize"])
        start("Webots", [*webots_args, str(world)])
        if args.serve:
            ready(api_url + "/api/simulator/ready", children, 60)
        print(f"Studio: {studio_url}", flush=True)
        if not args.no_browser and not args.serve:
            webbrowser.open(studio_url)
        while all(child.poll() is None for _, child in children):
            time.sleep(0.5)
        stopped = next(name for name, child in children if child.poll() is not None)
        print(f"{stopped} closed. Stopping this Studio run.")
        if args.serve:
            return 1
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
        frame_dir.cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
