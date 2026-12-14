"""AUDIT-F23: README menjalankan SEMUA test, menjelaskan isolasi data/, peringatan eval, dan OpenCV di Windows."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)

README = (ROOT / "README.md").read_text(encoding="utf-8")


def _section(title_prefix):
    m = re.search(rf"^##+ {re.escape(title_prefix)}.*?(?=^##+ |\Z)", README, re.S | re.M)
    if not m:
        raise AssertionError(f"Bagian README '{title_prefix}' tidak ditemukan")
    return m.group(0)


class TestReadmeF23(unittest.TestCase):
    def test_documented_command_discovers_every_test_file(self):
        sec = _section("8. Pengujian Otomatis")
        m = re.search(r'-m unittest discover -s (\S+) -p "([^"]+)"', sec)
        self.assertIsNotNone(m, "README §8 harus memakai `unittest discover` (bukan daftar file manual)")
        self.assertNotRegex(sec, r"python tests/test_\w+\.py", "daftar file manual hanya menjalankan sebagian test")
        start, pattern = m.group(1), m.group(2)
        # Tiru `python -m unittest discover -s <start> -p <pattern>` di proses terpisah (tanpa menjalankan test)
        lister = ("import sys, unittest\n"
                  "def walk(s):\n"
                  "    for t in s:\n"
                  "        yield from walk(t) if isinstance(t, unittest.TestSuite) else [type(t).__module__]\n"
                  "print('\\n'.join(sorted(set(walk(unittest.TestLoader().discover(sys.argv[1], sys.argv[2]))))))\n")
        r = subprocess.run([sys.executable, "-c", lister, start, pattern], cwd=str(ROOT),
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        found = {ln.strip().rsplit(".", 1)[-1] for ln in r.stdout.splitlines() if ln.strip()}
        on_disk = {p.stem for p in (ROOT / "tests").glob("test_*.py")}
        self.assertEqual(on_disk - found, set(), "file test yang tidak ikut terjalankan oleh perintah README")

    def _has(self, sec, text, where):
        self.assertTrue(text in sec, f"README bagian {where} belum memuat {text!r}")

    def test_readme_explains_data_isolation(self):
        sec = _section("8. Pengujian Otomatis")
        self._has(sec, "tests/_isolation.py", "§8")
        self._has(sec, "CLIPKU_DATA_DIR", "§8")

    def test_readme_warns_eval_overwrites_tracked_file(self):
        sec = _section("7. Evaluasi")
        self._has(sec, "git checkout -- data/eval.json", "§7")
        self._has(sec, "salinan repo", "§7")

    def test_windows_steps_mention_opencv_consistent_with_runbat(self):
        sec = _section("A. Windows")
        self._has(sec, "opencv-python-headless", "§5A")
        self._has(sec, "Smart Crop", "§5A")
        self._has((ROOT / "run.bat").read_text(encoding="utf-8"), "opencv-python-headless", "run.bat")


if __name__ == "__main__":
    unittest.main()
