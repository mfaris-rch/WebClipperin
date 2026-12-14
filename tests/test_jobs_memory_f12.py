"""AUDIT-F12: job lama yang sudah selesai dibuang dari memori; job hilang memberi arahan yang jelas."""
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from fastapi import HTTPException  # noqa: E402
from app import main  # noqa: E402


class TestJobPruning(unittest.TestCase):
    def setUp(self):
        self._saved = dict(main.jobs)

    def tearDown(self):
        main.jobs.clear()
        main.jobs.update(self._saved)

    def _job(self, status, age_sec):
        jid = main.new_job("test")
        main.jobs[jid].update(status=status, updated_at=time.time() - age_sec)
        return jid

    def test_old_finished_jobs_pruned_running_kept(self):
        old = main.JOB_TTL_SEC + 60
        old_done, old_err = self._job("done", old), self._job("error", old)
        old_running, old_queued = self._job("running", old), self._job("queued", old)
        recent_done = self._job("done", 60)
        main.new_job("test")
        self.assertNotIn(old_done, main.jobs)
        self.assertNotIn(old_err, main.jobs)
        for jid in (old_running, old_queued, recent_done):
            self.assertIn(jid, main.jobs)

    def test_missing_job_message_is_actionable(self):
        for call in (lambda: main.api_job("tidak-ada"),):
            with self.assertRaises(HTTPException) as cm:
                call()
            self.assertEqual(cm.exception.status_code, 404)
            self.assertIn("restart", cm.exception.detail)
            self.assertIn("Riwayat Render", cm.exception.detail)
        import asyncio
        with self.assertRaises(HTTPException) as cm:
            asyncio.run(main.api_job_events("tidak-ada"))
        self.assertEqual(cm.exception.detail, main.JOB_GONE_MSG)


if __name__ == "__main__":
    unittest.main()
