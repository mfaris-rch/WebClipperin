import json
import re
import socket
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
import sys
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import db, pipeline
from app.main import app


class TestCleanupAndProjectDelete(unittest.TestCase):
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
        for _ in range(30):
            try:
                urllib.request.urlopen(cls.base + "/api/settings", timeout=1)
                break
            except Exception:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.srv.should_exit = True

    def _req(self, method, path, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        hdrs = {"Content-Type": "application/json"} if data is not None else {}
        r = urllib.request.Request(self.base + path, data=data, headers=hdrs, method=method)
        try:
            resp = urllib.request.urlopen(r, timeout=5)
            return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_delete_project_removes_physical_files_only(self):
        vid_a = "up_testdel_a"
        vid_b = "up_testkeep_b"
        files_a = [
            pipeline.DATA / f"{vid_a}.mp4",
            pipeline.DATA / f"{vid_a}.wav",
            pipeline.DATA / f"{vid_a}_thumb.jpg",
            pipeline.DATA / f"{vid_a}_clip0_9x16.mp4",
            pipeline.DATA / f"{vid_a}_clip0_9x16.srt",
            pipeline.DATA / f"{vid_a}_clip0_9x16.ass",
        ]
        keep_b = pipeline.DATA / f"{vid_b}.mp4"
        for p in files_a + [keep_b]:
            p.write_bytes(b"dummy-bytes-12345")

        pid_a = db.save_project(
            vid_a, f"upload://{vid_a}.mp4",
            {"title": "A", "duration": 10, "thumbnail": f"/api/download/{vid_a}_thumb.jpg"},
            [], [], "subtitle",
        )
        db.save_render(pid_a, 0, 0, 10, "9:16", "A", f"{vid_a}_clip0_9x16.mp4")
        pid_b = db.save_project(
            vid_b, f"upload://{vid_b}.mp4",
            {"title": "B", "duration": 10, "thumbnail": ""},
            [], [], "subtitle",
        )

        try:
            st, res = self._req("DELETE", f"/api/projects/{pid_a}")
            self.assertEqual(st, 200)
            self.assertTrue(res["ok"])
            for p in files_a:
                self.assertFalse(p.exists(), f"Orphan file still exists: {p}")
            self.assertTrue(keep_b.exists(), "Other project file must NOT be deleted")
        finally:
            db.delete_project(pid_b)
            keep_b.unlink(missing_ok=True)

    def test_cleanup_requires_confirm_and_preserves_active_and_cookies(self):
        st, _ = self._req("POST", "/api/cleanup")
        self.assertEqual(st, 400)
        st2, _ = self._req("POST", "/api/cleanup", {"confirm": False})
        self.assertEqual(st2, 400)

        orphan = pipeline.DATA / "orphan_temp_cache_999.tmp"
        orphan.write_bytes(b"x" * 2048)
        ck = pipeline.DATA / "cookies.txt"
        had_ck = ck.exists()
        if not had_ck:
            ck.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")

        try:
            st3, res = self._req("POST", "/api/cleanup", {"confirm": True})
            self.assertEqual(st3, 200)
            self.assertGreaterEqual(res["deleted"], 1)
            self.assertFalse(orphan.exists())
            self.assertTrue(ck.exists(), "cookies.txt must NEVER be deleted by cleanup")
            self.assertTrue((pipeline.DATA / "clipku.db").exists())
            self.assertTrue((pipeline.DATA / "eval.json").exists())
        finally:
            orphan.unlink(missing_ok=True)
            if not had_ck:
                ck.unlink(missing_ok=True)

    def test_run_sh_defaults_localhost(self):
        sh_txt = (Path(__file__).resolve().parent.parent / "run.sh").read_text(encoding="utf-8")
        self.assertIn("127.0.0.1", sh_txt)
        self.assertNotIn("--host 0.0.0.0", sh_txt)

    def test_docker_compose_publishes_localhost_only(self):
        # AUDIT-F01: port Docker default hanya untuk komputer ini (buka ke LAN harus disengaja)
        yml = (Path(__file__).resolve().parent.parent / "docker-compose.yml").read_text(encoding="utf-8")
        ports = re.findall(r'^\s*-\s*"([^"]*:\d+)"\s*$', yml, re.M)
        self.assertTrue(ports, "baris ports tidak ditemukan")
        for p in ports:
            self.assertTrue(p.startswith("127.0.0.1:"), p)


if __name__ == "__main__":
    unittest.main()
