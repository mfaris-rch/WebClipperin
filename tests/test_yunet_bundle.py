"""EVAL-10 R4: deteksi wajah YuNet (face_detection_yunet_2023mar.onnx) dibundel di app/models.

OpenCV 5 tidak lagi membawa Haar/HOG, jadi Smart Crop kehilangan deteksi wajah. Model YuNet (opencv_zoo, MIT)
sekarang ikut repo. Yang dijaga di sini:
- model ada, hash-nya sama dengan sumber resmi, dan benar-benar di-track git (bukan di data/ yang di-ignore);
- model termuat dengan cv2.FaceDetectorYN;
- model hilang/rusak atau OpenCV tanpa FaceDetectorYN -> None, tanpa error, Smart Crop tetap jalan;
- bila YuNet menemukan wajah, wajah itu yang menentukan posisi dan log [SmartCrop] mencatatnya;
- wajah yang bukan pembicara (gerak kepala jauh lebih padat di kepala lain) dilewati.
"""
import contextlib
import hashlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import pipeline  # noqa: E402
from tests.test_smartcrop_eval_r1 import _make_clip  # noqa: E402

MODEL = ROOT / "app" / "models" / "face_detection_yunet_2023mar.onnx"
MODEL_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"  # pointer LFS opencv_zoo
MODEL_SIZE = 232589


def _has_yunet():
    try:
        import cv2
    except Exception:  # noqa: BLE001
        return False
    return hasattr(cv2, "FaceDetectorYN")


class TestBundledModel(unittest.TestCase):
    def test_model_matches_official_hash(self):
        self.assertTrue(MODEL.is_file(), MODEL)
        data = MODEL.read_bytes()
        self.assertEqual(len(data), MODEL_SIZE)
        self.assertEqual(hashlib.sha256(data).hexdigest(), MODEL_SHA256)

    def test_license_is_bundled(self):
        lic = (MODEL.parent / "LICENSE-face_detection_yunet").read_text(encoding="utf-8")
        self.assertIn("MIT License", lic)
        self.assertIn("Shiqi Yu", lic)

    def test_code_looks_in_tracked_folder_first(self):
        self.assertEqual(pipeline._yunet_model_paths()[0], MODEL.resolve())

    @unittest.skipUnless(shutil.which("git") and (ROOT / ".git").exists(), "butuh git checkout")
    def test_model_is_tracked_by_git_as_binary(self):
        rel = "app/models/face_detection_yunet_2023mar.onnx"
        out = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), rel)
        attr = subprocess.run(["git", "check-attr", "binary", "--", rel], cwd=ROOT,
                              capture_output=True, text=True).stdout
        self.assertIn("binary: set", attr)  # core.autocrlf tidak boleh mengubah byte model
        ignored = subprocess.run(["git", "check-ignore", "-q", rel], cwd=ROOT)
        self.assertNotEqual(ignored.returncode, 0, "model tidak boleh ada di path yang di-.gitignore")


@unittest.skipUnless(_has_yunet(), "butuh OpenCV dengan FaceDetectorYN")
class TestModelLoads(unittest.TestCase):
    def test_detector_loads_and_runs(self):
        import cv2
        det = pipeline._yunet_detector(cv2, 480, 270)
        self.assertIsNotNone(det)
        blank = np.zeros((270, 480, 3), dtype=np.uint8)
        faces, src = pipeline._detect_faces(cv2, {}, det, blank, blank[:, :, 0], 480, 270)
        self.assertEqual((faces, src), ([], ""))


class TestFallbackWithoutModel(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="clipku_yunet_"))
        patcher = mock.patch.object(pipeline, "_YUNET_WARNED", set())
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _load(self, cv2, paths):
        buf = io.StringIO()
        with mock.patch.object(pipeline, "_yunet_model_paths", return_value=paths), \
                contextlib.redirect_stdout(buf):
            det = pipeline._yunet_detector(cv2, 480, 270)
        return det, buf.getvalue()

    def test_opencv_without_facedetectoryn(self):
        det, log = self._load(SimpleNamespace(), [MODEL])
        self.assertIsNone(det)
        self.assertIn("FaceDetectorYN", log)

    @unittest.skipUnless(_has_yunet(), "butuh OpenCV dengan FaceDetectorYN")
    def test_missing_model_returns_none(self):
        import cv2
        det, log = self._load(cv2, [self.tmp / "tidak_ada.onnx"])
        self.assertIsNone(det)
        self.assertIn("tidak ditemukan", log)

    @unittest.skipUnless(_has_yunet(), "butuh OpenCV dengan FaceDetectorYN")
    def test_corrupt_model_returns_none(self):
        import cv2
        bad = self.tmp / "face_detection_yunet_2023mar.onnx"
        bad.write_bytes(b"bukan model onnx" * 64)
        det, log = self._load(cv2, [bad])
        self.assertIsNone(det)
        self.assertIn("gagal dimuat", log)
        self.assertNotIn("tidak ditemukan", log)

    @unittest.skipUnless(shutil.which("ffmpeg") and pipeline.cv2_available(), "butuh ffmpeg + opencv")
    def test_smart_crop_still_works_without_model(self):
        clip = self.tmp / "tanpa_model.mp4"
        _make_clip(clip, [], [704], 4.0)
        buf = io.StringIO()
        with mock.patch.object(pipeline, "_yunet_model_paths", return_value=[self.tmp / "hilang.onnx"]), \
                contextlib.redirect_stdout(buf):
            tl, _ = pipeline.face_track_timeline(clip, 0.0, 4.0)
        self.assertTrue(tl)
        for _, x, _, _ in tl:
            self.assertAlmostEqual(x, 704 / 1280, delta=0.06, msg=tl)
        log = buf.getvalue()
        self.assertNotIn("wajah YuNet", log)
        self.assertNotIn("YuNet menentukan", log)


