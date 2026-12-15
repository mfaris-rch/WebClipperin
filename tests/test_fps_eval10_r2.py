"""EVAL-10 R2: frame pacing hasil render.

Jalur NLE dulu memaksa 30 fps: sumber 25 fps dapat 1 frame ganda tiap 5 frame (gerak patah-patah).
Sekarang semua render klip memakai CFR = fps sumber, tidak pernah dinaikkan, maksimal 60.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import pipeline  # noqa: E402


class TestPickOutputFps(unittest.TestCase):
    def test_standard_rates_are_kept(self):
        for src, want in ((25.0, "25"), (30000 / 1001, "30000/1001"), (24000 / 1001, "24000/1001"),
                          (30.0, "30"), (50.0, "50"), (60000 / 1001, "60000/1001"), (60.0, "60")):
            self.assertEqual(pipeline.pick_output_fps(src), want, src)

    def test_never_above_source_and_capped_at_60(self):
        self.assertEqual(pipeline.pick_output_fps(120.0), "60")
        self.assertEqual(pipeline.pick_output_fps(27.0), "25")      # bukan 30: tidak boleh dinaikkan
        self.assertEqual(pipeline.pick_output_fps(15.0), "15")      # rekaman layar 15 fps tetap 15
        self.assertEqual(pipeline.pick_output_fps(29.6), "30000/1001")  # VFR ponsel ~29,6 -> 29,97

    def test_unreadable_rate_means_old_behaviour(self):
        for bad in (None, "", "abc", 0, float("nan")):
            self.assertIsNone(pipeline.pick_output_fps(bad))

    def test_nominal_fps_from_ffprobe_fields(self):
        self.assertEqual(pipeline._nominal_fps({"r_frame_rate": "25/1", "avg_frame_rate": "25/1"}), 25.0)
        # VFR dengan frame hilang: rate dasar 25, bukan rata-rata 21,4
        self.assertEqual(pipeline._nominal_fps({"r_frame_rate": "25/1", "avg_frame_rate": "150/7"}), 25.0)
        # r_frame_rate tak wajar -> rata-rata
        self.assertAlmostEqual(pipeline._nominal_fps({"r_frame_rate": "90000/1", "avg_frame_rate": "30/1"}), 30.0)
        self.assertIsNone(pipeline._nominal_fps({"r_frame_rate": "0/0", "avg_frame_rate": "0/0"}))


def _probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=r_frame_rate,avg_frame_rate:packet=pts_time", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    pts = sorted(float(p["pts_time"]) for p in d.get("packets", []) if p.get("pts_time") not in (None, "N/A"))
    deltas = {round(b - a, 4) for a, b in zip(pts, pts[1:])}
    st = d["streams"][0]
    return st["r_frame_rate"], st["avg_frame_rate"], len(pts), deltas


def _dup_frames(path):
    """Jumlah frame berturut-turut yang identik bit-per-bit (frame ganda hasil menaikkan fps)."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-f", "framemd5", "-"],
                         capture_output=True, text=True, check=True).stdout
    md5 = [ln.rsplit(",", 1)[-1].strip() for ln in out.splitlines() if ln and not ln.startswith("#")]
    return sum(1 for a, b in zip(md5, md5[1:]) if a == b)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg/ffprobe tidak ada di PATH")
class TestRenderKeepsSourceFps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="clipku_fps_"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _src(self, rate, name, extra_vf=None, vfr=False):
        p = self.tmp / name
        vf = ["-vf", extra_vf] if extra_vf else []
        mode = ["-fps_mode", "vfr"] if vfr else []
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=640x360:r={rate}:d=4",
                        "-f", "lavfi", "-i", "sine=f=440:d=4", *vf, *mode, "-c:v", "libx264", "-preset", "ultrafast",
                        "-c:a", "aac", "-shortest", str(p)], check=True)
        return p

    def _render(self, src, name):
        out = self.tmp / name
        pipeline.render_clip(src, 0.0, 4.0, out, format="9:16")
        return out

    def test_25fps_source_stays_25_cfr(self):
        out = self._render(self._src(25, "s25.mp4"), "o25.mp4")
        r, avg, n, deltas = _probe(out)
        self.assertEqual((r, avg), ("25/1", "25/1"))
        self.assertEqual(n, 100)
        self.assertEqual(deltas, {0.04})
        self.assertEqual(_dup_frames(out), 0)

    def test_50fps_source_stays_50(self):
        r, avg, n, deltas = _probe(self._render(self._src(50, "s50.mp4"), "o50.mp4"))
        self.assertEqual((r, avg), ("50/1", "50/1"))
        self.assertEqual(n, 200)
        self.assertEqual(deltas, {0.02})

    def test_vfr_source_becomes_cfr_at_nominal_rate(self):
        # buang 1 dari tiap 7 frame dengan timestamp asli -> VFR (rata-rata ~21,4 fps, rate dasar 25)
        src = self._src(25, "svfr.mp4", extra_vf="select='mod(n\\,7)'", vfr=True)
        self.assertGreater(len(_probe(src)[3]), 1, "sumber uji seharusnya VFR")
        r, avg, n, deltas = _probe(self._render(src, "ovfr.mp4"))
        self.assertEqual(r, "25/1")
        self.assertEqual(deltas, {0.04})

    def test_nle_no_longer_forces_30fps(self):
        src = self._src(25, "nle25.mp4")
        out = self.tmp / "nle_out.mp4"
        pipeline.render_nle_timeline(src, out, [{"start": 0.0, "end": 2.0}, {"start": 2.0, "end": 4.0}],
                                     format="9:16")
        r, avg, n, deltas = _probe(out)
        self.assertEqual(r, "25/1")
        self.assertEqual(deltas, {0.04})
        self.assertEqual(_dup_frames(out), 0, "masih ada frame ganda (fps dinaikkan)")


if __name__ == "__main__":
    unittest.main()
