"""End-to-end tests for Milestone 2: POST /api/upload (MP4/MOV) -> analyze -> local render."""
import asyncio
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi import HTTPException, UploadFile  # noqa: E402
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import db, main, pipeline  # noqa: E402


class TestMilestone2Upload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.sample_mp4 = Path(cls.tmp.name) / "demo_clipku.mp4"
        pipeline.sh([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "testsrc=size=1280x720:duration=22",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=22",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-shortest", str(cls.sample_mp4),
        ])
        cls.sample_srt = (
            "1\n00:00:00,500 --> 00:00:06,000\nRahasia bikin video pendek viral tanpa biaya mahal?\n\n"
            "2\n00:00:06,200 --> 00:00:13,000\nTernyata 3 detik pertama menentukan apakah penonton bertahan.\n\n"
            "3\n00:00:13,200 --> 00:00:21,000\nCoba pakai subtitle karaoke dan framing otomatis hari ini!\n"
        ).encode("utf-8")
        cls.created_projects = []
        cls.created_vids = []

    @classmethod
    def tearDownClass(cls):
        for pid in cls.created_projects:
            try:
                db.delete_project(pid)
            except Exception:
                pass
        for vid in cls.created_vids:
            for p in pipeline.DATA.glob(f"{vid}*"):
                p.unlink(missing_ok=True)
        cls.tmp.cleanup()

    def test_upload_rejects_bad_ext_and_no_consent(self):
        bad = UploadFile(filename="notes.txt", file=io.BytesIO(b"x" * 2048))
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(main.api_upload(file=bad, subtitle=None, consent=True))
        self.assertEqual(ctx.exception.status_code, 400)

        mp4_stub = UploadFile(filename="clip.mp4", file=io.BytesIO(b"x" * 2048))
        with self.assertRaises(HTTPException) as ctx2:
            asyncio.run(main.api_upload(file=mp4_stub, subtitle=None, consent=False))
        self.assertEqual(ctx2.exception.status_code, 400)

    def test_upload_analyze_and_render_e2e(self):
        vid = "up_testm2demo"
        self.created_vids.append(vid)
        dst = pipeline.DATA / f"{vid}.mp4"
        dst.write_bytes(self.sample_mp4.read_bytes())
        (pipeline.DATA / f"{vid}.cap.id.srt").write_bytes(self.sample_srt)

        jid = main.new_job("upload")
        main.do_analyze_upload(jid, vid, dst, "Demo Upload ClipKu")
        job = main.jobs[jid]
        self.assertEqual(job["status"], "done", job.get("error"))
        res = job["result"]
        pid = res["project_id"]
        self.created_projects.append(pid)
        self.assertEqual(res["transcript_source"], "subtitle")
        self.assertGreaterEqual(len(res["clips"]), 1)
        self.assertTrue(res["info"]["thumbnail"].startswith("/api/download/"))

        # Render clip 0 directly from local upload (no yt-dlp!)
        rjid = main.new_job("render")
        req = main.RenderReq(
            project_id=pid,
            clip_index=0,
            start=0.0,
            end=8.0,
            format="9:16",
            subtitle_enabled=True,
            subtitle_style="pill",
            highlight_color="blue",
            smart_crop=False,
        )
        main.do_render(rjid, req)
        rjob = main.jobs[rjid]
        self.assertEqual(rjob["status"], "done", rjob.get("error"))
        out_file = pipeline.DATA / rjob["result"]["filename"]
        self.assertTrue(out_file.exists())
        self.assertGreater(out_file.stat().st_size, 5000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
