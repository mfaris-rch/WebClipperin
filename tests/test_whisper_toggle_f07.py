"""AUDIT-F07: render hanya memakai Whisper bila diaktifkan di Pengaturan, walau faster-whisper terpasang."""
import shutil
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import config, db, main, stt  # noqa: E402


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg tidak ada di PATH")
class TestWhisperToggleOnRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        jid = main.new_job("demo")
        main.do_analyze_demo(jid)
        assert main.jobs[jid]["status"] == "done", main.jobs[jid].get("error")
        cls.pid = main.jobs[jid]["result"]["project_id"]
        cls._orig = {k: config.get_settings()[k] for k in ("whisper_karaoke", "whisper_fallback")}

    @classmethod
    def tearDownClass(cls):
        config.save_settings(cls._orig)
        info = db.delete_project(cls.pid) or {}
        for rf in info.get("render_files") or []:
            stem = Path(rf).stem
            for n in (rf, f"{stem}.srt", f"{stem}.ass"):
                (config.DATA / Path(n).name).unlink(missing_ok=True)

    def _render(self, karaoke, fallback):
        config.save_settings({"whisper_karaoke": karaoke, "whisper_fallback": fallback})
        calls = []
        # faster-whisper disimulasikan terpasang; transkripsi diganti pencatat (tanpa unduh model)
        with patch.object(stt.WhisperProvider, "_backend", staticmethod(lambda: "faster_whisper")), \
                patch.object(stt.WhisperProvider, "transcribe_words_exact",
                             lambda self, wav: calls.append(wav) or [(0.0, 0.5, "halo")]):
            jid = main.new_job("render")
            main.do_render(jid, main.RenderReq(project_id=self.pid, clip_index=0, format="9:16",
                                               video_quality="720p", smart_crop=False))
        self.assertEqual(main.jobs[jid]["status"], "done", main.jobs[jid].get("error"))
        return len(calls)

    def test_toggles_off_never_use_whisper_even_if_installed(self):
        self.assertEqual(self._render(False, False), 0)

    def test_karaoke_toggle_on_uses_whisper(self):
        self.assertEqual(self._render(True, False), 1)


if __name__ == "__main__":
    unittest.main()
