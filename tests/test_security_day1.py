"""Regression test keamanan Hari 1 (AUDIT-F01, F02, F03)."""
import sys
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import db, main, pipeline  # noqa: E402


class TestDownloadAllowlist(unittest.TestCase):
    """AUDIT-F01: /api/download hanya menyajikan output render yang terdaftar."""

    def setUp(self):
        self.vid = "up_f01test"
        self.pid = db.save_project(
            self.vid, f"upload://{self.vid}.mp4",
            {"title": "F01", "duration": 10, "thumbnail": f"/api/download/{self.vid}_thumb.jpg"},
            [], [], "subtitle",
        )
        db.save_render(self.pid, 0, 5, 15, "9:16", "F01", f"{self.vid}_clip0_5s_9x16.mp4")
        db.save_render(self.pid, 0, 0, 60, "16:9", "Album", "album_20990101_0000.mp4")

    def tearDown(self):
        db.delete_project(self.pid)

    def test_registered_outputs_allowed(self):
        for name in (f"{self.vid}_clip0_5s_9x16.mp4", f"{self.vid}_clip0_9x16.srt",
                     f"{self.vid}_manual_1x1.ass", f"{self.vid}_clip3_16x9_nle.srt",
                     f"{self.vid}_thumb.jpg", "album_20990101_0000_tracklist.txt"):
            self.assertTrue(main._is_render_output(name), name)

    def test_secrets_and_sources_rejected(self):
        for name in ("settings.json", "cookies.txt", "clipku.db", "eval.json", f"{self.vid}.wav",
                     f"{self.vid}.mp4", f"{self.vid}_1080p.mp4", f"{self.vid}.cap.id.srt",
                     "up_lain_clip0_9x16.srt", "album_20990101_0001_tracklist.txt", "x_tracklist.txt"):
            self.assertFalse(main._is_render_output(name), name)


class TestPublicUrlGuard(unittest.TestCase):
    """AUDIT-F02: fetch URL dari pengguna menolak alamat internal/privat."""

    INTERNAL = (
        "http://127.0.0.1/", "http://localhost:8000/admin", "http://127.1/", "http://0x7f000001/",
        "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://10.0.0.1/", "http://172.16.5.4/",
        "http://192.168.1.1/", "http://169.254.169.254/latest/meta-data/", "http://100.64.0.1/",
        "http://0.0.0.0/", "http://224.0.0.1/", "file:///C:/Windows/win.ini", "ftp://8.8.8.8/",
        "gopher://8.8.8.8/", "http:///nohost", "",
    )

    def test_internal_rejected(self):
        for u in self.INTERNAL:
            self.assertIsNotNone(pipeline.public_url_error(u), u)

    def test_public_ip_allowed(self):
        for u in ("http://8.8.8.8/", "https://1.1.1.1/dns-query", "https://[2606:4700:4700::1111]/"):
            self.assertIsNone(pipeline.public_url_error(u), u)

    def test_redirect_to_internal_rejected(self):
        h = pipeline._PublicOnlyRedirect()
        with self.assertRaises(Exception):
            h.redirect_request(urllib.request.Request("https://8.8.8.8/"), None, 302, "Found", {},
                               "http://127.0.0.1:8000/api/download/cookies.txt")

    def test_download_asset_internal_returns_none(self):
        self.assertIsNone(pipeline._download_asset("http://127.0.0.1:9/x.jpg", pipeline.DATA / "f02_probe"))


class TestVideoUrlValidation(unittest.TestCase):
    """AUDIT-F03: validasi link memeriksa host URL, bukan substring."""

    def test_spoofed_urls_rejected(self):
        for u in ("http://127.0.0.1:9/?youtube.com", "http://169.254.169.254/latest#tiktok.com",
                  "file:///C:/Windows/win.ini?youtube.com", "https://youtube.com@127.0.0.1/watch?v=jNQXAC9IVRw",
                  "https://youtube.com.evil.example/watch?v=jNQXAC9IVRw", "https://notyoutube.com/watch?v=x",
                  "javascript:alert(1)//youtube.com", "ftp://youtube.com/x",
                  "https://evil.example/instagram.com/reel/abc", "https://tiktok.com.evil.example/video/1"):
            url, err = main.valid_video_url(u)
            self.assertIsNone(url, u)
            self.assertTrue(err, u)

    def test_real_links_accepted(self):
        cases = {
            "https://www.youtube.com/watch?v=jNQXAC9IVRw": "youtube",
            "https://youtu.be/jNQXAC9IVRw": "youtube",
            "youtube.com/shorts/jNQXAC9IVRw": "youtube",
            "https://m.youtube.com/watch?v=jNQXAC9IVRw": "youtube",
            "https://music.youtube.com/watch?v=jNQXAC9IVRw": "youtube",
            "  https://YouTube.com/watch?v=jNQXAC9IVRw  ": "youtube",
            "https://www.tiktok.com/@user/video/7300000000000000000": "tiktok",
            "https://vm.tiktok.com/ZMabc123/": "tiktok",
            "https://www.instagram.com/reel/Cabc123/": "instagram",
            "https://instagr.am/p/Cabc123/": "instagram",
        }
        for u, plat in cases.items():
            url, err = main.valid_video_url(u)
            self.assertIsNone(err, u)
            self.assertEqual(pipeline.detect_platform(u), plat, u)
        self.assertEqual(pipeline._video_id("https://youtu.be/jNQXAC9IVRw"), "jNQXAC9IVRw")
        self.assertEqual(pipeline._video_id("https://www.tiktok.com/@u/video/123"), "tt_123")


if __name__ == "__main__":
    unittest.main()
