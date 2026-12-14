"""AUDIT-F08: proses ffmpeg yang macet dihentikan dengan error jelas; render melaporkan progress."""
import shutil
import socket
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import pipeline  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg"))


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg tidak ada di PATH")
class TestFfmpegWatchdog(unittest.TestCase):
    def test_stalled_ffmpeg_is_killed_with_clear_error(self):
        s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
        out = pipeline.DATA / "f08_stall.mp4"
        t0 = time.monotonic()
        with patch.object(pipeline, "FFMPEG_STALL_SEC", 3):
            with self.assertRaises(RuntimeError) as cm:
                # input jaringan yang tidak pernah mengirim data -> ffmpeg diam menunggu
                pipeline.sh(["ffmpeg", "-y", "-i", f"tcp://127.0.0.1:{port}?listen=1", "-t", "1", str(out)])
        self.assertLess(time.monotonic() - t0, 30)
        self.assertIn("macet", str(cm.exception))
        self.assertNotIn("timeout", str(cm.exception).lower())  # jangan tertukar pesan "Koneksi YouTube timeout"
        with self.assertRaises(OSError):  # proses benar-benar dihentikan: port tidak lagi menunggu
            socket.create_connection(("127.0.0.1", port), timeout=2).close()

    def test_sh_keeps_stdout_stderr_and_error_contract(self):
        r = pipeline.sh(["ffmpeg", "-hide_banner", "-f", "lavfi", "-i", "anullsrc=d=0.5",
                         "-af", "silencedetect=d=0.2", "-f", "null", "-"])
        self.assertEqual(r.returncode, 0)
        self.assertIn("silence_start", r.stderr)
        with self.assertRaises(RuntimeError) as cm:
            pipeline.sh(["ffmpeg", "-hide_banner", "-i", str(pipeline.DATA / "tidak_ada.mp4")])
        self.assertIn("tidak_ada.mp4", str(cm.exception))

    def test_render_clip_reports_increasing_progress(self):
        src = pipeline.DATA / "f08_src.mp4"
        out = pipeline.DATA / "f08_out.mp4"
        try:
            pipeline.sh(["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25:duration=4",
                         "-f", "lavfi", "-i", "sine=duration=4", "-shortest",
                         "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(src)])
            seen = []
            pipeline.render_clip(src, 0.0, 4.0, out, format="9:16", progress_cb=seen.append)
            self.assertTrue(out.exists())
            self.assertTrue(seen, "render_clip tidak melaporkan progress sama sekali")
            self.assertEqual(seen, sorted(seen))
            self.assertTrue(all(0 < p <= 99 for p in seen), seen)
        finally:
            src.unlink(missing_ok=True)
            out.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
