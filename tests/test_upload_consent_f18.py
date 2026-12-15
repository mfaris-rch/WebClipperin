"""AUDIT-F18: izin pemrosesan wajib dicentang, ditegakkan di backend (bukan hanya di UI)."""
import json
import socket
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import pipeline  # noqa: E402
from app.main import app  # noqa: E402


def _multipart(fields, file_name, file_bytes):
    """Bangun body multipart/form-data sederhana (stdlib saja)."""
    b = "----clipku" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(
        f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{file_name}"\r\n'
        f"Content-Type: video/mp4\r\n\r\n".encode() + file_bytes + b"\r\n"
    )
    parts.append(f"--{b}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={b}"


class TestUploadConsent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        cls.port = s.getsockname()[1]
        s.close()
        cls.srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=cls.port, log_level="error"))
        cls.th = threading.Thread(target=cls.srv.run, daemon=True)
        cls.th.start()
        cls.base = f"http://127.0.0.1:{cls.port}"
        for _ in range(50):
            try:
                urllib.request.urlopen(cls.base + "/api/settings", timeout=1)
                break
            except Exception:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.srv.should_exit = True

    def _upload(self, fields):
        body, ctype = _multipart(fields, "a.mp4", b"\x00" * 4096)
        r = urllib.request.Request(self.base + "/api/upload", data=body,
                                   headers={"Content-Type": ctype}, method="POST")
        try:
            resp = urllib.request.urlopen(r, timeout=10)
            return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_upload_without_consent_field_is_rejected(self):
        before = set(pipeline.DATA.glob("up_*"))
        st, res = self._upload({})
        self.assertEqual(st, 400, res)
        self.assertIn("izin", res.get("detail", "").lower())
        # Tidak ada file upload yang tertinggal di data/
        self.assertEqual(set(pipeline.DATA.glob("up_*")), before)

    def test_upload_with_consent_false_is_rejected(self):
        st, _ = self._upload({"consent": "false"})
        self.assertEqual(st, 400)


if __name__ == "__main__":
    unittest.main()
