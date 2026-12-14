"""AUDIT-F06: file perantara {vid}.audio.* selalu dibersihkan setelah/ketika gagal konversi WAV."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import pipeline  # noqa: E402


def _fake_download(kind):
    """Pengganti _with_cookie_fallback: menulis file ke outtmpl seperti yt-dlp, tanpa jaringan."""
    def _fake(make_opts, run):
        tmpl = make_opts(None)["outtmpl"]
        if kind == "ok":
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
                            "-c:a", "aac", tmpl.replace("%(ext)s", "m4a")], check=True)
        elif kind == "partial":
            Path(tmpl.replace("%(ext)s", "webm.part")).write_bytes(b"\0" * 4000)
            raise RuntimeError("unduhan putus")
        elif kind == "corrupt":
            Path(tmpl.replace("%(ext)s", "webm")).write_bytes(b"bukan-audio" * 500)
    return _fake


class TestDownloadAudioCleanup(unittest.TestCase):
    def _files(self, vid):
        return sorted(p.name for p in pipeline.DATA.glob(f"{vid}*"))

    def tearDown(self):
        for p in pipeline.DATA.glob("f06test_*"):
            p.unlink(missing_ok=True)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg tidak ada di PATH")
    def test_success_keeps_only_wav(self):
        vid = "f06test_ok"
        with patch.object(pipeline, "_with_cookie_fallback", _fake_download("ok")):
            wav = pipeline.download_audio(vid, "https://www.youtube.com/watch?v=x")
        self.assertEqual(self._files(vid), [f"{vid}.wav"])
        self.assertGreater(Path(wav).stat().st_size, 1000)

    def test_interrupted_download_leaves_nothing(self):
        vid = "f06test_part"
        with patch.object(pipeline, "_with_cookie_fallback", _fake_download("partial")):
            with self.assertRaises(RuntimeError):
                pipeline.download_audio(vid, "https://www.youtube.com/watch?v=x")
        self.assertEqual(self._files(vid), [])

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg tidak ada di PATH")
    def test_failed_conversion_leaves_nothing(self):
        vid = "f06test_bad"
        with patch.object(pipeline, "_with_cookie_fallback", _fake_download("corrupt")):
            with self.assertRaises(Exception):
                pipeline.download_audio(vid, "https://www.youtube.com/watch?v=x")
        self.assertEqual(self._files(vid), [])


if __name__ == "__main__":
    unittest.main()
