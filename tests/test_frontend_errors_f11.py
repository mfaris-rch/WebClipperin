"""AUDIT-F11: pesan error API di frontend selalu kalimat yang bisa dibaca, tidak pernah "[object Object]"."""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from pydantic import ValidationError  # noqa: E402
from app import main  # noqa: E402

APP_JS = Path(__file__).resolve().parent.parent / "static" / "app.js"

# Ekstrak blok asli dari app.js (helper error s.d. akhir api()) lalu evaluasi kasus dari stdin.
NODE_RUNNER = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
const start = src.indexOf("const HTTP_STATUS_MSG");
const apiAt = src.indexOf("async function api(");
let depth = 0, end = -1;
for (let k = src.indexOf("{", apiAt); k < src.length; k++) {
  if (src[k] === "{") depth++; else if (src[k] === "}" && --depth === 0) { end = k + 1; break; }
}
const fn = new Function(src.slice(start, end) + "\nreturn apiErrorMessage;")();
const cases = JSON.parse(fs.readFileSync(0, "utf8"));
process.stdout.write(JSON.stringify(cases.map(c => fn(c.body, c.status))));
"""


def _fastapi_422(payload):
    try:
        main.RenderReq.model_validate(payload)
    except ValidationError as e:
        return {"detail": json.loads(e.json(include_url=False))}
    raise AssertionError("payload seharusnya tidak valid")


class TestFrontendErrorMessages(unittest.TestCase):
    def test_no_raw_detail_usage_left(self):
        src = APP_JS.read_text(encoding="utf-8")
        raw = [n + 1 for n, ln in enumerate(src.splitlines()) if re.search(r"j\.detail\s*\|\|", ln)]
        self.assertEqual(raw, [], "baris app.js ini masih memakai j.detail mentah; pakai apiErrorMessage(j, status)")
        self.assertEqual(len(re.findall(r"apiErrorMessage\(j, (?:r|xhr)\.status\)", src)), 6)

    @unittest.skipUnless(shutil.which("node"), "node tidak terpasang")
    def test_every_error_shape_becomes_readable_sentence(self):
        cases = [
            {"status": 422, "body": _fastapi_422({"project_id": "x", "clip_index": "abc"})},
            {"status": 422, "body": _fastapi_422({})},
            {"status": 400, "body": {"detail": "Masukkan link video yang valid."}},
            {"status": 404, "body": {"detail": "Not Found"}},
            {"status": 405, "body": {"detail": "Method Not Allowed"}},
            {"status": 400, "body": {"detail": {"msg": "Kuota habis"}}},
            {"status": 502, "body": {}},
            {"status": 500, "body": None},
            {"status": 418, "body": {"detail": []}},
        ]
        r = subprocess.run(["node", "-e", NODE_RUNNER, str(APP_JS)], input=json.dumps(cases),
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        msgs = json.loads(r.stdout)
        for c, m in zip(cases, msgs):
            self.assertIsInstance(m, str)
            self.assertTrue(m.strip(), c)
            self.assertNotIn("[object", m)
            self.assertNotIn("Not Found", m)
            self.assertNotIn("Method Not Allowed", m)
        self.assertIn("clip_index harus berupa angka bulat", msgs[0])
        self.assertIn("project_id wajib diisi", msgs[1])
        self.assertEqual(msgs[2], "Masukkan link video yang valid.")
        self.assertEqual(msgs[5], "Kuota habis")
        self.assertIn("(HTTP 502)", msgs[6])
        self.assertIn("(HTTP 418)", msgs[8])


if __name__ == "__main__":
    unittest.main()
