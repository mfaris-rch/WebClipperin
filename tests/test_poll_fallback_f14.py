"""AUDIT-F14: polling cadangan tidak menyerah setelah 10 menit selama job masih berjalan di server."""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)

APP_JS = Path(__file__).resolve().parent.parent / "static" / "app.js"

# pollJobFallback()/applyJobUI() asli dari app.js; jam tiruan: tiap jeda polling memajukan waktu simulasi.
NODE_RUNNER = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[1], "utf8");
function extract(sig) {
  const i = src.indexOf(sig); let d = 0;
  for (let k = src.indexOf(") {", i) + 2; k < src.length; k++) {
    if (src[k] === "{") d++; else if (src[k] === "}" && --d === 0) return src.slice(i, k + 1);
  }
}
let now = 0;
Date.now = () => now;
globalThis.setTimeout = (fn, ms) => { now += ms; setImmediate(fn); return 0; };
const [minutes, final] = JSON.parse(fs.readFileSync(0, "utf8"));
const api = async () => now < minutes * 60000 ? { status: "running", progress: 50, message: "..." }
  : (final === "done" ? { status: "done", result: { ok: 1 } } : { status: "error", error: "gagal di server" });
const poll = new Function("api", extract("function applyJobUI(") + extract("async function pollJobFallback(")
  + "\nreturn pollJobFallback;")(api);
poll("j", null, null, {}).then(r => process.stdout.write(JSON.stringify({ ok: r, min: now / 60000 })),
                               e => process.stdout.write(JSON.stringify({ err: e.message, min: now / 60000 })));
"""


@unittest.skipUnless(shutil.which("node"), "node tidak terpasang")
class TestPollFallbackNoFixedTimeout(unittest.TestCase):
    def _run(self, minutes, final):
        r = subprocess.run(["node", "-e", NODE_RUNNER, str(APP_JS)], input=json.dumps([minutes, final]),
                           capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_long_running_job_is_followed_until_done(self):
        out = self._run(45, "done")
        self.assertEqual(out.get("ok"), {"ok": 1}, out)
        self.assertGreaterEqual(out["min"], 45)

    def test_server_error_is_still_reported(self):
        out = self._run(12, "error")
        self.assertEqual(out.get("err"), "gagal di server", out)


class TestNoTimeoutMessageLeft(unittest.TestCase):
    def test_static(self):
        self.assertFalse("Timeout. Coba lagi." in APP_JS.read_text(encoding="utf-8"),
                         "polling cadangan tidak boleh punya batas waktu tetap lagi")


if __name__ == "__main__":
    unittest.main()
