"""EVAL-10 #7: video berbahasa Inggris harus memakai caption bahasa Inggris, bukan terjemahan Indonesia.

Video TED di eval punya language='en' dan 48 subtitle manual (termasuk terjemahan 'id'); dulu 'id' selalu
didahulukan. Bahasa asli video kini didahulukan; video Indonesia tetap memilih caption Indonesia.
"""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import pipeline  # noqa: E402

VTT = {
    "id": "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\nSuara terkuat di dunia\n\n"
          "00:00:04.000 --> 00:00:07.000\nbahkan mungkin satu-satunya\n",
    "en": "WEBVTT\n\n00:00:01.000 --> 00:00:04.000\nThe human voice is the instrument\n\n"
          "00:00:04.000 --> 00:00:07.000\nwe all play\n",
}


def _track(lang, translated=False):
    url = f"https://captions.test/{lang}.vtt" + ("&tlang=" + lang if translated else "")
    return [{"ext": "vtt", "url": url}]


class _FakeYDL:
    info = {}

    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download=False):
        return self.info


class _Resp:
    def __init__(self, body):
        self.body = body.encode("utf-8")

    def read(self):
        return self.body


def _fake_urlopen(req, timeout=None):
    lang = req.full_url.rsplit("/", 1)[1].split(".", 1)[0]
    return _Resp(VTT["en" if lang.startswith("en") else "id"])


class TestCaptionLanguage(unittest.TestCase):
    def _fetch(self, vid, info):
        _FakeYDL.info = info
        for p in pipeline.DATA.glob(f"{vid}.cap.*"):
            p.unlink()
        with patch.object(pipeline.yt_dlp, "YoutubeDL", _FakeYDL), \
                patch.object(pipeline.urllib.request, "urlopen", _fake_urlopen):
            segs = pipeline.fetch_captions(vid, f"https://www.youtube.com/watch?v={vid}")
        saved = sorted(p.name for p in pipeline.DATA.glob(f"{vid}.cap.*"))
        return " ".join(t for _, _, t in segs), saved

    def test_english_video_with_indonesian_manual_translation_uses_english(self):
        info = {"language": "en",
                "subtitles": {"ar": _track("ar"), "id": _track("id"), "en": _track("en")},
                "automatic_captions": {"en-orig": _track("en-orig"), "id": _track("id", translated=True)}}
        text, saved = self._fetch("tedLikeVid1", info)
        self.assertIn("human voice", text)
        self.assertEqual(saved, ["tedLikeVid1.cap.en.vtt"])

    def test_english_video_without_manual_uses_original_auto_caption(self):
        info = {"language": "en", "subtitles": {"id": _track("id")},
                "automatic_captions": {"en": _track("en"), "en-orig": _track("en-orig"),
                                       "id": _track("id", translated=True)}}
        text, saved = self._fetch("bbcLikeVid2", info)
        self.assertIn("human voice", text)
        self.assertEqual(saved, ["bbcLikeVid2.cap.en.vtt"])

    def test_indonesian_video_still_uses_indonesian(self):
        info = {"language": "id", "subtitles": {"en": _track("en")},
                "automatic_captions": {"id": _track("id"), "id-orig": _track("id-orig"),
                                       "en": _track("en", translated=True)}}
        text, saved = self._fetch("idLikeVid3", info)
        self.assertIn("Suara terkuat", text)
        self.assertEqual(saved, ["idLikeVid3.cap.id.vtt"])

    def test_unknown_language_keeps_old_order(self):
        info = {"language": None, "subtitles": {"id": _track("id"), "en": _track("en")},
                "automatic_captions": {}}
        text, saved = self._fetch("noLangVid4", info)
        self.assertIn("Suara terkuat", text)


if __name__ == "__main__":
    unittest.main()
