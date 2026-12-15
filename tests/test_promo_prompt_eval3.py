"""EVAL-10 #3: promo aplikasi kanal TV sempat jadi klip teratas karena Gemini menilainya "tutorial" (LLM 78-82).

Perbaikan hanya di prompt rerank (formula skor 0.40/0.25/0.20/0.15 dan mode LITE tidak berubah):
kandidat iklan/sponsor/promosi yang bukan isi utama video diberi skor LLM maks 20.
"""
import json
import os
import sys
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import ai  # noqa: E402


class _Resp:
    def __init__(self, payload):
        self.raw = json.dumps(payload).encode("utf-8")

    def read(self):
        return self.raw

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TestPromoRule(unittest.TestCase):
    def test_rerank_prompt_sent_to_gemini_contains_promo_rule(self):
        old = os.environ.get("GEMINI_API_KEY")
        os.environ["GEMINI_API_KEY"] = "kunci-uji-palsu"
        self.addCleanup(lambda: os.environ.__setitem__("GEMINI_API_KEY", old or ""))
        clips = [{"start": 253.9, "end": 274.0, "hook": "Cara instalnya, buka Google Play Store.",
                  "text": "Cara instalnya, buka Google Play Store di Smart TV kamu. Download Kompas TV."}]
        reply = {"candidates": [{"content": {"parts": [{"text": json.dumps(
            {"clips": [{"index": 0, "score": 12, "category": "Advice", "reason": "Promo aplikasi kanal."}]})}]}}]}
        with patch.object(urllib.request, "urlopen", return_value=_Resp(reply)) as op:
            res = ai.rerank_clips(clips)
        self.assertEqual(res[0]["score"], 12)
        sent = json.loads(op.call_args[0][0].data.decode("utf-8"))
        prompt = sent["contents"][0]["parts"][0]["text"]
        self.assertIn("iklan, sponsor, atau promosi", prompt)
        self.assertIn("skor maks 20", prompt)
        self.assertIn("[0] 254-274s", prompt)  # kandidat tetap tersisip (format {candidates} utuh)


if __name__ == "__main__":
    unittest.main()
