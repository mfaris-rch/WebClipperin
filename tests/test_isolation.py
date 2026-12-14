"""AUDIT-F05: test suite tidak pernah memakai data/ asli."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402  (AUDIT-F05: wajib sebelum import app)
from app import config, db, main, pipeline  # noqa: E402


class TestDataIsolation(unittest.TestCase):
    def test_runtime_paths_point_to_temp_dir(self):
        real = _isolation.REAL_DATA
        tmp = _isolation.TEST_DATA.resolve()
        self.assertNotEqual(tmp, real)
        for p in (config.DATA, pipeline.DATA, db.DB_PATH.parent, config.SETTINGS_PATH.parent,
                  main.UPLOADS_DIR.parent):
            self.assertEqual(Path(p).resolve(), tmp, p)

    def test_real_credentials_from_dotenv_not_used(self):
        self.assertFalse(config.ai_configured())
        self.assertFalse(config.youtube_api_configured())
        self.assertEqual(config.gemini_api_key(), "")

    def test_every_test_module_imports_isolation_before_app(self):
        for f in sorted(Path(__file__).parent.glob("test_*.py")):
            src = f.read_text(encoding="utf-8")
            iso = src.find("from tests import _isolation")
            app_imp = re.search(r"^(from app|import app)\b", src, re.M)
            self.assertGreaterEqual(iso, 0, f"{f.name} tidak meng-import tests._isolation")
            if app_imp:
                self.assertLess(iso, app_imp.start(), f"{f.name}: _isolation harus sebelum import app")


if __name__ == "__main__":
    unittest.main()
