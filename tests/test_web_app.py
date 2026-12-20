"""Local HTTP integration checks for the optional web interface."""
import http.cookiejar
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request


@unittest.skipUnless(importlib.util.find_spec("fastapi") and importlib.util.find_spec("uvicorn"),
                     "Install requirements-web.txt to test the web interface")
class WebAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        cls.base = f"http://127.0.0.1:{port}"
        cls.server = subprocess.Popen(
            [sys.executable, "-B", "-m", "uvicorn", "web_app:app", "--host", "127.0.0.1", "--port", str(port)],
            cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        cls.client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        for _ in range(60):
            try:
                cls.get("/api/workspace")
                return
            except OSError:
                if cls.server.poll() is not None:
                    break
                time.sleep(.5)
        cls.server.terminate()
        raise RuntimeError("Local web server failed to start")

    @classmethod
    def tearDownClass(cls):
        cls.server.terminate()
        cls.server.wait(timeout=10)

    @classmethod
    def get(cls, path):
        with cls.client.open(cls.base + path, timeout=10) as response:
            return json.load(response)

    @classmethod
    def post(cls, path, data):
        request = urllib.request.Request(cls.base + path, data=json.dumps(data).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
        with cls.client.open(request, timeout=15) as response:
            return json.load(response)

    def test_workspace_sql_and_evaluation(self):
        workspace = self.get("/api/workspace")
        self.assertTrue(workspace["demo"])
        self.assertEqual(self.post("/api/sql", {"sql": "SELECT COUNT(*) FROM dataset"})["rows"], [[5000]])
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.post("/api/sql", {"sql": "DELETE FROM dataset"})
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()
        report = self.post("/api/evaluate", {"benchmark": workspace["benchmark"], "count": 1})
        self.assertEqual(report["result_accuracy"], 1)
        with self.assertRaises(urllib.error.HTTPError) as denied:
            self.post("/api/ask", {"question": "Count rows", "consent": False})
        denied.exception.close()

    def test_upload_and_reset(self):
        request = urllib.request.Request(self.base + "/api/upload", data=b"city,value\nPune,10\nDelhi,20\n",
                                         headers={"Content-Type": "text/csv", "X-Filename": "cities.csv"}, method="POST")
        with self.client.open(request, timeout=10) as response:
            workspace = json.load(response)
        self.assertFalse(workspace["demo"])
        self.assertEqual(workspace["rows"], 2)
        self.assertEqual(self.post("/api/sql", {"sql": "SELECT SUM(value) FROM dataset"})["rows"], [[30]])
        self.assertTrue(self.post("/api/demo", {})["demo"])

    def test_custom_interface_assets(self):
        with self.client.open(self.base + "/", timeout=10) as response:
            self.assertIn(b"Analyst Station", response.read())
        with self.client.open(self.base + "/assets/station.css", timeout=10) as response:
            self.assertIn(b"--lime", response.read())


if __name__ == "__main__":
    unittest.main()
