"""AUDIT-F20: input NLE dari klien (warna teks, file_path overlay) tidak bisa merusak/menyusup ke filtergraph ffmpeg."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import main, pipeline  # noqa: E402


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg tidak terpasang")
class TestNleInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = pipeline.DATA / "f20_src.mp4"
        pipeline.sh(["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=30:duration=2",
                     "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                     "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(cls.src)])
        cls.png = pipeline.DATA / "uploads" / "vis_f20test.png"
        cls.png.parent.mkdir(exist_ok=True)
        pipeline.sh(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=red:size=64x64", "-frames:v", "1", str(cls.png)])
        cls.outside_dir = Path(tempfile.mkdtemp(prefix="clipku_f20_"))
        cls.outside = cls.outside_dir / "secret.png"
        shutil.copy(cls.png, cls.outside)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.outside_dir, ignore_errors=True)

    def test_color_validation(self):
        c = pipeline._nle_color
        self.assertEqual(c("#ff00aa", "#FFFFFF"), "#ff00aa")      # <input type=color>
        self.assertEqual(c("0xFF00AA80", "#FFFFFF"), "0xFF00AA80")
        self.assertEqual(c("white", "#FFFFFF"), "white")
        self.assertEqual(c("transparent", ""), "transparent")
        for bad in ("white:x=0,foo", "#fff,drawbox", "red@0.5:fontfile=/etc/passwd", "'", "#12", None, ""):
            self.assertEqual(c(bad, "#FFFFFF"), "#FFFFFF", bad)

    def test_render_survives_malicious_colors(self):
        out = pipeline.DATA / "f20_out.mp4"
        pipeline.render_nle_timeline(
            video_path=self.src, out_path=out, video_segments=[{"start": 0.0, "end": 1.5}],
            text_layers=[{"text": "Halo", "color": "white:x=0,foo", "strokeColor": "#000,bad",
                          "bg": "red:boxborderw=999", "start": 0, "end": 1.5}],
            format="9:16")
        self.assertTrue(out.exists() and out.stat().st_size > 1000)

    def test_overlay_file_path_must_stay_inside_data(self):
        res = main._resolve_nle_overlays([
            {"id": "a", "file_path": str(self.outside)},                       # di luar data/ -> dibuang
            {"id": "b", "file_path": str(pipeline.DATA / "settings.json")},    # bukan media -> dibuang
            {"id": "c", "file_path": str(self.png)},                           # di data/uploads -> boleh
            {"id": "d", "file_id": "vis_f20test"},                             # jalur frontend
            {"id": "e", "file_path": str(self.png.parent / ".." / ".." / "x.png")},
        ])
        self.assertEqual([o["id"] for o in res], ["c", "d"])
        self.assertTrue(all(Path(o["file_path"]).resolve().is_relative_to(pipeline.DATA.resolve()) for o in res))


if __name__ == "__main__":
    unittest.main()
