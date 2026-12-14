"""Unit tests for Milestone 1: Gemini 4 Hydrogen scoring, 4-factor formula & Lite fallback."""
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import ai, analyzer, config  # noqa: E402


class _FakeResp:
    def __init__(self, payload: dict):
        self._buf = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._buf

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestMilestone1Scoring(unittest.TestCase):
    def setUp(self):
        self._orig_env = dict(os.environ)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._orig_env)

    def test_config_fallback_without_keys(self):
        os.environ.pop("GEMINI_API_KEY", None)
        os.environ.pop("AI_API_KEY", None)
        self.assertFalse(config.ai_configured())
        self.assertEqual(config.ai_provider(), "")
        status = config.service_status()
        self.assertEqual(status["ai_mode_effective"], "lite")

    def test_config_gemini_priority(self):
        os.environ.pop("GEMINI_MODEL", None)
        os.environ["GEMINI_API_KEY"] = "test-gemini-key"
        os.environ["AI_API_KEY"] = "test-openrouter-key"
        self.assertTrue(config.ai_configured())
        self.assertEqual(config.ai_provider(), "gemini")
        self.assertEqual(config.ai_model(), "gemini-4-hydrogen")
        with patch.object(config, "get_settings", return_value={**config.DEFAULT_SETTINGS, "ai_mode": "full"}):
            status = config.service_status()
            self.assertEqual(status["ai_mode_effective"], "full")
            self.assertEqual(status["ai_provider"], "gemini")

    def test_four_factor_formula_exact(self):
        clip = {
            "start": 10.0,
            "end": 45.0,
            "heat": 0.8,
            "score_breakdown": {
                "heatmap": 80.0,
                "audio_energy": 70.0,
                "hook_first_sentence": 60.0,
            },
        }
        analyzer.compute_viral_score(clip, llm_score=90, mode="gemini")
        # 0.40*90 + 0.25*80 + 0.20*70 + 0.15*60 = 36 + 20 + 14 + 9 = 79
        self.assertEqual(clip["score"], 79)
        self.assertEqual(clip["score_breakdown"]["mode"], "gemini")
        self.assertEqual(clip["score_breakdown"]["llm"], 90.0)

    def test_find_clips_lite_mode_structure(self):
        segments = [
            (0.0, 8.0, "Rahasia cara cepat bikin konten yang viral tanpa modal besar?"),
            (8.0, 18.0, "Ternyata banyak kreator pemula melakukan 3 kesalahan fatal ini setiap hari."),
            (18.0, 32.0, "Pertama jangan pernah abaikan kalimat pembuka di 3 detik awal video kamu!"),
            (32.0, 48.0, "Ini kisah nyata waktu pertama kali mencoba strategi ini di Purwokerto."),
            (48.0, 65.0, "Hasilnya luar biasa, retensi penonton naik drastis sampai 85 persen."),
        ]
        energy = [(t * 0.5, 500.0 + (t % 5) * 150.0) for t in range(130)]
        heatmap = [{"start_time": 0.0, "end_time": 35.0, "value": 0.75}]
        clips = analyzer.find_clips(segments, energy, 65.0, max_clips=4, heatmap=heatmap)
        self.assertGreaterEqual(len(clips), 1)
        c = clips[0]
        self.assertIn("score", c)
        self.assertIn("viral_reason", c)
        self.assertIn("first_sentence", c)
        self.assertIn("score_breakdown", c)
        self.assertTrue(c["hook"])
        self.assertTrue(c["viral_reason"].endswith("."))
        self.assertEqual(c["score_breakdown"]["mode"], "lite")

    def test_gemini_rerank_and_content_with_mock(self):
        os.environ.pop("GEMINI_MODEL", None)
        os.environ["GEMINI_API_KEY"] = "fake-key"
        clips = [
            {
                "start": 0.0,
                "end": 35.0,
                "hook": "Rahasia kenapa banyak video gagal?",
                "first_sentence": "Rahasia kenapa banyak video gagal?",
                "text": "Rahasia kenapa banyak video gagal adalah hook lemah.",
                "score_breakdown": {"heatmap": 80.0, "audio_energy": 60.0, "hook_first_sentence": 70.0},
            }
        ]
        fake_rerank = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": '```json\n{"clips":[{"index":0,"score":92,"category":"Educational","reason":"Hook pertanyaan di awal memicu rasa penasaran penonton."}]}\n```'
                    }]
                }
            }]
        }
        with patch("urllib.request.urlopen", return_value=_FakeResp(fake_rerank)) as mock_open:
            res = ai.rerank_clips(clips)
        self.assertIsNotNone(res)
        self.assertEqual(res[0]["score"], 92)
        self.assertEqual(res[0]["category"], "Educational")
        self.assertIn("Hook pertanyaan", res[0]["reason"])
        req = mock_open.call_args[0][0]
        self.assertIn("gemini-4-hydrogen:generateContent", req.full_url)
        self.assertEqual(req.get_header("X-goog-api-key"), "fake-key")

        # Verify generate_content also formats prompt cleanly without KeyError
        fake_content = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "titles": ["Rahasia Video Gagal", "Hook 3 Detik", "Tips Kreator"],
                            "recommended": 0,
                            "hook": "Jangan lewatkan rahasia ini!",
                            "caption": "Banyak kreator lupa 3 detik pertama.",
                            "hashtags": ["shorts", "edukasi"],
                        })
                    }]
                }
            }]
        }
        with patch("urllib.request.urlopen", return_value=_FakeResp(fake_content)):
            cnt = ai.generate_content(clips[0], "Video Contoh")
        self.assertIsNotNone(cnt)
        self.assertEqual(cnt["titles"][0], "Rahasia Video Gagal")

    def test_find_clips_audio_heatmap_fallback_without_transcript(self):
        energy = [(t * 0.5, 200.0 + (400.0 if 20 <= t <= 60 else 0.0)) for t in range(160)]
        heatmap = [{"start_time": 10.0, "end_time": 45.0, "value": 0.9}]
        clips = analyzer.find_clips([], energy, 80.0, max_clips=3, heatmap=heatmap)
        self.assertGreaterEqual(len(clips), 1)
        self.assertIn("score", clips[0])
        self.assertIn("Mode audio + heatmap", clips[0]["reasons"])
        cnt = analyzer.lite_content(clips[0], "Live Gaming 5 Jam")
        self.assertEqual(len(cnt["titles"]), 3)

    def test_gemini_failure_falls_back_gracefully(self):
        os.environ["GEMINI_API_KEY"] = "fake-key"
        os.environ.pop("AI_API_KEY", None)
        clips = [{"start": 0.0, "end": 30.0, "hook": "Tes", "text": "Tes fallback"}]
        with patch("urllib.request.urlopen", side_effect=OSError("network down")):
            self.assertIsNone(ai.rerank_clips(clips))
            self.assertIsNone(ai.generate_content(clips[0], "Video"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
