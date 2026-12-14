import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import analyzer, main


class TestTitlesAndHooks(unittest.TestCase):
    def test_audio_heatmap_clips_have_unique_hooks_and_reasons(self):
        dur = 180.0
        energy = [(float(t), 40.0 + (50.0 if t in (20, 80, 140) else 0.0)) for t in range(int(dur))]
        heatmap = [
            {"start_time": 18, "end_time": 26, "value": 0.9},
            {"start_time": 78, "end_time": 86, "value": 0.65},
            {"start_time": 138, "end_time": 146, "value": 0.3},
        ]
        clips = analyzer.find_clips([], energy, dur, max_clips=4, heatmap=heatmap)
        self.assertGreaterEqual(len(clips), 3)
        hooks = [c["hook"] for c in clips]
        reasons = [c["viral_reason"] for c in clips]
        self.assertEqual(len(set(hooks)), len(hooks), f"Hooks should be unique: {hooks}")
        self.assertEqual(len(set(reasons)), len(reasons), f"Reasons should be unique: {reasons}")
        for h in hooks:
            self.assertNotEqual(h, "Momen reaksi / energi suara tinggi")

    def test_clip_default_title_never_generic_clip_and_top3_unique(self):
        c1 = {"start": 12.0, "end": 42.0, "hook": "", "text": ""}
        c2 = {"start": 75.0, "end": 105.0, "hook": "", "text": ""}
        c3 = {"start": 130.0, "end": 160.0, "hook": "", "text": ""}
        used = set()
        titles = []
        for c in (c1, c2, c3):
            cnt = analyzer.lite_content(c, "Podcast Demo Panjang")
            t = main._clip_default_title({**c, "titles": cnt["titles"]}, "Podcast Demo Panjang", c["start"], used)
            used.add(t.lower())
            titles.append(t)
        self.assertNotIn("Clip", titles)
        self.assertEqual(len(set(titles)), 3, f"Top 3 titles must be distinct: {titles}")


if __name__ == "__main__":
    unittest.main()
