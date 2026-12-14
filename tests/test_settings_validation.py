import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import config


class TestSettingsValidation(unittest.TestCase):
    def setUp(self):
        self._orig = config.get_settings()

    def tearDown(self):
        config.save_settings(self._orig)

    def test_rejects_invalid_types_enums_and_unknown_keys_atomically(self):
        before = config.get_settings()
        for bad in (
            {"max_duration": "bukan-angka", "ai_mode": "hacker"},
            {"ai_mode": "lite", "unknown_key": 123},
            {"subtitle_size": "XL"},
            {"subtitle_style": "neon_slop"},
            {"highlight_color": "magenta"},
            {"smart_crop": "yes"},
            {"max_duration": 30},
            {"max_duration": 99999},
            {"max_duration": True},
        ):
            with self.assertRaises(ValueError):
                config.save_settings(bad)
        self.assertEqual(config.get_settings(), before)

    def test_accepts_valid_patch(self):
        updated = config.save_settings({"ai_mode": "lite", "max_duration": 3600, "subtitle_size": "S"})
        self.assertEqual(updated["ai_mode"], "lite")
        self.assertEqual(updated["max_duration"], 3600)
        self.assertEqual(updated["subtitle_size"], "S")


if __name__ == "__main__":
    unittest.main()
