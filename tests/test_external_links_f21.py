"""AUDIT-F21: link dari feed eksternal (trending/threads/artikel) hanya boleh http(s)."""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)

APP_JS = Path(__file__).resolve().parent.parent / "static" / "app.js"

NODE_RUNNER = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
const k = src.indexOf("function safeUrl(");
const fn = new Function(src.slice(k, src.indexOf("\n}", k) + 2) + "\nreturn safeUrl;")();
const cases = JSON.parse(fs.readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(cases.map(fn)));
"""


class TestExternalLinks(unittest.TestCase):
    def test_every_external_link_goes_through_safeUrl(self):
        lines = APP_JS.read_text(encoding="utf-8").splitlines()
        bad = []
        for n, ln in enumerate(lines, 1):
            # href/src dinamis pada link yang membuka tab baru = URL dari luar
            if 'target="_blank"' in ln and re.search(r'href="\'\s*\+', ln) and "safeUrl(" not in ln:
                bad.append(n)
            if re.search(r"window\.open\(v\.url", ln) or re.search(r'<iframe src="\'\s*\+\s*esc\(v\.', ln):
                bad.append(n)
        self.assertEqual(bad, [], "baris app.js ini memakai URL eksternal tanpa safeUrl()")

    @unittest.skipUnless(shutil.which("node"), "node tidak terpasang")
    def test_safeUrl_blocks_non_http_schemes(self):
        cases = ["https://news.example/a", "http://x.test/?q=1", "  HTTPS://A.B/ ",
                 "javascript:alert(1)", " JavaScript:alert(1)", "data:text/html,<b>x</b>",
                 "vbscript:x", "//evil.test/x", "", None]
        r = subprocess.run(["node", "-e", NODE_RUNNER, str(APP_JS)], input=json.dumps(cases),
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out[:3], ["https://news.example/a", "http://x.test/?q=1", "HTTPS://A.B/"])
        self.assertEqual(out[3:], ["#"] * 7)

    @unittest.skipUnless(shutil.which("node"), "node tidak terpasang")
    def test_app_js_still_parses(self):
        r = subprocess.run(["node", "--check", str(APP_JS)], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
