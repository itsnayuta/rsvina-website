import http.client
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import ClassVar
from urllib.parse import urlencode
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "inquiries.py"
SERVE_ON_EPHEMERAL_PORT = """
import runpy
import sys
from pathlib import Path

entry = runpy.run_path(sys.argv[1])
entry['initialize']()
with entry['ThreadingHTTPServer'](('127.0.0.1', 0), entry['InquiryHandler']) as server:
    ready = Path(sys.argv[2])
    port_file = ready.with_suffix('.tmp')
    port_file.write_text(str(server.server_port), encoding='ascii')
    port_file.replace(ready)
    server.serve_forever()
"""


class InquiryTests(unittest.TestCase):
    cwd: ClassVar[Path]
    env: ClassVar[dict[str, str]]
    server: ClassVar[subprocess.Popen[bytes]]
    port: ClassVar[int]

    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.cwd = Path(directory.name)
        cls.env = dict(os.environ, RSVINA_INQUIRY_DB=str(cls.cwd / "inquiries.sqlite3"))
        ready = cls.cwd / "port.txt"
        cls.server = subprocess.Popen(
            [sys.executable, "-B", "-c", SERVE_ON_EPHEMERAL_PORT, str(SCRIPT), str(ready)],
            cwd=cls.cwd, env=cls.env,
        )
        cls.addClassCleanup(cls.stop_server)
        deadline = time.monotonic() + 10
        while not ready.is_file() and cls.server.poll() is None and time.monotonic() < deadline:
            time.sleep(0.01)
        if not ready.is_file():
            raise RuntimeError("Inquiry server did not start")
        cls.port = int(ready.read_text(encoding="ascii"))

    @classmethod
    def stop_server(cls):
        cls.server.terminate()
        cls.server.wait(timeout=10)

    def request(self, method, path, data=None, accept="application/json"):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Accept": accept}
        if data is not None:
            data = urlencode(data)
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        try:
            connection.request(method, path, body=data, headers=headers)
            response = connection.getresponse()
            return response.status, response.headers, response.read()
        finally:
            connection.close()

    def cli(self, *arguments):
        return subprocess.check_output(
            [sys.executable, "-B", str(SCRIPT), *arguments], cwd=self.cwd, env=self.env,
            text=True, encoding="utf-8", timeout=10,
        )

    def test_health_and_form_method(self):
        status, _, body = self.request("GET", "/healthz")
        self.assertEqual((status, body), (204, b""))
        status, headers, body = self.request("GET", "/api/inquiries")
        self.assertEqual(status, 405)
        self.assertEqual(headers["Allow"], "POST")
        self.assertEqual(json.loads(body), {"accepted": False})

    def test_localized_validation_error(self):
        status, headers, body = self.request("POST", "/api/inquiries", {
            "name": "Test", "company": "Example", "email": "invalid", "lang": "en",
        }, accept="text/html")
        self.assertEqual(status, 422)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn(b"We could not send your message.", body)
        self.assertIn(b'/en/contact.html#bieu-mau', body)

    def test_retry_conflict_and_delivery_acknowledgment(self):
        identifier = uuid4()
        form = {
            "name": " Example Name ", "company": "Example", "email": "tester@example.invalid",
            "request": "mau", "grade": "40", "submission_id": str(identifier),
        }
        for data, expected in ((form, 201), (form, 201), (form | {"grade": "50"}, 409)):
            with self.subTest(status=expected):
                status, headers, body = self.request("POST", "/api/inquiries", data)
                self.assertEqual(status, expected)
                self.assertEqual(headers["Cache-Control"], "no-store")
                self.assertEqual(json.loads(body), {"accepted": expected == 201})

        pending = json.loads(self.cli("pending"))
        self.assertEqual(len(pending), 1)
        self.assertEqual(set(pending[0]), {"id", "payload", "created_at"})
        self.assertEqual(pending[0]["id"], identifier.hex)
        self.assertEqual(json.loads(pending[0]["payload"]), {
            "name": "Example Name", "company": "Example", "email": "tester@example.invalid",
            "phone": "", "message": "", "request": "mau", "grade": "40",
        })
        self.assertEqual(self.cli("delivered", str(identifier)), "")
        self.assertEqual(json.loads(self.cli("pending")), [])
