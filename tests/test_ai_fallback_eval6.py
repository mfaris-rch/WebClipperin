"""EVAL-10 #6: saat Gemini gagal (mis. HTTP 503) dan analisis turun ke LITE, hal itu harus terlihat.

- Error sementara (429/5xx/timeout/koneksi) dicoba ulang 1x dengan jeda sebelum fallback.
- Error permanen (401/403/404/400) tidak dicoba ulang.
- Hasil job & GET /api/projects/{pid} membawa ai_note + mode yang benar-benar dipakai (bukan dari Pengaturan).
- UI menampilkan ai_note (lewat esc()).
Semua kegagalan Gemini disimulasikan; tidak ada request jaringan sungguhan.
"""
import io
import json
import os
import re
import shutil
import sys
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import ai, config, main  # noqa: E402

APP_JS = Path(__file__).resolve().parent.parent / "static" / "app.js"


class _Resp:
    def __init__(self, payload):
        self.raw = json.dumps(payload).encode("utf-8")

    def read(self):
        return self.raw

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _gemini_ok(n=6):
    clips = [{"index": i, "score": 90 - i, "category": "Educational", "reason": f"Alasan uji {i}."} for i in range(n)]
    return _Resp({"candidates": [{"content": {"parts": [{"text": json.dumps({"clips": clips})}]}}]})


def _http_error(code, reason):
    return urllib.error.HTTPError("https://gemini.test", code, reason, {}, io.BytesIO(b"{}"))


class _GeminiEnv(unittest.TestCase):
    def setUp(self):
        self._env = {k: os.environ.get(k) for k in ("GEMINI_API_KEY", "AI_API_KEY")}
        os.environ["GEMINI_API_KEY"] = "kunci-uji-palsu"
        os.environ["AI_API_KEY"] = ""
        config._GEMINI_STATUS.update(ok=None, status="")
        self.sleep = patch.object(ai.time, "sleep").start()
        self.addCleanup(patch.stopall)

    def tearDown(self):
        for k, v in self._env.items():
            os.environ[k] = v if v is not None else ""


class TestGeminiRetry(_GeminiEnv):
    clips = [{"start": 0.0, "end": 30.0, "hook": "Tes", "text": "Teks uji"}]

    def test_transient_503_is_retried_once_then_succeeds(self):
        with patch.object(urllib.request, "urlopen",
                          side_effect=[_http_error(503, "Service Unavailable"), _gemini_ok(1)]) as op:
            res = ai.rerank_clips(self.clips)
        self.assertIsNotNone(res)
        self.assertEqual(op.call_count, 2)
        self.sleep.assert_called_once_with(ai.GEMINI_RETRY_DELAY)
        self.assertEqual(config.get_gemini_status()[0], True)

    def test_503_twice_falls_back_with_status(self):
        with patch.object(urllib.request, "urlopen", side_effect=_http_error(503, "Service Unavailable")) as op:
            self.assertIsNone(ai.rerank_clips(self.clips))
        self.assertEqual(op.call_count, 2)
        self.assertEqual(config.get_gemini_status(), (False, "HTTP 503: Service Unavailable"))

    def test_timeout_and_connection_errors_are_retried(self):
        for err in (TimeoutError("lambat"), urllib.error.URLError("dns")):
            with patch.object(urllib.request, "urlopen", side_effect=[err, _gemini_ok(1)]) as op:
                self.assertIsNotNone(ai.rerank_clips(self.clips))
            self.assertEqual(op.call_count, 2, err)

    def test_permanent_errors_are_not_retried(self):
        for code in (400, 401, 403, 404):
            with patch.object(urllib.request, "urlopen", side_effect=_http_error(code, "x")) as op:
                self.assertIsNone(ai.rerank_clips(self.clips))
            self.assertEqual(op.call_count, 1, code)
        self.sleep.assert_not_called()


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg tidak ada di PATH")
class TestFallbackIsVisible(_GeminiEnv):
    @classmethod
    def setUpClass(cls):
        cls._mode = config.get_settings()["ai_mode"]
        config.save_settings({"ai_mode": "full"})

    @classmethod
    def tearDownClass(cls):
        config.save_settings({"ai_mode": cls._mode})

    def _demo(self, urlopen_effect):
        with patch.object(urllib.request, "urlopen", side_effect=urlopen_effect):
            jid = main.new_job("demo")
            main.do_analyze_demo(jid)
        job = main.jobs[jid]
        self.assertEqual(job["status"], "done", job.get("error"))
        return job["result"], main.api_project(job["result"]["project_id"])

    def test_gemini_503_twice_gives_visible_lite_note(self):
        res, proj = self._demo(_http_error(503, "Service Unavailable"))
        self.assertEqual(res["ai_mode"], "lite")
        for where in (res, proj):
            self.assertEqual(where["ai_mode"], "lite")
            self.assertIn("HTTP 503", where["ai_note"])
            self.assertIn("LITE", where["ai_note"])
        self.assertNotIn("kunci-uji-palsu", json.dumps(proj))

    def test_gemini_ok_after_retry_has_no_note(self):
        res, proj = self._demo([_http_error(503, "Service Unavailable"), _gemini_ok()])
        self.assertEqual(res["ai_mode"], "full")
        self.assertEqual(res["ai_note"], "")
        self.assertEqual(proj["ai_mode"], "full")
        self.assertEqual(proj["ai_provider"], "gemini")
        self.assertEqual(proj["ai_note"], "")

    def test_project_mode_reflects_how_clips_were_scored_not_settings(self):
        res, _ = self._demo(_http_error(503, "Service Unavailable"))
        # Pengaturan tetap "full" + key ada, tetapi project ini dinilai LITE -> label harus lite
        self.assertEqual(config.get_settings()["ai_mode"], "full")
        self.assertEqual(main.api_project(res["project_id"])["ai_mode"], "lite")


class TestUiShowsNote(unittest.TestCase):
    def test_open_project_renders_escaped_ai_note(self):
        src = APP_JS.read_text(encoding="utf-8")
        body = src[src.index("async function openProject("):]
        body = body[:body.index("initPreviewAndTrimmer(")]
        self.assertRegex(body, r"esc\(data\.ai_note\)")
        self.assertIsNone(re.search(r"\+\s*data\.ai_note\s*\+", body), "ai_note wajib lewat esc()")


if __name__ == "__main__":
    unittest.main()
