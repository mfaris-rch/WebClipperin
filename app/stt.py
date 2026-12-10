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

    def get_segments(self, vid, url, duration, reason_out=None):
        segs = pipeline.fetch_captions(vid, url, reason_out=reason_out)
        if not segs:
            return None
        covered = sum(e - s for s, e, _ in segs)
        # video panjang (live/gaming) sering punya jeda tanpa ucapan -> cukup >= 10 segmen atau >= 15% durasi
        if len(segs) < 3 or (len(segs) < 10 and covered < 0.15 * max(1, duration)):
            if isinstance(reason_out, dict):
                reason_out["reason"] = "Caption terlalu pendek/minim ucapan; fallback ke audio+heatmap."
            return None
        return segs


class WhisperProvider:
    name = "whisper"

    def __init__(self):
        self._models = {}

    @staticmethod
    def _backend():
        try:
            import faster_whisper  # noqa: F401
            return "faster_whisper"
        except Exception:
            pass
        try:
            import whisper  # noqa: F401
            return "openai_whisper"
        except Exception:
            return ""

    @staticmethod
    def available():
        return bool(WhisperProvider._backend())

    def _model(self, name):
        backend = self._backend()
        key = (backend, name)
        if key not in self._models:
            if backend == "faster_whisper":
                pipeline._patch_av()
                from faster_whisper import WhisperModel
                self._models[key] = WhisperModel(name, device="cpu", compute_type="int8")
            elif backend == "openai_whisper":
                import whisper
                self._models[key] = whisper.load_model(name)
            else:
                raise RuntimeError("Whisper tidak terpasang.")
        return self._models[key]

    def transcribe_full(self, wav, progress=None):
        backend = self._backend()
        m = self._model("base")
        if backend == "openai_whisper":
            res = m.transcribe(str(wav), word_timestamps=False)
            return [
                (float(s["start"]), float(s["end"]), str(s.get("text") or "").strip())
                for s in (res.get("segments") or [])
                if str(s.get("text") or "").strip()
            ]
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
        dengan word_timestamps=True agar karaoke 100% sinkron dengan gelombang suara."""
        try:
            backend = self._backend()
            m = self._model("small")
            if backend == "openai_whisper":
                res = m.transcribe(str(clip_wav), word_timestamps=True)
                words = []
                for s in (res.get("segments") or []):
                    for w in (s.get("words") or []):
                        txt = str(w.get("word") or "").strip()
                        if txt:
                            words.append((float(w["start"]), float(w["end"]), txt))
                return words or None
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
        self.last_note = ""

    def get_transcript(self, vid, url, wav, duration, progress=None):
        """-> (segments, source). Fallback ke mode audio+heatmap bila transkrip tidak tersedia."""
        reason_box = {}
        segs = self.caption.get_segments(vid, url, duration, reason_out=reason_box)
        if segs:
            self.last_note = ""
            return segs, "caption"
        if self.whisper_enabled:
            if progress:
                progress(0)
            segs = self.whisper.transcribe_full(wav, progress)
            if len(segs) >= 3:
                self.last_note = ""
                return segs, "whisper"
        self.last_note = reason_box.get("reason") or "Transkrip tidak tersedia; fallback ke audio+heatmap."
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
