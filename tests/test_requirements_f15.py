"""AUDIT-F15: dependency wajib punya batas atas versi mayor (kecuali yt-dlp yang memang harus selalu terbaru)."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)

ROOT = Path(__file__).resolve().parent.parent


class TestRequirementsBounds(unittest.TestCase):
    def test_required_deps_have_upper_bound(self):
        reqs = {}
        for ln in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
            ln = ln.split("#", 1)[0].strip()
            if ln:
                name = re.split(r"[<>=!~\[ ;]", ln, maxsplit=1)[0].lower()
                reqs[name] = ln
        self.assertEqual(set(reqs), {"fastapi", "uvicorn", "python-multipart", "numpy", "yt-dlp", "yt-dlp-ejs"},
                         "requirements wajib berubah? (CLAUDE.md: jangan tambah dependency tanpa persetujuan)")
        for name, spec in reqs.items():
            self.assertIn(">=", spec, spec)
            if name not in ("yt-dlp", "yt-dlp-ejs"):  # keduanya harus selalu terbaru (yt-dlp-ejs: EVAL-10 #1)
                self.assertRegex(spec, r",<\d", f"{name} belum punya batas atas")


if __name__ == "__main__":
    unittest.main()
