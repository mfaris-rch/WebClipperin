"""EVAL-10 #1: yt-dlp butuh runtime JavaScript (Deno) + skrip solver yt-dlp-ejs untuk tantangan YouTube.
run.bat/run.sh memeriksa Deno dan memberi tahu cara memasangnya (tidak fatal); yt-dlp-ejs ikut terpasang."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)

ROOT = Path(__file__).resolve().parent.parent


class TestJsRuntime(unittest.TestCase):
    def test_runbat_checks_deno_and_explains_install_without_exiting(self):
        lines = [ln.strip() for ln in (ROOT / "run.bat").read_text(encoding="utf-8").splitlines()]
        i = next(n for n, ln in enumerate(lines) if re.match(r"where deno\b", ln))
        j = lines.index(":denook", i)
        blk = lines[i:j + 1]
        self.assertTrue(any("[PERINGATAN]" in ln and "Deno" in ln for ln in blk))
        self.assertTrue(any("winget install DenoLand.Deno" in ln for ln in blk))
        self.assertFalse(any(ln.lower().startswith(("exit", "pause")) for ln in blk),
                         "Deno hilang tidak boleh menghentikan app")
        uv = next(n for n, ln in enumerate(lines) if "uvicorn" in ln)
        self.assertLess(j, uv, "cek Deno harus sebelum server dijalankan")

    def test_runsh_checks_deno(self):
        sh = (ROOT / "run.sh").read_text(encoding="utf-8")
        self.assertIn("command -v deno", sh)
        self.assertLess(sh.index("command -v deno"), sh.index("uvicorn"))

    def test_solver_scripts_are_installed_with_requirements(self):
        names = {re.split(r"[<>=!~\[ ;]", ln.split("#", 1)[0].strip(), maxsplit=1)[0].lower()
                 for ln in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
                 if ln.split("#", 1)[0].strip()}
        self.assertIn("yt-dlp-ejs", names)

    def test_readme_lists_deno_as_prerequisite(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        sec = re.search(r"^### A\. Windows.*?(?=^### )", readme, re.S | re.M).group(0)
        self.assertIn("Deno", sec)
        self.assertIn("winget install DenoLand.Deno", sec)


if __name__ == "__main__":
    unittest.main()
