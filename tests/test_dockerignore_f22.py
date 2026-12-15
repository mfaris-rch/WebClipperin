"""AUDIT-F22: build context Docker tidak membawa isi data/ runtime (upload, model, settings, cookies)."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)

ROOT = Path(__file__).resolve().parent.parent


class TestDockerignore(unittest.TestCase):
    def setUp(self):
        self.rules = [ln.strip() for ln in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
                      if ln.strip() and not ln.strip().startswith("#")]

    def test_data_is_allowlisted(self):
        self.assertIn("data/*", self.rules)
        # Pengecualian harus SETELAH data/* (aturan terakhir yang cocok menang)
        self.assertGreater(self.rules.index("!data/eval.json"), self.rules.index("data/*"))
        self.assertEqual([r for r in self.rules if r.startswith("!data/")], ["!data/eval.json"])

    def test_dockerfile_only_needs_allowlisted_data(self):
        df = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        copied = re.findall(r"^COPY\s+(data/\S+)", df, flags=re.M)
        self.assertEqual(copied, ["data/eval.json"])

    def test_env_variants_excluded(self):
        for r in (".env", ".env.*", ".git/"):
            self.assertIn(r, self.rules)


if __name__ == "__main__":
    unittest.main()
