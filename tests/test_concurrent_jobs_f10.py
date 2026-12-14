"""AUDIT-F10: dua job bersamaan pada video yang sama tidak berbagi nama file sementara."""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import main, pipeline  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg"))


def _fake_download(sample, ext, delays):
    """Seperti yt-dlp: tulis <nama>.part selama mengunduh, rename ke nama final di akhir (tanpa jaringan)."""
    def _fake(make_opts, run):
        final = make_opts(None)["outtmpl"].replace("%(ext)s", ext)
        shutil.copyfile(sample, final + ".part")
        time.sleep(delays[threading.current_thread().name])
        os.replace(final + ".part", final)
    return _fake


def _race(fn, delays):
    res = {}

    def worker(name):
        try:
            res[name] = fn()
        except Exception as e:  # pragma: no cover - dicatat untuk pesan assert
            res[name] = e
    ths = [threading.Thread(target=worker, args=(n,), name=n) for n in delays]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    return res


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg tidak ada di PATH")
class TestConcurrentDownloads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = Path(tempfile.mkdtemp(prefix="f10_samples_"))
        cls.mp4, cls.m4a = cls.samples / "s.mp4", cls.samples / "s.m4a"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10:duration=2",
                        "-c:v", "libx264", "-preset", "ultrafast", str(cls.mp4)], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=duration=2",
                        "-c:a", "aac", str(cls.m4a)], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.samples, ignore_errors=True)
        for p in pipeline.DATA.glob("f10race*"):
            p.unlink(missing_ok=True)

    def _files(self, vid):
        return sorted(p.name for p in pipeline.DATA.glob(f"{vid}*"))

    def test_download_video_same_vid_concurrently(self):
        delays = {"j1": 0.3, "j2": 1.0}
        with patch.object(pipeline, "_with_cookie_fallback", _fake_download(self.mp4, "mp4", delays)):
            res = _race(lambda: pipeline.download_video("f10race_v", "https://youtu.be/x", 720), delays)
        for r in res.values():
            self.assertEqual(Path(r).name, "f10race_v_720p.mp4", res)
        self.assertEqual(self._files("f10race_v"), ["f10race_v_720p.mp4"])

    def test_download_video_range_same_range_concurrently(self):
        delays = {"j1": 0.3, "j2": 1.0}
        with patch.object(pipeline, "_with_cookie_fallback", _fake_download(self.mp4, "mp4", delays)):
            res = _race(lambda: pipeline.download_video_range("f10race_r", "https://youtu.be/x", 30, 60, 720),
                        delays)
        for r in res.values():
            # tidak boleh jatuh ke unduhan video penuh karena tabrakan nama
            self.assertEqual(Path(r[0]).name, "f10race_r_720p_fa_25_65.mp4", res)
        self.assertEqual(self._files("f10race_r"), ["f10race_r_720p_fa_25_65.mp4"])

    def test_download_audio_same_vid_concurrently(self):
        delays = {"j1": 0.3, "j2": 1.0}
        with patch.object(pipeline, "_with_cookie_fallback", _fake_download(self.m4a, "m4a", delays)):
            res = _race(lambda: pipeline.download_audio("f10race_a", "https://youtu.be/x"), delays)
        for r in res.values():
            self.assertEqual(Path(r).name, "f10race_a.wav", res)
        self.assertEqual(self._files("f10race_a"), ["f10race_a.wav"])

    def test_failed_job_does_not_delete_wav_of_other_job(self):
        wav = pipeline.DATA / "f10race_keep.wav"

        def other_job_finishes_then_ours_breaks(make_opts, run):
            wav.write_bytes(b"\0" * 5000)  # job lain selesai lebih dulu selagi job ini mengunduh
            raise RuntimeError("unduhan putus")
        with patch.object(pipeline, "_with_cookie_fallback", other_job_finishes_then_ours_breaks):
            with self.assertRaises(RuntimeError):
                pipeline.download_audio("f10race_keep", "https://youtu.be/x")
        self.assertTrue(wav.exists(), "WAV milik job lain ikut terhapus")


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg tidak ada di PATH")
class TestRenderCutNameUnique(unittest.TestCase):
    def test_silence_cut_temp_name_unique_per_render(self):
        jid = main.new_job("demo")
        main.do_analyze_demo(jid)
        pid = main.jobs[jid]["result"]["project_id"]
        seen = []
        # catat nama file _cut lalu kembalikan None (render lanjut lewat jalur trim biasa)
        with patch.object(pipeline, "detect_silences", return_value=[(2.0, 3.5)]), \
                patch.object(pipeline, "cut_silences", lambda src, s, e, sil, dst: seen.append(dst.name)):
            for _ in range(2):
                rj = main.new_job("render")
                main.do_render(rj, main.RenderReq(project_id=pid, clip_index=0, format="9:16",
                                                  video_quality="720p", smart_crop=False,
                                                  subtitle_enabled=False, silence_cut=True))
                self.assertEqual(main.jobs[rj]["status"], "done", main.jobs[rj].get("error"))
        self.assertEqual(len(seen), 2)
        self.assertNotEqual(seen[0], seen[1])


if __name__ == "__main__":
    unittest.main()
