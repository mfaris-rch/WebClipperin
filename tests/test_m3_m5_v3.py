"""End-to-end tests for Milestones 3, 4, and 5:
- SSE /api/jobs/{id}/events
- 1-Click Demo mode (POST /api/demo)
- Batch Render Top-3 (POST /api/jobs/{id}/render-top3)
- Render history delete (DELETE /api/renders/{id})
- Manual clip excerpt + render (clip_index=-1)
- Eval summary endpoint (GET /api/eval reading data/eval.json)
- Docker packaging files existence
"""
import asyncio
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import db, main, pipeline  # noqa: E402


class TestMilestones3To5(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.created_projects = []

    @classmethod
    def tearDownClass(cls):
        for pid in cls.created_projects:
            try:
                for r in db.list_renders(pid):
                    f = pipeline.DATA / (r.get("file") or "")
                    if f.is_file():
                        f.unlink(missing_ok=True)
                db.delete_project(pid)
            except Exception:
                pass

    def test_eval_endpoint_reads_data_eval_json(self):
        ev = main.api_eval()
        self.assertTrue(ev["available"])
        self.assertEqual(ev["summary"]["total_videos"], 10)
        self.assertEqual(ev["summary"]["total_queries"], 20)
        self.assertGreaterEqual(ev["summary"]["top3_hit_rate_pct"], 80.0)

    def test_docker_and_readme_files_present(self):
        for rel in ("Dockerfile", "docker-compose.yml", ".dockerignore", ".gitignore", "README.md", "eval/run_eval.py", "data/eval.json"):
            p = ROOT / rel
            self.assertTrue(p.exists(), f"Missing {rel}")
            self.assertGreater(p.stat().st_size, 20)

    def test_demo_sse_top3_batch_and_delete_render(self):
        # 1) Run 1-Click Demo analysis
        jid = main.new_job("demo")
        main.do_analyze_demo(jid)
        job = main.jobs[jid]
        self.assertEqual(job["status"], "done", job.get("error"))
        self.assertEqual(job["stage"], "done")
        pid = job["result"]["project_id"]
        self.created_projects.append(pid)
        self.assertGreaterEqual(len(job["result"]["clips"]), 3)

        # 2) Verify SSE endpoint emits valid 'data: {...}' event for done job
        async def _read_sse():
            resp = await main.api_job_events(jid)
            chunks = []
            async for ch in resp.body_iterator:
                chunks.append(ch.decode("utf-8") if isinstance(ch, bytes) else ch)
            return "".join(chunks)

        sse_text = asyncio.run(_read_sse())
        self.assertIn("data: ", sse_text)
        first_line = next(ln for ln in sse_text.splitlines() if ln.startswith("data: "))
        ev_payload = json.loads(first_line[6:])
        self.assertEqual(ev_payload["status"], "done")
        self.assertEqual(ev_payload["stage"], "done")
        self.assertEqual(ev_payload["result"]["project_id"], pid)

        # 3) Verify manual clip excerpt endpoint
        ex = main.api_project_excerpt(pid, start=5.0, end=20.0)
        self.assertTrue(ex["clip"]["manual"])
        self.assertTrue(ex["clip"]["text"])

        # 4) Run Batch Render Top-3 (resolving via analyze job_id!)
        batch_jid = main.new_job("render_top3")
        req = main.BatchRenderReq(
            format="9:16",
            subtitle_enabled=True,
            subtitle_style="pill",
            highlight_color="blue",
            smart_crop=False,
        )
        main.do_render_top3(batch_jid, pid, req)
        bjob = main.jobs[batch_jid]
        self.assertEqual(bjob["status"], "done", bjob.get("error"))
        self.assertEqual(bjob["result"]["completed"], 3)
        self.assertEqual(len(bjob["result"]["items"]), 3)
        for it in bjob["result"]["items"]:
            self.assertEqual(it["status"], "done")
            self.assertTrue(it["file"].startswith("/api/download/"))

        # 5) Verify history delete endpoint deletes DB row & MP4 file
        renders = db.list_renders(pid)
        self.assertGreaterEqual(len(renders), 3)
        rid_del = renders[0]["id"]
        fname_del = renders[0]["file"]
        self.assertTrue((pipeline.DATA / fname_del).exists())
        main.api_delete_render(rid_del)
        self.assertIsNone(db.get_render(rid_del))
        self.assertFalse((pipeline.DATA / fname_del).exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
