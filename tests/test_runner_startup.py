from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
import socket
import urllib.request
import http.server
import os
from unittest.mock import patch
import unittest

from motionrun.startup import GameHTTPServer, configure_vpython, restore_http_server, wait_and_open


class StartupTests(unittest.TestCase):
    def test_lazy_backend_keeps_threaded_server_until_first_response(self):
        original = http.server.HTTPServer
        with patch.dict(os.environ), patch("motionrun.startup.threading.Thread"):
            try:
                configure_vpython()
                self.assertIs(http.server.HTTPServer, GameHTTPServer)
                # Simulate VPython importing the backend after its top-level
                # module has loaded, rather than during import vpython.
                captured_server = http.server.HTTPServer
                restore_http_server()
                self.assertIs(http.server.HTTPServer, original)
                self.assertIs(captured_server, GameHTTPServer)
            finally:
                restore_http_server()

    def test_idle_browser_socket_does_not_block_game_page(self):
        accepted = threading.Event()

        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                accepted.set()

            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"game assets available")

            def log_message(self, *args):
                pass

        server = GameHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        idle = socket.create_connection(server.server_address)
        try:
            self.assertTrue(accepted.wait(1))
            client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with client.open(f"http://127.0.0.1:{server.server_port}/", timeout=1) as response:
                self.assertEqual(response.read(), b"game assets available")
        finally:
            idle.close()
            server.shutdown()
            server.server_close()

    def test_browser_opens_only_after_server_answers(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append(self.path)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ready")

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        url = f"http://127.0.0.1:{server.server_port}/"
        opened = []

        def opener(address):
            self.assertEqual(requests, ["/"])
            opened.append(address)
            return True

        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            self.assertTrue(wait_and_open(url, opener=opener, timeout=2))
            self.assertEqual(opened, [url])
        finally:
            server.shutdown()
            server.server_close()

    def test_failed_server_does_not_open_browser(self):
        opened = []
        self.assertFalse(wait_and_open("http://127.0.0.1:1/", opener=opened.append, timeout=0.01))
        self.assertEqual(opened, [])


if __name__ == "__main__":
    unittest.main()