class _FakeYuNet:
    """Pengganti FaceDetectorYN: selalu mengembalikan satu wajah di kolom tengah cx (piksel frame analisis)."""

    def __init__(self, cx, w=40, score=0.95):
        self.cx, self.w, self.score = cx, w, score

    def detect(self, bgr):
        x = self.cx - self.w / 2.0
        row = [x, 60.0, self.w, self.w * 1.2] + [0.0] * 10 + [self.score]
        return 1, np.array([row], dtype=np.float32)


@unittest.skipUnless(shutil.which("ffmpeg") and pipeline.cv2_available(), "butuh ffmpeg + opencv")
class TestYuNetDecidesPosition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="clipku_yunet_tl_"))
        cls.clip = cls.tmp / "satu_orang.mp4"
        _make_clip(cls.clip, [], [704], 4.0)  # 'orang' bergoyang di x=704/1280

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def _run(self, fake):
        buf = io.StringIO()
        with mock.patch.object(pipeline, "_yunet_detector", return_value=fake), contextlib.redirect_stdout(buf):
            tl, duo = pipeline.face_track_timeline(self.clip, 0.0, 4.0)
        return tl, duo, buf.getvalue()

    def test_face_on_speaker_is_used_and_logged(self):
        cx = 704 / 1280 * 480  # frame analisis lebarnya 480 px
        tl, duo, log = self._run(_FakeYuNet(cx))
        self.assertEqual(len(tl), 1, tl)
        self.assertAlmostEqual(tl[0][1], 704 / 1280, delta=0.03)
        self.assertIn("alasan=wajah YuNet", log)
        self.assertIn("YuNet menentukan posisi di 1/1 segmen", log)
        self.assertFalse(duo)

    def test_low_score_face_is_ignored(self):
        _, _, log = self._run(_FakeYuNet(704 / 1280 * 480, score=pipeline.YUNET_SCORE_MIN - 0.2))
        self.assertNotIn("alasan=wajah YuNet", log)
        self.assertIn("YuNet menentukan posisi di 0/1 segmen", log)

    def test_tiny_crowd_face_is_ignored(self):
        _, _, log = self._run(_FakeYuNet(704 / 1280 * 480, w=12))
        self.assertNotIn("alasan=wajah YuNet", log)


class TestFaceVersusHeadMotion(unittest.TestCase):
    """Kasus klip berita: YuNet hanya menemukan wajah pendengar, pembicara tidak terdeteksi."""

    @staticmethod
    def _profile(spans, n=160):
        p = np.zeros(n)
        for a, b, lvl in spans:
            p[int(a * n):int(b * n)] = lvl
        return p

    def test_listener_face_skipped_when_speaker_moves_much_more(self):
        hm = self._profile([(0.30, 0.42, 1.0), (0.44, 0.56, 2.5)])
        use, note = pipeline._face_vs_motion([(0.36, 0.3)] * 4, hm, 0.127)
        self.assertFalse(use)
        self.assertIn("dilewati", note)

    def test_face_kept_when_motion_is_on_the_face(self):
        hm = self._profile([(0.30, 0.42, 2.5), (0.44, 0.56, 1.0)])
        self.assertEqual(pipeline._face_vs_motion([(0.36, 0.3)] * 4, hm, 0.127), (True, ""))

    def test_face_kept_when_other_head_only_slightly_busier(self):
        hm = self._profile([(0.30, 0.42, 1.0), (0.44, 0.56, 1.4)])
        self.assertTrue(pipeline._face_vs_motion([(0.36, 0.3)] * 4, hm, 0.127)[0])

    def test_face_kept_when_peak_is_same_head(self):
        # gerak tangan/kepala melebar sedikit di samping wajah yang sama: bukan kepala lain
        hm = self._profile([(0.30, 0.40, 1.0), (0.40, 0.44, 5.0)])
        self.assertTrue(pipeline._face_vs_motion([(0.36, 0.3)] * 4, hm, 0.127)[0])

    def test_no_motion_keeps_face(self):
        self.assertEqual(pipeline._face_vs_motion([(0.36, 0.3)], np.zeros(160), 0.127), (True, ""))


if __name__ == "__main__":
    unittest.main()
