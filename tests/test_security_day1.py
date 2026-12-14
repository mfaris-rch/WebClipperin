"""Regression test keamanan Hari 1 (AUDIT-F01, F02, F03)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import db, main  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
