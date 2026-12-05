"""Open VPython only after its local HTTP server is responding."""
import os
import socket
import threading
import time
import urllib.error
import urllib.request
import webbrowser


def wait_and_open(url, opener=webbrowser.open, timeout=20.0):
    # Local game traffic must not go through environment-configured proxies.
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with client.open(url, timeout=0.5) as response:
                if response.status == 200:
                    print(f"Game server ready: {url}", flush=True)
                    print("Keep this terminal running. Click the game, then press SPACE.", flush=True)
                    # Opening a browser may block; it runs on this background thread.
                    if not opener(url):
                        print(f"Open this address in your browser: {url}", flush=True)
                    return True
        except (urllib.error.URLError, OSError):
            time.sleep(0.1)
    print("The local game server did not respond within 20 seconds. "
          "Check the terminal for a Python traceback.", flush=True)
    return False


def configure_vpython():
    # VPython supports these settings; no installed package files are changed.
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    os.environ["VPYTHON_HTTP_PORT"] = str(port)
    os.environ["VPYTHON_NO_LAUNCH_BROWSER"] = "1"
    url = f"http://127.0.0.1:{port}/"
    print(f"Starting MotionRun: {url}", flush=True)
    print("Waiting for the local VPython server...", flush=True)
    thread = threading.Thread(target=wait_and_open, args=(url,), daemon=True)
    thread.start()
    return url
