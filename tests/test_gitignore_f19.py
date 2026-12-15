"""AUDIT-F19: varian .env dan file rahasia runtime tidak boleh bisa ter-commit (auto_sync memakai git add -A)."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)

ROOT = Path(__file__).resolve().parent.parent


def _ignored(path):
    r = subprocess.run(["git", "check-ignore", "-q", "--no-index", path], cwd=ROOT,
                       capture_output=True, text=True, timeout=30)
    return r.returncode == 0


@unittest.skipUnless(shutil.which("git") and (ROOT / ".git").exists(), "bukan git work tree")
class TestGitignoreSecrets(unittest.TestCase):
    def test_secret_files_are_ignored(self):
        for p in (".env", ".env.local", ".env.production", "app/.env.local",
                  "data/settings.json", "data/cookies.txt", "cookies.txt", "data/clipku.db"):
            self.assertTrue(_ignored(p), f"{p} seharusnya di-.gitignore")

    def test_tracked_examples_are_not_ignored(self):
        for p in (".env.example", "data/eval.json"):
            self.assertFalse(_ignored(p), f"{p} harus tetap bisa di-track")


if __name__ == "__main__":
    unittest.main()
