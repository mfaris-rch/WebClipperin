"""EVAL-10 R3: subtitle karaoke menumpuk dua baris, highlight menggeser teks, dan kedip di antara kata.

- Tiap event dulu dibungkus jadi 2 baris (\\N) -> terlihat dua baris menumpuk; sekarang satu baris per event
  (kecuali mega_impact yang memang blok 2-3 baris).
- hormozi dulu membesarkan kata aktif (\\fscx114) -> kata lain bergeser; sekarang hanya ganti warna.
- Event dulu diberi jeda 0,02 dtk -> pada 25 fps sebagian frame jatuh di jeda dan subtitle berkedip hilang;
  sekarang event yang menyambung berbagi batas waktu yang sama (libass: start <= t < end).
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import _isolation  # noqa: E402,F401  (AUDIT-F05: wajib sebelum import app)
from app import subtitles  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SENT = ("terakhir dia minum kafein yang dosis tinggi oke sebelum lari bolehkah saya ada yang boleh ada yang "
        "tergantung kalau minum kopi sering banget sebenarnya pelari-pelari profesional biasanya menghindari itu")
STYLES = ["clean", "bold", "highlight", "pill", "hormozi", "minimal"]


def _words():
    out, t = [], 0.3
    for w in SENT.split():
        d = 0.18 + 0.035 * len(w)
        out.append((t, t + d, w))
        t += d
    return out


def _cs(x):
    h, m, s = x.split(":")
    return round((int(h) * 3600 + int(m) * 60 + float(s)) * 100)


def _events(path):
    ev = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"Dialogue: \d+,([\d:.]+),([\d:.]+),[^,]*,[^,]*,\d+,\d+,\d+,[^,]*,(.*)$", ln)
        if m:
            ev.append((_cs(m.group(1)), _cs(m.group(2)), m.group(3)))
    return ev


class TestAssEvents(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="clipku_sub_"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _build(self, style, size="M", **src):
        p = self.tmp / f"{style}_{size}.ass"
        subtitles.build(str(p), style=style, size=size, **(src or {"words": _words()}))
        return _events(p)

    def _sources(self):
        segs = [(0.3, 4.0, "terakhir dia minum kafein yang dosis tinggi oke"),
                (4.0, 9.5, "sebelum lari bolehkah saya ada yang boleh ada yang tergantung kalau minum kopi")]
        return [{"words": _words()}, {"segments": segs}]

    def test_one_line_per_event_and_never_two_events_at_once(self):
        for style in STYLES:
            for size in ("S", "M", "L"):
                for src in self._sources():
                    ev = self._build(style, size, **src)
                    self.assertTrue(ev)
                    for st, en, txt in ev:
                        self.assertNotIn("\\N", txt, f"{style}/{size}: event dua baris: {txt}")
                        self.assertLess(st, en)
                    for (a0, a1, _), (b0, _, _) in zip(ev, ev[1:]):
                        self.assertLessEqual(a1, b0, f"{style}/{size}: dua event tampil bersamaan")

    def test_no_blink_between_consecutive_words(self):
        # celah < 0,1 dtk antar event = kedip 1-2 frame tanpa subtitle; harus nol (menyambung persis)
        for style in STYLES:
            ev = self._build(style)
            gaps = [b0 - a1 for (_, a1, _), (b0, _, _) in zip(ev, ev[1:]) if 0 < b0 - a1 < 10]
            self.assertEqual(gaps, [], f"{style}: ada celah pendek (cs) {gaps}")

    def test_highlight_does_not_change_text_size(self):
        for style in ("pill", "hormozi"):
            ev = self._build(style)
            for _, _, txt in ev:
                self.assertNotRegex(txt, r"\\fsc[xy](?!100\b)\d+\\fsc", f"{style}: ukuran berubah per kata")
                self.assertNotIn("\\fscx114", txt)
                # tag skala (kalau ada, untuk baris kepanjangan) harus sama untuk seluruh baris
                self.assertLessEqual(len(set(re.findall(r"\\fscx(\d+)", txt))), 1, txt)

    def test_pill_active_style_has_same_metrics(self):
        p = self.tmp / "pill.ass"
        subtitles.build(str(p), style="pill", words=_words())
        styles = {}
        for ln in p.read_text(encoding="utf-8").splitlines():
            if ln.startswith("Style: "):
                f = ln[7:].split(",")
                styles[f[0]] = f
        base, act = styles["ClipKu_pill"], styles["ClipKu_pill_active"]
        # Fontname, Fontsize, Bold, Italic, ScaleX, ScaleY, Spacing, Alignment, margin -> sama persis
        for i in (1, 2, 7, 8, 11, 12, 13, 18, 19, 20, 21):
            self.assertEqual(base[i], act[i], f"kolom style {i} beda: {base[i]} vs {act[i]}")

    def test_mega_impact_keeps_its_block_layout(self):
        ev = self._build("mega_impact")
        self.assertTrue(any("\\N" in t for _, _, t in ev))

    def test_split_is_balanced_without_orphan_word(self):
        ch = [(0, 1, w) for w in "KARENA AKU TIPIKAL YANG".split()]
        parts = subtitles._split_to_fit(ch, 19)
        self.assertEqual([" ".join(w[2] for w in p) for p in parts], ["KARENA AKU", "TIPIKAL YANG"])
        long_word = [(0, 1, "A"), (0, 1, "SUPERCALIFRAGILISTIK"), (0, 1, "B")]
        self.assertEqual(sum(len(p) for p in subtitles._split_to_fit(long_word, 10)), 3)  # tidak ada kata hilang

    def test_too_long_single_word_is_shrunk_uniformly(self):
        txt = subtitles._wrap_short("SUPERCALIFRAGILISTIKEKSPIALIDOSIS", max_chars=20)
        self.assertTrue(txt.startswith("{\\fscx"))
        self.assertNotIn("\\N", txt)
        self.assertEqual(subtitles._wrap_short("pendek saja", max_chars=20), "pendek saja")


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg tidak ada di PATH")
class TestRenderedByLibass(unittest.TestCase):
    """Render nyata lewat filter subtitles (libass) 25 fps: tidak boleh ada frame kosong di antara kata."""

    def test_no_blank_frames_while_speaking(self):
        tmp = Path(tempfile.mkdtemp(prefix="clipku_sub_"))
        try:
            words = _words()[:12]
            for style in ("pill", "hormozi"):
                ass = tmp / f"{style}.ass"
                subtitles.build(str(ass), style=style, words=words)
                ev = _events(ass)
                ffp = lambda p: str(p).replace("\\", "/").replace(":", "\\:")  # noqa: E731
                raw = subprocess.run(
                    ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x404040:s=1080x1920:r=25:d=5",
                     "-vf", f"subtitles='{ffp(ass)}':fontsdir='{ffp(ROOT / 'fonts')}',crop=1080:600:0:1100,"
                            "scale=270:150", "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"],
                    capture_output=True, check=True).stdout
                fr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 150, 270).astype(np.int16)
                has_text = (np.abs(fr - 0x40) > 40).any(axis=(1, 2))
                first, last = ev[0][0] / 100, ev[-1][1] / 100
                blank = [k for k in range(len(has_text)) if first + 0.04 < k / 25 < last - 0.04 and not has_text[k]]
                self.assertEqual(blank, [], f"{style}: subtitle berkedip hilang di frame {blank}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
