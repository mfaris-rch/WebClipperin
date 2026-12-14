"""AUDIT-F04: tiap render punya file sendiri; hapus satu entri tidak menyentuh entri lain."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import db, main, pipeline  # noqa: E402


def _touch(name, data=b"\0" * 2048):
    p = pipeline.DATA / name
    p.write_bytes(data)
    return p


class TestRenderHistoryF04(unittest.TestCase):
    def setUp(self):
        self.vid = "up_f04test"
        self.pid = db.save_project(self.vid, f"upload://{self.vid}.mp4", {"title": "F04", "duration": 60},
                                   [], [], "subtitle")

    def tearDown(self):
        db.delete_project(self.pid)

    def test_delete_one_render_keeps_other_and_removes_own_sidecars(self):
        a, b = f"{self.vid}_clip0_5s_9x16_aaaaaa", f"{self.vid}_clip0_5s_9x16_bbbbbb"
        files = {n: _touch(n) for s in (a, b) for n in (f"{s}.mp4", f"{s}.srt", f"{s}.ass")}
        ra = db.save_render(self.pid, 0, 5, 20, "9:16", "A", f"{a}.mp4")
        db.save_render(self.pid, 0, 5, 20, "9:16", "B", f"{b}.mp4")
        self.assertTrue(main._is_render_output(f"{b}.srt"))
        self.assertTrue(main._is_render_output(f"{b}.ass"))
        self.assertFalse(main._is_render_output(f"{self.vid}_clip0_5s_9x16_cccccc.srt"))

        main.api_delete_render(ra)
        for ext in (".mp4", ".srt", ".ass"):
            self.assertFalse(files[f"{a}{ext}"].exists(), f"{a}{ext} harus ikut terhapus")
            self.assertTrue(files[f"{b}{ext}"].exists(), f"{b}{ext} milik render lain harus tetap ada")

    def test_legacy_shared_file_kept_until_last_entry_deleted(self):
        legacy = _touch(f"{self.vid}_clip1_46s_9x16.mp4")
        r1 = db.save_render(self.pid, 1, 46, 70, "9:16", "lama-1", legacy.name)
        r2 = db.save_render(self.pid, 1, 46, 70, "9:16", "lama-2", legacy.name)
        main.api_delete_render(r2)
        self.assertTrue(legacy.exists(), "file lama masih dipakai entri lama-1")
        self.assertTrue(main._is_render_output(legacy.name))
        main.api_delete_render(r1)
        self.assertFalse(legacy.exists())

    def test_delete_project_keeps_file_still_used_by_other_project(self):
        shared = _touch(f"{self.vid}_clip2_10s_9x16.mp4")
        other = db.save_project(self.vid, f"upload://{self.vid}.mp4", {"title": "F04-B", "duration": 60},
                                [], [], "subtitle")
        try:
            db.save_render(other, 2, 10, 30, "9:16", "B", shared.name)
            gone = db.save_project("up_f04gone", "upload://x.mp4", {"title": "C", "duration": 60}, [], [], "subtitle")
            db.save_render(gone, 2, 10, 30, "9:16", "C", shared.name)
            main.api_delete_project(gone)
            self.assertTrue(shared.exists(), "file masih dipakai render project lain")
        finally:
            db.delete_project(other)
            shared.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
