"""AUDIT-F13: fallback diam-diam (AI -> Lite, API -> yt-dlp, pencarian) kini meninggalkan log WARNING."""
import shutil
import sys
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import ai, config, main, pipeline, trending  # noqa: E402


def _no_net(*a, **k):
    raise OSError("jaringan diblok di test")


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg tidak ada di PATH")
class TestAiFallbackLogged(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._mode = config.get_settings()["ai_mode"]
        config.save_settings({"ai_mode": "full"})

    @classmethod
    def tearDownClass(cls):
        config.save_settings({"ai_mode": cls._mode})

    def test_rerank_and_content_failures_are_logged(self):
        with patch.object(urllib.request, "urlopen", _no_net), \
                patch.object(config, "ai_configured", return_value=True), \
                patch.object(ai, "rerank_clips", side_effect=KeyError("score")), \
                patch.object(ai, "generate_content", side_effect=KeyError("title")):
            jid = main.new_job("demo")
            with self.assertLogs("clipku.main", "WARNING") as cm:
                main.do_analyze_demo(jid)
            res = main.jobs[jid]["result"]
            self.assertEqual(res["ai_mode"], "lite")
            self.assertIn("Rerank AI gagal", cm.output[0])
            self.assertIn("KeyError", cm.output[0])  # traceback ikut tercatat
            with self.assertLogs("clipku.main", "WARNING") as cm2:
                out = main.api_content(main.ContentReq(project_id=res["project_id"], clip_index=0))
            self.assertEqual(out["mode"], "lite")
            self.assertIn("Konten AI", cm2.output[0])


class TestTrendingAndSearchFallbackLogged(unittest.TestCase):
    def test_youtube_api_failure_logged_without_api_key(self):
        def bad(url, **k):
            raise ValueError(f"JSON rusak dari {url}")
        with patch.object(config, "youtube_api_key", return_value="KUNCI-RAHASIA-UJI"), \
                patch.object(trending, "_http_get_text", side_effect=bad), \
                patch.object(pipeline, "_extract_search_target", return_value={"entries": []}):
            with self.assertLogs("clipku.trending", "WARNING") as cm:
                trending._fetch_youtube_viral_videos("ID", "all")
        self.assertIn("YouTube Data API gagal", cm.output[0])
        self.assertNotIn("KUNCI-RAHASIA-UJI", "\n".join(cm.output))

    def test_article_facts_failure_logged(self):
        with patch.object(trending, "_http_get_text", side_effect=ValueError("parser rusak")):
            with self.assertLogs("clipku.trending", "WARNING") as cm:
                r = trending.extract_article_facts("https://example.org/berita")
        self.assertFalse(r["verified"])
        self.assertIn("Ekstrak fakta artikel gagal", cm.output[0])

    def test_search_shorts_failure_logged(self):
        with patch.object(pipeline, "_extract_search_target", side_effect=RuntimeError("format berubah")):
            with self.assertLogs("clipku.pipeline", "WARNING") as cm:
                self.assertEqual(pipeline.search_shorts("uji f13 unik"), [])
        self.assertIn("Pencarian Shorts", cm.output[0])


if __name__ == "__main__":
    unittest.main()
