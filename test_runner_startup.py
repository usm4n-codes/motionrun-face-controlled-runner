from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
import unittest

from runner_startup import wait_and_open


class StartupTests(unittest.TestCase):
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
