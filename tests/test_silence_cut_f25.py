"""AUDIT-F25: potong jeda hening berhasil pada video yang benar-benar punya jeda (termasuk di Windows)."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import pipeline  # noqa: E402


def _duration(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg tidak ada di PATH")
class TestSilenceCut(unittest.TestCase):
    def setUp(self):
        self.src = pipeline.DATA / "f25_src.mp4"
        self.dst = pipeline.DATA / "f25_cut.mp4"
        # 12 dtk nada 440 Hz dengan jeda hening nyata di 4-6,5 dtk
        pipeline.sh(["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=12",
                     "-f", "lavfi", "-i", "sine=frequency=440:duration=12",
                     "-af", "volume='if(between(t,4,6.5),0,1)':eval=frame",
                     "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
                     "-shortest", str(self.src)])

    def tearDown(self):
        self.src.unlink(missing_ok=True)
        self.dst.unlink(missing_ok=True)

    def test_detected_silence_is_cut(self):
        silences = pipeline.detect_silences(self.src, 0.0, 12.0)
        self.assertEqual(len(silences), 1, silences)
        out = pipeline.cut_silences(self.src, 0.0, 12.0, silences, self.dst)
        self.assertEqual(out, self.dst)
        self.assertAlmostEqual(_duration(self.dst), 12.0 - 2.5, delta=0.6)
        leftovers = sorted(p.name for p in pipeline.DATA.glob("f25_cut_*"))
        self.assertEqual(leftovers, [], "potongan/daftar sementara harus dibersihkan")


if __name__ == "__main__":
    unittest.main()
