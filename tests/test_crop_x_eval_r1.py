"""EVAL-10 R1: parameter API crop_x (0.0-1.0) supaya UI bisa menggeser jendela crop dan backend menghormatinya.

Kontrak (lihat CLAUDE.md): crop_x = titik tengah jendela crop dari kiri (0.0) ke kanan (1.0) lebar video sumber;
diisi -> Smart Crop dilewati; kosong (None) -> otomatis seperti sebelumnya. Nilai di luar 0..1 / NaN -> HTTP 400.
"""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from fastapi import HTTPException  # noqa: E402

from app import config, db, main, pipeline  # noqa: E402


class TestCropXValidation(unittest.TestCase):
    def test_out_of_range_and_nan_are_rejected_with_clear_message(self):
        for bad in (-0.01, 1.01, 5.0, float("nan"), float("inf")):
            for endpoint in (main.api_render, main.api_render_nle):
                with self.assertRaises(HTTPException) as cm:
                    endpoint(main.RenderReq(project_id="x", clip_index=0, crop_x=bad))
                self.assertEqual(cm.exception.status_code, 400)
                self.assertIn("crop_x", cm.exception.detail)

    def test_valid_values_and_none_are_accepted(self):
        with patch.object(main.executor, "submit") as sub:
            for ok in (None, 0.0, 0.37, 1.0):
                self.assertIn("job_id", main.api_render(main.RenderReq(project_id="x", clip_index=0, crop_x=ok)))
        self.assertEqual(sub.call_count, 4)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg tidak ada di PATH")
class TestCropXRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        jid = main.new_job("demo")
        main.do_analyze_demo(jid)
        assert main.jobs[jid]["status"] == "done", main.jobs[jid].get("error")
        cls.pid = main.jobs[jid]["result"]["project_id"]

    @classmethod
    def tearDownClass(cls):
        info = db.delete_project(cls.pid) or {}
        for rf in info.get("render_files") or []:
            stem = Path(rf).stem
            for n in (rf, f"{stem}.srt", f"{stem}.ass"):
                (config.DATA / Path(n).name).unlink(missing_ok=True)

    def _render(self, **kw):
        jid = main.new_job("render")
        main.do_render(jid, main.RenderReq(project_id=self.pid, clip_index=0, format="9:16", video_quality="720p",
                                           subtitle_enabled=False, **kw))
        self.assertEqual(main.jobs[jid]["status"], "done", main.jobs[jid].get("error"))
        return main.jobs[jid]["result"]

    def _frame(self, res, t=2.0):
        f = config.DATA / res["filename"]
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(f), "-frames:v", "1",
                              "-vf", "scale=54:96", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
                             capture_output=True, check=True).stdout
        return np.frombuffer(raw, dtype=np.uint8).reshape(96, 54, 3).astype(np.float32)

    def test_manual_crop_skips_smart_crop_and_moves_the_window(self):
        with patch.object(pipeline, "face_track_timeline", side_effect=AssertionError("Smart Crop tidak boleh jalan")):
            left = self._render(crop_x=0.0, smart_crop=True)
            right = self._render(crop_x=1.0, smart_crop=True)
        for res, x in ((left, 0.0), (right, 1.0)):
            self.assertEqual(res["crop_mode"], "manual")
            self.assertEqual(res["crop_x"], x)
            self.assertFalse(res["smart_crop_applied"])
        # sumber = color bars: jendela paling kiri vs paling kanan harus berisi gambar yang berbeda
        diff = float(np.abs(self._frame(left) - self._frame(right)).mean())
        self.assertGreater(diff, 20.0, f"crop kiri & kanan nyaris sama (beda rata-rata {diff:.1f})")

    def test_without_crop_x_behaviour_is_automatic(self):
        res = self._render(smart_crop=False)
        self.assertEqual(res["crop_mode"], "auto")
        self.assertIsNone(res["crop_x"])


if __name__ == "__main__":
    unittest.main()
