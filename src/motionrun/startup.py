"""Open VPython only after its local HTTP server is responding."""
import os
import socket
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import http.server
import sys

_original_http_server = http.server.HTTPServer
_scene_ready = threading.Event()


class GameHTTPServer(http.server.ThreadingHTTPServer):
    """Do not let a browser's idle preconnect block every asset request."""

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(10)
        return connection, address


def restore_http_server():
    http.server.HTTPServer = _original_http_server


def scene_ready():
    _scene_ready.set()
    print("Game scene ready. Click the game and press SPACE to start.", flush=True)


def watch_graphics(url):
    deadline = time.monotonic() + 25
    connected = False
    while not _scene_ready.wait(0.25):
        backend = sys.modules.get("vpython.no_notebook")
        if not connected and getattr(backend, "websocketserving", False):
            connected = True
            print("Browser graphics connected. Building game scene...", flush=True)
        if time.monotonic() >= deadline:
            if not connected:
                print(f"Still waiting for browser graphics. Open {url} in Edge or Chrome. "
                      "Keep this terminal running; an old tab uses a different port.", flush=True)
            else:
                print("Graphics connected, but scene setup is taking longer than expected.", flush=True)
            return


def wait_and_open(url, opener=webbrowser.open, timeout=20.0):
    # Local game traffic must not go through environment-configured proxies.
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with client.open(url, timeout=0.5) as response:
                if response.status == 200:
                    response.read()
                    # VPython creates its backend lazily on the first object,
                    # not necessarily during import vpython. Only now has the
                    # backend captured GameHTTPServer and started its instance.
                    restore_http_server()
                    print(f"HTTP server ready: {url}", flush=True)
                    print("Waiting for browser graphics connection...", flush=True)
                    # Opening a browser may block; it runs on this background thread.
                    if not opener(url):
                        print(f"Open this address in your browser: {url}", flush=True)
                    return True
        except (urllib.error.URLError, OSError):
            time.sleep(0.1)
    print(f"The local game server did not respond within {timeout:g} seconds. "
          "Check the terminal for a Python traceback.", flush=True)
    return False


def configure_vpython(open_browser=True):
    # VPython supports these settings; no installed package files are changed.
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    os.environ["VPYTHON_HTTP_PORT"] = str(port)
    os.environ["VPYTHON_NO_LAUNCH_BROWSER"] = "1"
    # Leave this installed until the FIRST HTTP response, including across the
    # lazy vpython import. Restoring immediately after import is too early.
    http.server.HTTPServer = GameHTTPServer
    _scene_ready.clear()
    url = f"http://127.0.0.1:{port}/"
    print(f"Starting MotionRun: {url}", flush=True)
    print("Waiting for the local VPython server...", flush=True)
    options = {} if open_browser else {"opener": lambda address: True}
    thread = threading.Thread(target=wait_and_open, args=(url,), kwargs=options, daemon=True)
    thread.start()
    threading.Thread(target=watch_graphics, args=(url,), daemon=True).start()
    return url
