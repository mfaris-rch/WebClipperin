"""AUDIT-F09: run.bat memasang OpenCV (Smart Crop aktif default) dan memperingatkan bila gagal / FFmpeg hilang."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import config  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


class TestRunBat(unittest.TestCase):
    def setUp(self):
        self.bat = (ROOT / "run.bat").read_text(encoding="utf-8")
        self.lines = [ln.strip() for ln in self.bat.splitlines()]

    def _block(self, start_pat, end_label):
        i = next(n for n, ln in enumerate(self.lines) if re.search(start_pat, ln))
        j = self.lines.index(end_label, i)
        return self.lines[i:j + 1]

    def test_smart_crop_default_on_needs_opencv(self):
        self.assertTrue(config.DEFAULT_SETTINGS["smart_crop"])

    def test_installs_opencv_when_missing(self):
        blk = self._block(r'import cv2', ":cv2ok")
        self.assertTrue(any("pip install" in ln and "opencv-python-headless" in ln for ln in blk))

    def test_opencv_failure_is_loud_but_not_fatal(self):
        blk = self._block(r'import cv2', ":cv2ok")
        self.assertTrue(any("[PERINGATAN]" in ln and "OpenCV" in ln for ln in blk))
        self.assertFalse(any(ln.lower().startswith("exit") for ln in blk), "gagal OpenCV tidak boleh menghentikan app")

    def test_warns_when_ffmpeg_missing(self):
        blk = self._block(r'^where ffmpeg', ":ffok")
        self.assertTrue(any("[PERINGATAN]" in ln and "FFmpeg" in ln for ln in blk))
        self.assertTrue(any("winget install" in ln for ln in blk))

    def test_checks_happen_before_server_starts(self):
        uv = next(n for n, ln in enumerate(self.lines) if "uvicorn" in ln)
        self.assertLess(self.lines.index(":cv2ok"), uv)
        self.assertLess(self.lines.index(":ffok"), uv)
        self.assertIn("--host 127.0.0.1", self.lines[uv])


if __name__ == "__main__":
    unittest.main()
