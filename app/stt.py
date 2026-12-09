"""SpeechToTextService — abstraction ringan.

Prioritas (sesuai prinsip "heavy AI only when necessary"):
1. CaptionProvider: caption/subtitle YouTube bila tersedia (cepat, tanpa model).
2. WhisperProvider: OPTIONAL, hanya bila user mengaktifkan dan faster-whisper
   terinstall. Model TIDAK diunduh otomatis tanpa izin user.

Tidak ada kode di sini yang mengunduh model secara diam-diam.
"""
from . import pipeline


class CaptionProvider:
    name = "caption"

    def get_segments(self, vid, url, duration):
        segs = pipeline.fetch_captions(vid, url)
        if not segs:
            return None
        covered = sum(e - s for s, e, _ in segs)
        # video panjang (live/gaming) sering punya jeda tanpa ucapan -> cukup >= 10 segmen atau >= 15% durasi
        if len(segs) < 3 or (len(segs) < 10 and covered < 0.15 * max(1, duration)):
            return None
        return segs


class WhisperProvider:
    name = "whisper"

    def __init__(self):
        self._models = {}

    @staticmethod
    def available():
        try:
            import faster_whisper  # noqa: F401
            return True
        except Exception:
            return False

    def _model(self, name):
        if name not in self._models:
            pipeline._patch_av()
            from faster_whisper import WhisperModel
            self._models[name] = WhisperModel(name, device="cpu", compute_type="int8")
        return self._models[name]

    def transcribe_full(self, wav, progress=None):
        m = self._model("base")
        segments, info = m.transcribe(str(wav), beam_size=5)
        out = []
        total = getattr(info, "duration", None) or 1.0
        for i, s in enumerate(segments):
            out.append((s.start, s.end, s.text.strip()))
            if progress and i % 25 == 0:
                progress(min(99, int(100 * s.end / total)))
        return out

    def transcribe_words_exact(self, clip_wav):
        """Transkripsi ulang audio klip yang SUDAH dipotong (mulai 0.00 dtk)
        dengan word_timestamps=True + vad_filter=True agar karaoke 100% sinkron."""
        try:
            m = self._model("small")
            try:
                segments, _ = m.transcribe(
                    str(clip_wav), word_timestamps=True, vad_filter=True, beam_size=5
                )
            except Exception:
                segments, _ = m.transcribe(
                    str(clip_wav), word_timestamps=True, beam_size=5
                )
            words = []
            for s in segments:
                for w in (s.words or []):
                    if w.word.strip():
                        words.append((float(w.start), float(w.end), w.word.strip()))
            return words or None
        except Exception:
            return None

    def transcribe_words(self, wav, start, end):
        """Word-level timestamps untuk karaoke. Mengembalikan None bila gagal."""
        try:
            clip_wav = pipeline.DATA / "tmp_clip.wav"
            dur = max(1.0, end - start)
            pipeline.sh(["ffmpeg", "-y", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}",
                         "-i", str(wav), "-af", "asetpts=PTS-STARTPTS",
                         "-ar", "16000", "-ac", "1",
                         "-c:a", "pcm_s16le", str(clip_wav)])
            raw_words = self.transcribe_words_exact(clip_wav)
            clip_wav.unlink(missing_ok=True)
            if not raw_words:
                return None
            return [(ws + start, we + start, wt) for ws, we, wt in raw_words]
        except Exception:
            return None


class SpeechToTextService:
    def __init__(self, whisper_enabled=False):
        self.caption = CaptionProvider()
        self.whisper = WhisperProvider()
        self.whisper_enabled = whisper_enabled and WhisperProvider.available()

    def get_transcript(self, vid, url, wav, duration, progress=None):
        """-> (segments, source). Fallback ke mode audio+heatmap bila transkrip tidak tersedia."""
        segs = self.caption.get_segments(vid, url, duration)
        if segs:
            return segs, "caption"
        if self.whisper_enabled:
            if progress:
                progress(0)
            segs = self.whisper.transcribe_full(wav, progress)
            if len(segs) >= 3:
                return segs, "whisper"
        return [], "audio+heatmap"

    def get_words(self, wav, start, end):
        """Karaoke word-level; None bila whisper tidak aktif/tersedia."""
        if not self.whisper_enabled:
            return None
        return self.whisper.transcribe_words(wav, start, end)

    def get_words_from_clip(self, clip_wav):
        """Karaoke word-level langsung pada audio klip yang sudah dipotong (offset 0.00)."""
        if not self.whisper_enabled:
            return None
        return self.whisper.transcribe_words_exact(clip_wav)
