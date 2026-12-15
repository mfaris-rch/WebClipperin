"""EVAL-10 R1: Smart Crop meleset pada podcast (dinding kosong, pembicara separuh).

Penyebab: di OpenCV 5 tidak ada Haar (CascadeClassifier) maupun HOG, jadi tidak ada wajah terdeteksi dan
crop jatuh ke titik buta 0,28. Selain itu batas shot tidak sejajar cut kamera dan timeline > 16 segmen dipotong.
Perbaikan: analisis per frame, cut tepat, bukti terkuat per shot (wajah > badan > gerak > saliency > tengah).
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import pipeline  # noqa: E402

WIN = 9 / 16 * 1080 / 1920  # lebar jendela crop 9:16 dari sumber 16:9 (~0,316)


def _profile(n=160, at=(0.6, 0.7), level=1.0, base=0.0):
    p = np.full(n, base, dtype=np.float64)
    p[int(at[0] * n):int(at[1] * n)] = level
    return p


class TestWindowPeak(unittest.TestCase):
    def test_peak_follows_mass(self):
        x, conc = pipeline._window_peak(_profile(at=(0.60, 0.70)), WIN)
        self.assertAlmostEqual(x, 0.65, delta=0.02)
        self.assertGreater(conc, 1.25)

    def test_no_left_bias_when_many_windows_hold_everything(self):
        # massa sempit di 0.45-0.55: dulu argmax memilih jendela paling kiri -> crop bergeser ke kiri
        x, _ = pipeline._window_peak(_profile(at=(0.45, 0.55)), WIN)
        self.assertAlmostEqual(x, 0.50, delta=0.02)

    def test_flat_profile_is_not_concentrated(self):
        _, conc = pipeline._window_peak(np.ones(160), WIN)
        self.assertAlmostEqual(conc, 1.0, delta=0.02)


class TestShotAnchorPriority(unittest.TestCase):
    def test_face_wins(self):
        x, y, why = pipeline._shot_anchor([(0.52, 0.30), (0.50, 0.32), (0.51, 0.31)], [(0.2, 0.3)],
                                          np.stack([_profile(at=(0.1, 0.2))] * 2), None, WIN)
        self.assertAlmostEqual(x, 0.51, delta=0.01)
        self.assertTrue(why.startswith("wajah"), why)

    def test_body_when_no_face(self):
        x, _, why = pipeline._shot_anchor([], [(0.62, 0.30), (0.64, 0.30)], None, None, WIN)
        self.assertAlmostEqual(x, 0.63, delta=0.01)
        self.assertTrue(why.startswith("badan"), why)

    def test_head_band_motion_beats_hand_motion(self):
        # kepala bergerak di 0.45-0.55 (pita atas), tangan heboh di 0.70-0.85 (pita penuh)
        mot = np.stack([_profile(at=(0.45, 0.55)), _profile(at=(0.70, 0.85), level=5.0)])
        x, y, why = pipeline._shot_anchor([], [], mot, None, WIN)
        self.assertAlmostEqual(x, 0.50, delta=0.03)
        self.assertEqual(y, pipeline._SC_DEFAULT_Y)
        self.assertTrue(why.startswith("gerak kepala"), why)

    def test_saliency_when_motion_is_flat(self):
        x, _, why = pipeline._shot_anchor([], [], np.ones((2, 160)), _profile(n=64, at=(0.55, 0.65)), WIN)
        self.assertAlmostEqual(x, 0.60, delta=0.04)
        self.assertTrue(why.startswith("saliency"), why)

    def test_no_evidence_goes_to_center_not_blind_028(self):
        x, y, why = pipeline._shot_anchor([], [], None, None, WIN)
        self.assertEqual((x, y), (0.5, pipeline._SC_DEFAULT_Y))
        self.assertTrue(why.startswith("tengah"), why)


class TestFaceCluster(unittest.TestCase):
    def test_talking_person_beats_more_detectable_listener(self):
        listener = [(0.30, 0.35, 0.27, 0.33)] * 8   # wajah pendengar lebih sering terdeteksi
        speaker = [(0.52, 0.33, 0.49, 0.55)] * 4    # pembicara lebih jarang terdeteksi, tapi kepalanya bergerak
        head = _profile(at=(0.48, 0.56), level=3.0, base=0.1)
        pts = pipeline._pick_face_cluster(listener + speaker, head, n_samples=10)
        self.assertTrue(all(abs(p[0] - 0.52) < 0.01 for p in pts), pts)

    def test_single_false_detection_cannot_win(self):
        real = [(0.50, 0.33, 0.47, 0.53)] * 6
        fake = [(0.85, 0.60, 0.83, 0.87)]
        head = _profile(at=(0.80, 0.90), level=9.0, base=0.1)
        pts = pipeline._pick_face_cluster(real + fake, head, n_samples=8)
        self.assertTrue(all(abs(p[0] - 0.50) < 0.01 for p in pts), pts)


class TestTimelineLimits(unittest.TestCase):
    def test_more_than_16_shots_are_merged_not_truncated(self):
        segs = [[i * 1.0, (i + 1) * 1.0 if i % 3 else i + 0.5, 0.3 + 0.02 * i, 0.4, 1.0, "gerak"] for i in range(22)]
        for i in range(1, len(segs)):
            segs[i][0] = segs[i - 1][1]
        out = pipeline._limit_segments(segs, 16)
        self.assertEqual(len(out), 16)
        self.assertEqual(out[0][0], segs[0][0])
        self.assertEqual(out[-1][1], segs[-1][1])  # akhir klip tetap tercakup
        for a, b in zip(out, out[1:]):
            self.assertAlmostEqual(a[1], b[0])     # tanpa celah / tumpang tindih

    def test_crop_size_uses_smallest_zoom(self):
        _, _, ez = pipeline._tl_xy_expr(smart_timeline=[(3.0, 0.4, 0.6, 1.3), (6.0, 0.5, 0.3, 1.0)])
        self.assertEqual(ez, "1.000")


class TestOpenCV5WithoutHaar(unittest.TestCase):
    def test_missing_cascade_and_hog_do_not_crash(self):
        fake_cv2 = SimpleNamespace(data=SimpleNamespace(haarcascades="x/"))  # OpenCV 5: tanpa CascadeClassifier/HOG
        det = pipeline._smartcrop_detectors(fake_cv2)
        self.assertTrue(all(det[k] is None for k in ("frontal", "profile", "upper", "hog")))


def _make_clip(path, cut_times, xs, dur):
    """Video sintetis 1280x720 25 fps tanpa wajah: latar berganti warna di tiap cut, 'orang' (kotak terang
    bergoyang) di posisi xs[i] (piksel tengah) untuk tiap shot."""
    bounds = [0.0] + list(cut_times) + [dur]
    cols = ["0x202020", "0x605070", "0x304050", "0x504030"]
    inputs, labels = [], []
    for i, (a, b) in enumerate(zip(bounds, bounds[1:])):
        inputs += ["-f", "lavfi", "-i", f"color=c={cols[i % len(cols)]}:s=1280x720:r=25:d={b - a:.3f}"]
        labels.append(f"[{i}:v]")
    n = len(labels)
    x_expr = str(xs[-1])
    for t, x in reversed(list(zip(cut_times, xs))):
        x_expr = f"if(lt(t,{t}),{x},{x_expr})"
    fc = (f"{''.join(labels)}concat=n={n}:v=1:a=0[bg];"
          f"[bg][{n}:v]overlay=x='{x_expr}-50+25*sin(9*t)':y='150+10*sin(13*t)':eval=frame,format=yuv420p")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs,
                    "-f", "lavfi", "-i", f"color=c=0xE0C0A0:s=100x260:r=25:d={dur}",
                    "-filter_complex", fc, "-t", str(dur), "-c:v", "libx264", "-preset", "ultrafast",
                    str(path)], check=True)


@unittest.skipUnless(shutil.which("ffmpeg") and pipeline.cv2_available(), "butuh ffmpeg + opencv")
class TestSyntheticClip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="clipku_sc_"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_switch_lands_on_cut_between_samples(self):
        # cut di 3,3 dtk (di antara titik sampel lama): dulu crop pindah 0,3 dtk terlalu cepat
        clip = self.tmp / "cut33.mp4"
        _make_clip(clip, [3.3], [870, 384], 6.0)
        tl, _ = pipeline.face_track_timeline(clip, 0.0, 6.0)
        self.assertEqual(len(tl), 2, tl)
        (t_cut, x1, _, _), (t_end, x2, _, _) = tl
        self.assertAlmostEqual(t_cut, 3.3, delta=0.05)
        self.assertAlmostEqual(t_end, 6.0, delta=0.05)
        self.assertAlmostEqual(x1, 870 / 1280, delta=0.06)
        self.assertAlmostEqual(x2, 384 / 1280, delta=0.06)

    def test_frequent_camera_cuts_keep_subject_in_every_shot(self):
        # pola podcast multi-kamera: cut tiap 1 dtk, orang selalu di x~0,55 -> tiap shot harus tetap di orangnya.
        # (Penjaga regresi. Kegagalan asli 0,28 pada podcast nyata dibuktikan dengan contact sheet di
        # EVAL-10-VIDEO.md, karena gerak sintetis di sini cukup besar untuk lolos juga di kode lama.)
        clip = self.tmp / "multicam.mp4"
        cuts = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
        _make_clip(clip, cuts, [704] * (len(cuts) + 1), 8.0)
        tl, _ = pipeline.face_track_timeline(clip, 0.0, 8.0)
        self.assertTrue(tl)
        for t_end, x, _, _ in tl:
            self.assertAlmostEqual(x, 704 / 1280, delta=0.06, msg=tl)


if __name__ == "__main__":
    unittest.main()
