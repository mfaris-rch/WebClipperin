"""ClipKu — Simple AI Video Clipper.

Mode operasi:
- LITE (default): heuristic lokal, caption YouTube, FFmpeg. Tanpa API key,
  tanpa model besar. Selalu bisa jalan.
- FULL AI: bila AI_API_KEY dikonfigurasi (.env) -> LLM untuk rerank clip
  + title/hook/caption/hashtag. Gagal -> fallback Lite otomatis.
"""
import asyncio
import base64
import json
import logging
import math
import os
import re
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, analyzer, config, db, pipeline, stt, subtitles, trending

VERSION = "3.0.0"
MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024  # 2 GB
ALLOWED_VIDEO_EXTS = {".mp4", ".mov"}
ALLOWED_SUB_EXTS = {".srt", ".vtt"}
ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".flac"}
ALLOWED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
UPLOADS_DIR = pipeline.DATA / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)

app = FastAPI(title="ClipKu")
executor = ThreadPoolExecutor(max_workers=2)
jobs = {}
# Kegagalan yang sengaja di-fallback (mis. AI -> mode Lite) tetap dicatat agar bisa dilacak (AUDIT-F13)
logger = logging.getLogger("clipku.main")

BASE = Path(__file__).resolve().parent.parent


# ---------- request models ----------

class InfoReq(BaseModel):
    url: str


class AnalyzeReq(BaseModel):
    url: str


class ContentReq(BaseModel):
    project_id: str
    clip_index: int = -1
    start: float | None = None
    end: float | None = None


class RenderReq(BaseModel):
    project_id: str
    clip_index: int
    title: str = ""
    start: float | None = None
    end: float | None = None
    format: str = "9:16"
    video_quality: str | None = None    # None = ikut settings ("720p" | "1080p")
    crop_position: str = "center"
    # EVAL-10 R1: titik tengah jendela crop manual, 0.0 (kiri) .. 1.0 (kanan) dari lebar video sumber.
    # Diisi = Smart Crop dilewati dan posisi ini dipakai apa adanya. None = otomatis (Smart Crop / crop_position).
    crop_x: float | None = None
    subtitle_enabled: bool = True
    subtitle_style: str = "bold"
    subtitle_size: str = "M"
    subtitle_position: str = "bottom"
    subtitle_offset_ms: int | None = None
    subtitle_offset_sec: float | None = None
    hashtags: list[str] = []
    # --- fitur pro ---
    smart_crop: bool | None = None      # None = ikut settings
    silence_cut: bool | None = None
    music: bool | None = None
    highlight_color: str = "yellow"
    social_preset: str = "tiktok"       # tiktok | reels | shorts
    # --- layout & watermark (baru v2.3) ---
    split: str | None = None           # None | "left" | "right" (khusus 9:16)
    bg_blur: bool = False              # latar blur portrait (khusus 9:16)
    watermark_text: str = ""
    watermark_pos: str = "top-right"   # 4 sudut
    watermark_image_data: str | None = None  # data URL base64 (png/jpg/webp/gif)
    # --- NLE Multi-Track timeline ---
    timeline: dict | None = None
    timeline_state: dict | None = None


class SettingsReq(BaseModel):
    patch: dict[str, object]


class SearchShortsReq(BaseModel):
    q: str
    max_results: int = 12


class CompilationItem(BaseModel):
    url: str
    start: float = 0.0
    end: float | None = None


class CompilationReq(BaseModel):
    items: list[CompilationItem]
    title: str = "Kompilasi Short"


class AlbumVisual(BaseModel):
    type: str = "video"          # "video" | "image" | "youtube"
    file_id: str | None = None
    url: str | None = None


class AlbumTrack(BaseModel):
    audio_id: str
    title: str | None = None


class AlbumReq(BaseModel):
    visual: AlbumVisual
    tracks: list[AlbumTrack]
    title: str = "Album Musik"
    format: str = "16:9"
    crossfade: bool = True
    show_titles: bool = True


class TrendingReq(BaseModel):
    country: str = "ID"
    category: str = "all"
    refresh: bool = False


class ThreadsReq(BaseModel):
    q: str = ""


class GenerateIGReq(BaseModel):
    topic: str
    category: str = "national"
    articles: list[dict] = []


class FootageReq(BaseModel):
    q: str
    orientation: str = "portrait"


class ExtractFactsReq(BaseModel):
    url: str = ""
    title: str = ""
    media: str = ""
    date: str = ""


class FactSegment(BaseModel):
    type: str = "fact"                 # "headline" | "fact" | "screenshot"
    text: str = ""
    source_label: str = ""
    duration: float = 5.0
    og_image_url: str = ""
    screenshot_file_id: str = ""
    footage_url: str = ""
    footage_type: str = "image"
    source_platform: str = ""
    license_label: str = ""


class FactVideoReq(BaseModel):
    title: str = "Video Fakta"
    segments: list[FactSegment]


# ---------- helpers ----------

# Status job hanya di memori. Job yang sudah selesai/gagal dibuang setelah JOB_TTL_SEC agar memori tidak
# terus bertambah; job yang masih berjalan/antre tidak pernah dibuang (AUDIT-F12).
JOB_TTL_SEC = 6 * 3600
JOB_GONE_MSG = ("Job tidak ditemukan. Server mungkin baru di-restart atau job ini sudah lama selesai. "
                "Hasil yang sudah jadi tetap ada di Riwayat Render; bila belum ada, ulangi prosesnya ya.")


def _prune_jobs(now=None):
    now = now or time.time()
    for k, j in list(jobs.items()):
        if j.get("status") in ("done", "error") and now - float(j.get("updated_at") or now) > JOB_TTL_SEC:
            jobs.pop(k, None)


def new_job(jtype):
    _prune_jobs()
    jid = uuid.uuid4().hex[:12]
    jobs[jid] = {
        "id": jid, "type": jtype, "status": "queued", "stage": "queued",
        "progress": 0, "message": "Menunggu...", "result": None, "error": None,
        "items": [], "updated_at": time.time(),
    }
    return jid


def setp(jid, p, msg, stage=None):
    upd = {"status": "running", "progress": int(p), "message": msg, "updated_at": time.time()}
    if stage:
        upd["stage"] = stage
    else:
        low = (msg or "").lower()
        if "transkrip" in low or "subtitle" in low:
            upd["stage"] = "transcribing"
        elif "menilai" in low or "menganalisis" in low or "gemini" in low:
            upd["stage"] = "scoring"
        elif "mengunduh" in low or "menyiapkan video" in low:
            upd["stage"] = "downloading"
        elif "render" in low or "wajah" in low or "jeda" in low or "memotong" in low:
            upd["stage"] = "rendering"
        else:
            upd["stage"] = jobs[jid].get("stage") or "running"
    jobs[jid].update(upd)


def fail(jid, msg):
    jobs[jid].update(status="error", stage="failed", message="Gagal", error=msg, updated_at=time.time())


_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def clean_msg(e, limit=300):
    """Buang kode warna terminal dari pesan error."""
    return _ANSI.sub("", str(e)).strip()[-limit:]


def friendly_error(e, prefix):
    """Bersihkan kode warna terminal + terjemahkan error jaringan umum
    menjadi pesan yang bisa ditindaklanjuti user."""
    msg = _ANSI.sub("", str(e)).strip()
    low = msg.lower()
    if ("getaddrinfo failed" in low or "temporary failure in name resolution" in low
            or "name or service not known" in low or "nodename nor servname" in low):
        return ("Tidak bisa terhubung ke YouTube (DNS gagal). "
                "Periksa koneksi internet, coba buka youtube.com di browser, "
                "lalu klik Mulai Analisis lagi.")
    if "timed out" in low or "timeout" in low:
        return "Koneksi ke YouTube timeout. Periksa internet lalu coba lagi."
    if "429" in low or "too many requests" in low:
        return "YouTube membatasi request (terlalu sering). Tunggu 1-2 menit lalu coba lagi."
    if "private video" in low or "video unavailable" in low or "not available" in low:
        return "Video tidak tersedia / privat / sudah dihapus."
    if "page needs to be reloaded" in low or "needs to be reloaded" in low or "this helps protect our community" in low:
        return ("YouTube memblokir request sementara (pemeriksaan keamanan / bot-check). "
                "Solusi: (1) buka menu Pengaturan → perbarui file cookies.txt YouTube Anda lalu Simpan; "
                "atau (2) tunggu beberapa saat dan coba lagi, atau ganti jaringan internet Anda.")
    if "sign in to confirm" in low or "confirm you're not a bot" in low:
        return ("YouTube memblokir request ini (verifikasi bot) — cookies browser "
                "otomatis sudah dicoba. Solusi: (1) pastikan kamu login YouTube di "
                "Chrome/Edge/Firefox lalu coba lagi; (2) export manual via ekstensi "
                "'Get cookies.txt LOCALLY' → simpan sebagai cookies.txt di folder data/; "
                "atau (3) tunggu 10–30 menit lalu coba lagi.")
    if "dpapi" in low or "failed to decrypt" in low:
        stages = getattr(e, "stages", None)
        diag = (f" [dicoba: {' → '.join(stages)}]" if stages else "")
        return ("YouTube memblokir koneksi ini dari semua jalur otomatis "
                "(kemungkinan IP jaringanmu sedang dibatasi YouTube) dan cookies "
                "browser tidak bisa dibaca. Dua jalan yang pasti: (1) buka menu "
                "Pengaturan → tempel isi cookies.txt dari ekstensi "
                "'Get cookies.txt LOCALLY' → Simpan, lalu coba lagi; "
                "(2) ganti jaringan (tethering HP / restart router) lalu coba lagi. "
                f"{diag}")
    if "could not copy" in low and "cookie" in low:
        # yt-dlp#7271: file cookies terkunci (biasanya browser masih berjalan)
        return ("Tidak bisa menyalin file cookies browser — kemungkinan Chrome/Edge "
                "masih berjalan di background dan mengunci file-nya. Solusi: "
                "(1) tutup SEMUA jendela browser, buka Task Manager (Ctrl+Shift+Esc), "
                "akhiri semua proses 'Chrome'/'Edge' yang tersisa, lalu klik Analisis "
                "lagi; (2) atau export manual via ekstensi 'Get cookies.txt LOCALLY' "
                "→ simpan sebagai cookies.txt di folder data/.")
    return f"{prefix}: {msg[-300:]}"


def valid_video_url(url):
    url = (url or "").strip()
    if not url:
        return None, "Tempel link video dulu ya (YouTube, TikTok, atau Instagram)."
    if not pipeline.detect_platform(url):
        return None, "Masukkan link video yang valid (YouTube, TikTok, atau Instagram)."
    return url, None


valid_youtube_url = valid_video_url


def _segments_in_range(segments, s, e):
    out = []
    for seg in segments:
        ss, se, tx = seg[0], seg[1], seg[2]
        if se > s and ss < e:
            out.append((max(ss, s), min(se, e), tx))
    return out


def _build_manual_clip(proj, s, e):
    """Bangun objek clip sintetis untuk rentang manual [s, e] dari transkrip project/cache."""
    src_segs = proj["segments"] or pipeline.load_cached_captions(proj["video_id"]) or []
    segs = _segments_in_range(src_segs, s, e)
    text = " ".join(tx for _, _, tx in segs).strip()
    _, first_sent = analyzer.hook_first_sentence_score(text)
    clip = {
        "start": round(s, 1),
        "end": round(e, 1),
        "duration": round(e - s, 1),
        "score": 0,
        "category": analyzer.categorize(text) if text else "Story",
        "hook": first_sent or "Klip Manual",
        "first_sentence": first_sent or "Klip Manual",
        "text": text[:600],
        "reasons": ["Pilihan manual"],
        "manual": True,
    }
    clip["broll"] = analyzer.suggest_broll(clip)
    return clip


_WM_DIR = pipeline.DATA / "watermarks"
_WM_MAGIC = {
    b"\x89PNG\r\n\x1a\n": "png",
    b"\xff\xd8\xff": "jpg",
    b"GIF8": "gif",
}


def _save_watermark_image(data_url, vid):
    """Decode data URL base64 -> data/watermarks/. Return Path atau None."""
    try:
        _WM_DIR.mkdir(exist_ok=True)
        s = (data_url or "").strip()
        if "," in s and s.startswith("data:"):
            s = s.split(",", 1)[1]
        raw = base64.b64decode(s, validate=True)
        if len(raw) > 2 * 1024 * 1024 or len(raw) < 100:
            return None
        ext = next((e for magic, e in _WM_MAGIC.items()
                    if raw.startswith(magic)), None)
        if ext is None and raw.startswith(b"RIFF") and b"WEBP" in raw[:16]:
            ext = "webp"
        if ext is None:
            return None
        # bersihkan file watermark lama milik video ini
        for old in _WM_DIR.glob(f"{vid}_wm.*"):
            old.unlink(missing_ok=True)
        p = _WM_DIR / f"{vid}_wm.{ext}"
        p.write_bytes(raw)
        return p
    except Exception:
        return None


# ---------- analyze ----------

def _ai_fallback_note():
    """EVAL-10 #6: mode FULL dicoba tetapi AI gagal, jadi klip dinilai LITE. Kalimat untuk UI (tanpa rahasia)."""
    if config.ai_provider() == "gemini":
        ok, status = config.get_gemini_status()
        who, why = "Gemini", (f" ({status})" if (not ok and status) else "")
    else:
        who, why = "AI", ""
    return (f"{who} gagal menilai klip{why}, jadi klip dinilai mode cadangan (LITE), bukan {who}. "
            "Analisis ulang nanti untuk mencoba lagi.")


def do_analyze(jid, url):
    try:
        settings = config.get_settings()
        max_dur = float(settings.get("max_duration") or 0)

        setp(jid, 4, "Menyiapkan video...")
        info = pipeline.fetch_info(url)
        vid = info["id"]
        dur = info["duration"] or 0
        if dur <= 0:
            return fail(jid, "Durasi video tidak terbaca (mungkin live streaming).")
        if max_dur > 0 and dur > max_dur:
            return fail(jid, f"Video terlalu panjang (maks {max_dur/60:.0f} menit — bisa diubah atau set Tanpa Batas di Pengaturan).")

        setp(jid, 10, "Mengunduh audio...")
        wav = pipeline.download_audio(vid, url)
        if info.get("platform") in ("tiktok", "instagram"):
            setp(jid, 18, f"Menyiapkan preview video {info['platform'].title()}...")
            try:
                pipeline.download_video(vid, url, max_height=720)
            except Exception:
                pass

        setp(jid, 22, "Mengambil transkrip...")
        svc = stt.SpeechToTextService(
            whisper_enabled=bool(settings.get("whisper_fallback")))
        def tp(p):
            setp(jid, 22 + p * 0.28, "Mentranskrip audio...")
        try:
            segments, source = svc.get_transcript(vid, url, wav, dur, tp)
        except ValueError as e:
            return fail(jid, str(e))

        setp(jid, 55, "Menganalisis konten...")
        energy = pipeline.audio_energy(wav)
        heatmap = info.get("heatmap") or []
        clips = analyzer.find_clips(segments, energy, dur, heatmap=heatmap)
        if not clips:
            return fail(jid, "Tidak ditemukan momen yang cocok dijadikan clip.")
        for c in clips:
            c["broll"] = analyzer.suggest_broll(c)

        ai_mode = "lite"
        ai_provider = ""
        if segments and settings.get("ai_mode") == "full" and config.ai_configured():
            setp(jid, 78, "Gemini menilai momen viral terbaik...")
            try:
                reranked = ai.rerank_clips(clips)
                if reranked:
                    prov = config.ai_provider() or "gemini"
                    for i, c in enumerate(clips):
                        r = reranked.get(i)
                        if r:
                            analyzer.compute_viral_score(c, llm_score=r["score"], mode=prov)
                            c["category"] = r["category"]
                            if r.get("reason"):
                                c["viral_reason"] = r["reason"]
                                c["reasons"] = [r["reason"]] + [
                                    x for x in c["reasons"] if x != r["reason"]][:2]
                    clips.sort(key=lambda c: (-c["score"], c["start"]))
                    ai_mode = "full"
                    ai_provider = prov
            except Exception:
                logger.warning("Rerank AI gagal (analisis %s), fallback ke mode Lite", vid, exc_info=True)
            if ai_mode != "full":
                info["ai_note"] = _ai_fallback_note()

        setp(jid, 90, "Menyimpan project...")
        if source == "audio+heatmap" and svc.last_note:
            info["transcript_note"] = svc.last_note
        pid = db.save_project(vid, url, info, clips, segments, source)

        jobs[jid].update(
            status="done", stage="done", progress=100, message="Selesai",
            updated_at=time.time(),
            result={
                "project_id": pid,
                "info": info,
                "transcript_source": source,
                "transcript_note": info.get("transcript_note", ""),
                "ai_mode": ai_mode,
                "ai_provider": ai_provider,
                "ai_note": info.get("ai_note", ""),
                "clips": clips,
                "n_segments": len(segments),
            },
        )
    except Exception as e:
        fail(jid, friendly_error(e, "Analisis gagal"))


def do_analyze_upload(jid, vid, video_path: Path, title: str):
    """Pipeline analisis untuk video MP4/MOV yang diupload langsung oleh user."""
    try:
        settings = config.get_settings()
        max_dur = float(settings.get("max_duration") or 0)

        setp(jid, 6, "Memeriksa video upload...")
        meta = pipeline.probe_video(video_path)
        dur = float(meta["duration"] or 0)
        if dur <= 0:
            return fail(jid, "Durasi video tidak terbaca. Pastikan file MP4/MOV tidak rusak.")
        if max_dur > 0 and dur > max_dur:
            return fail(
                jid,
                f"Video terlalu panjang (maks {max_dur/60:.0f} menit — bisa diubah atau set Tanpa Batas di Pengaturan).",
            )

        setp(jid, 14, "Membuat thumbnail & mengekstrak audio...")
        thumb = pipeline.make_thumbnail(video_path, vid, dur)
        info = {
            "id": vid,
            "title": title or video_path.stem,
            "uploader": "Video Lokal",
            "duration": dur,
            "thumbnail": thumb,
            "webpage_url": "",
            "heatmap": [],
            "source": "upload",
        }
        wav = pipeline.extract_audio(video_path, vid) if meta.get("has_audio") else None

        setp(jid, 26, "Mengambil transkrip...")
        segments, source = [], "audio+heatmap"
        cached = pipeline.load_cached_captions(vid)
        if cached:
            segments, source = cached, "subtitle"
        elif wav and bool(settings.get("whisper_fallback")) and stt.WhisperProvider.available():
            def tp(p):
                setp(jid, 26 + p * 0.28, "Mentranskrip audio (Whisper)...")
            w_segs = stt.WhisperProvider().transcribe_full(wav, tp)
            if len(w_segs) >= 3:
                segments, source = w_segs, "whisper"

        setp(jid, 58, "Menganalisis konten...")
        energy = pipeline.audio_energy(wav) if wav else [(t, 100.0) for t in range(0, int(dur), 1)]
        clips = analyzer.find_clips(segments, energy, dur, heatmap=[])
        if not clips:
            return fail(jid, "Tidak ditemukan momen yang cocok dijadikan clip (video minimal 12 detik).")
        for c in clips:
            c["broll"] = analyzer.suggest_broll(c)

        ai_mode = "lite"
        ai_provider = ""
        if segments and settings.get("ai_mode") == "full" and config.ai_configured():
            setp(jid, 78, "Gemini menilai momen viral terbaik...")
            try:
                reranked = ai.rerank_clips(clips)
                if reranked:
                    prov = config.ai_provider() or "gemini"
                    for i, c in enumerate(clips):
                        r = reranked.get(i)
                        if r:
                            analyzer.compute_viral_score(c, llm_score=r["score"], mode=prov)
                            c["category"] = r["category"]
                            if r.get("reason"):
                                c["viral_reason"] = r["reason"]
                                c["reasons"] = [r["reason"]] + [
                                    x for x in c["reasons"] if x != r["reason"]][:2]
                    clips.sort(key=lambda c: (-c["score"], c["start"]))
                    ai_mode = "full"
                    ai_provider = prov
            except Exception:
                logger.warning("Rerank AI gagal (upload %s), fallback ke mode Lite", vid, exc_info=True)
            if ai_mode != "full":
                info["ai_note"] = _ai_fallback_note()

        setp(jid, 92, "Menyimpan project...")
        pid = db.save_project(vid, f"upload://{video_path.name}", info, clips, segments, source)

        jobs[jid].update(
            status="done", stage="done", progress=100, message="Selesai",
            updated_at=time.time(),
            result={
                "project_id": pid,
                "info": info,
                "transcript_source": source,
                "ai_mode": ai_mode,
                "ai_provider": ai_provider,
                "ai_note": info.get("ai_note", ""),
                "clips": clips,
                "n_segments": len(segments),
            },
        )
    except Exception as e:
        fail(jid, friendly_error(e, "Analisis video upload gagal"))


# ---------- render ----------

def _clip_default_title(clip: dict, video_title: str, start_sec: float, used_lower: set[str] | None = None) -> str:
    """Bangun judul unik & bermakna untuk render klip; jangan pernah pakai 'Clip' generik."""
    used = used_lower or set()
    mm_ss = f"{max(0, int(round(start_sec))) // 60:02d}:{max(0, int(round(start_sec))) % 60:02d}"
    cands = []
    for t in (clip.get("titles") or []):
        if t and str(t).strip():
            cands.append(str(t).strip()[:60])
    hook = analyzer.clean_title(clip.get("hook") or "", 58)
    if hook and hook.lower() not in {"klip manual", "momen tak terduga ini"}:
        cands.append(hook)
    v_short = (video_title or "Video").strip()[:40]
    cands.append(f"Momen {mm_ss} — {v_short}"[:64])

    for c in cands:
        if c.lower() not in used:
            return c
    return f"Momen {mm_ss} — {v_short}"[:64]


def _resolve_nle_overlays(tl_ovs):
    """Resolusi path overlay lokal (file_path atau file_id).
    AUDIT-F20: file_path dari klien hanya boleh menunjuk file gambar/video di dalam data/,
    supaya ffmpeg tidak bisa disuruh membaca file lokal sembarang ke dalam video."""
    allowed = ALLOWED_VIDEO_EXTS | ALLOWED_IMAGE_EXTS
    data_root = pipeline.DATA.resolve()
    resolved = []
    for ov in tl_ovs:
        fp = str(ov.get("file_path") or "").strip()
        if fp:
            rp = Path(fp).resolve()
            if not str(rp).startswith(str(data_root) + os.sep) or rp.suffix.lower() not in allowed:
                fp = ""
        if not fp and ov.get("file_id"):
            found_p = _find_upload_file(ov["file_id"], allowed)
            if found_p:
                fp = str(found_p)
        if fp and Path(fp).is_file():
            resolved.append({**ov, "file_path": fp})
    return resolved


def do_render(jid, req: RenderReq):
    try:
        settings = config.get_settings()
        proj = db.get_project(req.project_id)
        if not proj:
            return fail(jid, "Project tidak ditemukan.")
        clips = proj["clips"]
        dur_total = float(proj["duration"] or 0)
        if req.clip_index == -1:
            if req.start is None or req.end is None:
                return fail(jid, "Masukkan waktu mulai dan selesai untuk klip manual.")
            s = max(0.0, float(req.start))
            e = min(dur_total or float(req.end), float(req.end))
            clip = _build_manual_clip(proj, s, e)
            clip_tag = "manual"
        else:
            if not (0 <= req.clip_index < len(clips)):
                return fail(jid, "Clip tidak valid.")
            clip = clips[req.clip_index]
            s = float(clip["start"]) if req.start is None else max(0.0, float(req.start))
            e = float(clip["end"]) if req.end is None else min(dur_total or float(clip["end"]), float(req.end))
            clip_tag = f"clip{req.clip_index}"
        info = {"title": proj["title"], "uploader": proj["uploader"],
                "webpage_url": proj["url"]}

        vid = proj["video_id"]
        if not (e - s >= 1.0 and s < (dur_total or e + 1)):
            return fail(jid, "Rentang waktu tidak valid (minimal 1 detik, Mulai harus lebih kecil dari Selesai).")
        title = (req.title or "").strip() or _clip_default_title(clip, proj["title"], s)
        fmt = req.format if req.format in pipeline.FORMATS else "9:16"
        qual = req.video_quality or settings.get("video_quality") or "1080p"
        max_h = 1080 if str(qual) == "1080p" else 720

        is_upload = str(proj.get("url") or "").startswith("upload://")
        if is_upload:
            setp(jid, 6, "Menyiapkan video lokal...")
            mp4 = pipeline.find_local_video(vid)
            if not mp4:
                return fail(jid, "File video lokal tidak ditemukan (mungkin sudah dihapus lewat Cleanup).")
            src_offset = 0.0
        else:
            setp(jid, 6, f"Menyiapkan video ({max_h}p)...", stage="downloading")

            def _on_dl_prog(p, m):
                setp(jid, 6 + int(p * 0.14), m, stage="downloading")

            if dur_total > 180:
                mp4, src_offset = pipeline.download_video_range(
                    vid, proj["url"], s, e, max_height=max_h, progress_cb=_on_dl_prog)
            else:
                mp4 = pipeline.download_video(
                    vid, proj["url"], max_height=max_h, progress_cb=_on_dl_prog)
                src_offset = 0.0

        suffix = fmt.replace(":", "x")
        # Stem unik per render: MP4 + .srt + .ass milik render ini tidak pernah menimpa render lain (AUDIT-F04)
        out_stem = f"{vid}_{clip_tag}_{int(s)}s_{suffix}_{uuid.uuid4().hex[:6]}"
        tl_data = req.timeline or req.timeline_state
        tl_segs = (tl_data or {}).get("video_segments") or []
        tl_ovs = (tl_data or {}).get("overlays") or []
        tl_txts = (tl_data or {}).get("text_layers") or []
        is_nle = bool(tl_data and (len(tl_segs) > 1 or tl_ovs or tl_txts))

        if is_nle:
            # --- Jalur NLE Multi-Track Compositing ---
            norm_segs = []
            for sg in tl_segs or [{"start": s, "end": e}]:
                ss = max(0.0, float(sg.get("start") if sg.get("start") is not None else (sg.get("sourceStart") or 0)) - src_offset)
                ee = max(ss + 0.2, float(sg.get("end") if sg.get("end") is not None else (sg.get("sourceEnd") or (ss + 1.0))) - src_offset)
                norm_segs.append({"start": ss, "end": ee})

            resolved_ovs = _resolve_nle_overlays(tl_ovs)

            # Subtitle .ass disesuaikan terhadap segmen yang dipotong & digabung
            ass_path, srt_path = None, None
            if req.subtitle_enabled:
                if req.subtitle_offset_sec is not None:
                    offset_sec = max(-2.0, min(2.0, float(req.subtitle_offset_sec)))
                elif req.subtitle_offset_ms is not None:
                    offset_sec = max(-2000, min(2000, int(req.subtitle_offset_ms))) / 1000.0
                else:
                    saved_off = int(settings.get("subtitle_offset_ms") or 0)
                    offset_sec = (saved_off / 1000.0) if saved_off != 0 else -0.35
                hcolor = req.highlight_color if req.highlight_color in subtitles.HIGHLIGHT_COLORS else "yellow"
                preset = req.social_preset if req.social_preset in subtitles.SOCIAL_PRESETS else "shorts"
                src_segs = proj["segments"] or pipeline.load_cached_captions(vid) or []
                nle_words = []
                tl_cursor = 0.0
                for sg in norm_segs:
                    orig_s = sg["start"] + src_offset
                    orig_e = sg["end"] + src_offset
                    seg_w = subtitles.segments_to_words_in_range(src_segs, orig_s, orig_e)
                    for ws0, we0, wtxt in seg_w:
                        nle_words.append((tl_cursor + (ws0 - orig_s), tl_cursor + (we0 - orig_s), wtxt))
                    tl_cursor += (sg["end"] - sg["start"])
                if nle_words:
                    base = f"{out_stem}_nle"
                    ass_path = str(pipeline.DATA / f"{base}.ass")
                    subtitles.build(ass_path, style=req.subtitle_style,
                                    size=req.subtitle_size, position=req.subtitle_position,
                                    words=nle_words, clip_offset=0.0, offset_sec=offset_sec,
                                    highlight_color=hcolor, preset=preset)
                    srt_path = str(pipeline.DATA / f"{base}.srt")
                    subtitles.build_srt(srt_path, words=nle_words, clip_offset=0.0, offset_sec=offset_sec)

            split = req.split if req.split in ("left", "right", "podcast") else None
            do_music = req.music if req.music is not None else bool(settings.get("music"))
            out = pipeline.DATA / f"{out_stem}_nle.mp4"
            nle_res = pipeline.render_nle_timeline(
                video_path=mp4, out_path=out,
                video_segments=norm_segs, overlays=resolved_ovs, text_layers=tl_txts,
                format=fmt, crop_position=req.crop_position, ass_path=ass_path,
                smart_x=req.crop_x,  # EVAL-10 R1: titik crop manual juga berlaku di jalur NLE
                music=do_music, split=split, bg_blur=bool(req.bg_blur),
                watermark_text=req.watermark_text or None, watermark_pos=req.watermark_pos,
                progress_cb=lambda p, m: setp(jid, p, m, stage="rendering"),
            )
            desc = analyzer.make_description(title, clip, info, req.hashtags or None)
            db.save_render(req.project_id, req.clip_index, s, e, fmt, title, out.name)
            db.update_project_status(req.project_id, "completed")
            result = {
                "file": f"/api/download/{out.name}",
                "filename": out.name,
                "title": title,
                "description": desc,
                "duration": nle_res["duration"],
                "format": fmt,
                "start": s, "end": e,
                "nle_segments": len(norm_segs),
                "nle_overlays": len(resolved_ovs),
                "nle_texts": len(tl_txts),
            }
            if srt_path:
                result["srt"] = f"/api/download/{Path(srt_path).name}"
            if ass_path:
                result["ass"] = f"/api/download/{Path(ass_path).name}"
            jobs[jid].update(status="done", stage="done", progress=100, message="Selesai", updated_at=time.time(), result=result)
            return

        # s_vid/e_vid adalah posisi pada file mp4 yang diunduh (0-based jika download_video_range)
        s_vid = max(0.0, s - src_offset)
        e_vid = max(s_vid + 1.0, e - src_offset)
        suffix = fmt.replace(":", "x")

        # --- 1) Potong klip frame-accurate (PTS reset ke 0.00) + potong jeda hening ---
        do_silence = req.silence_cut if req.silence_cut is not None else bool(settings.get("silence_cut"))
        silences, work_src, ws, we = [], mp4, s_vid, e_vid
        did_cut = False
        temp_files = []
        try:
            if do_silence:
                setp(jid, 18, "Mendeteksi jeda hening...")
                found = pipeline.detect_silences(mp4, s_vid, e_vid)
                if found:
                    setp(jid, 24, f"Memotong {len(found)} jeda hening...")
                    # unik per job: render bersamaan klip yang sama tidak saling menimpa (AUDIT-F10)
                    cut = pipeline.DATA / f"{vid}_{clip_tag}_cut_{uuid.uuid4().hex[:6]}.mp4"
                    if pipeline.cut_silences(mp4, s_vid, e_vid, found, cut):
                        work_src = cut
                        temp_files.append(cut)
                        silences = found
                        we = ws + (e_vid - s_vid) - sum(se - ss for ss, se in silences)
                        did_cut = True

            if not did_cut:
                setp(jid, 22, "Memotong klip presisi (frame-accurate)...")
                trimmed = pipeline.DATA / f"{vid}_{clip_tag}_trim_{uuid.uuid4().hex[:6]}.mp4"
                pipeline.trim_clip_accurate(mp4, s_vid, e_vid, trimmed)
                work_src = trimmed
                temp_files.append(trimmed)

            # work_src kini dijamin mulai tepat pada 0.00 detik
            rs, re_ = 0.0, max(1.0, we - ws)

            # --- 2) Subtitle sinkron (transkripsi ulang audio klip yang SUDAH dipotong) ---
            ass_path, srt_path = None, None
            if req.subtitle_enabled:
                setp(jid, 32, "Menyiapkan audio & transkrip klip...")
                if req.subtitle_offset_sec is not None:
                    user_offset_sec = max(-2.0, min(2.0, float(req.subtitle_offset_sec)))
                elif req.subtitle_offset_ms is not None:
                    user_offset_sec = max(-2000, min(2000, int(req.subtitle_offset_ms))) / 1000.0
                else:
                    user_offset_sec = None
                # Hanya bila diaktifkan di Pengaturan; terpasangnya faster-whisper saja tidak cukup (AUDIT-F07)
                use_whisper = bool(settings.get("whisper_karaoke") or settings.get("whisper_fallback"))
                svc = stt.SpeechToTextService(whisper_enabled=use_whisper)
                words = None
                if svc.whisper_enabled:
                    setp(jid, 36, "Menyelaraskan timestamp kata (Whisper)...")
                    sub_vid = f"{vid}_{clip_tag}_sub_{uuid.uuid4().hex[:6]}"
                    clip_wav = pipeline.extract_audio(work_src, sub_vid)
                    temp_files.append(clip_wav)
                    words = svc.get_words_from_clip(clip_wav)

                hcolor = req.highlight_color if req.highlight_color in subtitles.HIGHLIGHT_COLORS else "yellow"
                preset = req.social_preset if req.social_preset in subtitles.SOCIAL_PRESETS else "shorts"
                base = out_stem
                if words:
                    # word timestamps berasal langsung dari audio klip final (offset 0.00 dtk)
                    offset_sec = user_offset_sec if user_offset_sec is not None else 0.0
                    ass_path = str(pipeline.DATA / f"{base}.ass")
                    subtitles.build(ass_path, style=req.subtitle_style,
                                    size=req.subtitle_size, position=req.subtitle_position,
                                    words=words, clip_offset=0.0, offset_sec=offset_sec,
                                    highlight_color=hcolor, preset=preset)
                    srt_path = str(pipeline.DATA / f"{base}.srt")
                    subtitles.build_srt(srt_path, words=words, clip_offset=0.0, offset_sec=offset_sec)
                else:
                    saved_off = int(settings.get("subtitle_offset_ms") or 0)
                    offset_sec = user_offset_sec if user_offset_sec is not None else (
                        (saved_off / 1000.0) if saved_off != 0 else -0.35
                    )
                    src_segs = proj["segments"] or pipeline.load_cached_captions(vid) or []
                    fb_words = subtitles.segments_to_words_in_range(src_segs, s, e)
                    if fb_words:
                        if silences:
                            fb_words = pipeline.shift_for_silences(fb_words, silences)
                        ass_path = str(pipeline.DATA / f"{base}.ass")
                        subtitles.build(ass_path, style=req.subtitle_style,
                                        size=req.subtitle_size, position=req.subtitle_position,
                                        words=fb_words, clip_offset=0.0, offset_sec=offset_sec,
                                        highlight_color=hcolor, preset=preset)
                        srt_path = str(pipeline.DATA / f"{base}.srt")
                        subtitles.build_srt(srt_path, words=fb_words, clip_offset=0.0, offset_sec=offset_sec)

            # --- 3) Smart crop wajah & pembicara aktif (atau titik crop manual dari UI) ---
            split = req.split if req.split in ("left", "right", "podcast") else None
            smart_x, smart_timeline, duo = None, None, False
            do_smart = req.smart_crop if req.smart_crop is not None else bool(settings.get("smart_crop"))
            if req.crop_x is not None:
                smart_x = float(req.crop_x)  # EVAL-10 R1: posisi manual menang dari Smart Crop
            elif do_smart and not (split and fmt == "9:16"):
                if pipeline.cv2_available():
                    setp(jid, 45, "Mendeteksi wajah & pembicara aktif...")
                    smart_timeline, duo = pipeline.face_track_timeline(work_src, rs, re_)
                    if smart_timeline:
                        xs = sorted(float(item[1]) for item in smart_timeline)
                        smart_x = xs[len(xs) // 2]
                else:
                    setp(jid, 45, "Smart crop dilewati (opencv belum diinstall)...")

            setp(jid, 60, f"Merender clip {fmt}...")
            out = pipeline.DATA / f"{out_stem}.mp4"
            do_music = req.music if req.music is not None else bool(settings.get("music"))
            # watermark gambar: decode base64 -> simpan di data/watermarks/
            wm_path = None
            if req.watermark_image_data:
                wm_path = _save_watermark_image(req.watermark_image_data, vid)
            pipeline.render_clip(work_src, rs, re_, out, format=fmt,
                                 crop_position=req.crop_position, ass_path=ass_path,
                                 smart_x=smart_x, smart_timeline=smart_timeline, music=do_music,
                                 split=split, bg_blur=bool(req.bg_blur),
                                 watermark_text=req.watermark_text or None,
                                 watermark_pos=req.watermark_pos,
                                 watermark_image=wm_path,
                                 progress_cb=lambda p: setp(jid, 60 + int(p * 0.38),
                                                            f"Merender clip {fmt}... {p}%"))
        finally:
            for tf in temp_files:
                try:
                    Path(tf).unlink(missing_ok=True)
                except Exception:
                    pass

        desc = analyzer.make_description(title, clip, info, req.hashtags or None)
        db.save_render(req.project_id, req.clip_index, s, e, fmt, title, out.name)
        db.update_project_status(req.project_id, "completed")

        result = {
            "file": f"/api/download/{out.name}",
            "filename": out.name,
            "title": title,
            "description": desc,
            "duration": round(we - ws, 1),
            "format": fmt,
            "start": s, "end": e,
            "smart_crop_applied": smart_x is not None and req.crop_x is None,
            # EVAL-10 R1: cara crop yang benar-benar dipakai, untuk UI penggeser crop
            "crop_mode": "manual" if req.crop_x is not None else ("smart" if smart_x is not None else "auto"),
            "crop_x": req.crop_x,
            "duo_detected": duo,
            "silences_cut": len(silences),
            "music": do_music,
        }
        if srt_path:
            result["srt"] = f"/api/download/{Path(srt_path).name}"
        if ass_path:
            result["ass"] = f"/api/download/{Path(ass_path).name}"
        jobs[jid].update(
            status="done", stage="done", progress=100, message="Selesai",
            updated_at=time.time(), result=result,
        )
    except Exception as e:
        # tampilkan EKOR error (penyebab asli); kepala-nya biasanya banner ffmpeg
        fail(jid, friendly_error(e, "Render gagal"))


class BatchRenderReq(BaseModel):
    format: str = "9:16"
    video_quality: str | None = None
    subtitle_enabled: bool = True
    subtitle_style: str = "pill"
    subtitle_size: str = "M"
    subtitle_position: str = "bottom"
    subtitle_offset_ms: int | None = None
    subtitle_offset_sec: float | None = None
    highlight_color: str = "blue"
    social_preset: str = "tiktok"
    smart_crop: bool | None = None
    silence_cut: bool | None = None
    music: bool | None = None


def do_render_top3(jid, project_id, req: BatchRenderReq):
    """Render Top 3 clip terbaik secara berurutan dalam satu batch job queue."""
    try:
        proj = db.get_project(project_id)
        if not proj:
            return fail(jid, "Project tidak ditemukan.")
        clips = proj["clips"] or []
        if not clips:
            return fail(jid, "Tidak ada clip untuk dirender.")

        # pilih Top 3 berdasar skor tertinggi
        ranked = sorted(enumerate(clips), key=lambda x: (-int(x[1].get("score") or 0), x[0]))[:3]
        items = []
        used_titles: set[str] = set()
        for rank, (cidx, c) in enumerate(ranked, 1):
            cnt = analyzer.lite_content(c, proj["title"])
            c_with_titles = {**c, "titles": cnt.get("titles") or c.get("titles") or []}
            title = _clip_default_title(c_with_titles, proj["title"], float(c["start"]), used_titles)
            if title.lower() in used_titles:
                mm_ss = f"{int(c['start']) // 60:02d}:{int(c['start']) % 60:02d}"
                title = f"Momen #{rank} ({mm_ss}) — {(proj['title'] or 'Video')[:34]}"
            used_titles.add(title.lower())
            items.append({
                "rank": rank,
                "clip_index": cidx,
                "score": c.get("score", 0),
                "start": c["start"],
                "end": c["end"],
                "title": title,
                "status": "queued",
                "progress": 0,
                "file": None,
                "srt": None,
                "ass": None,
                "error": None,
            })
        jobs[jid].update(items=items, updated_at=time.time())
        setp(jid, 3, f"Menyiapkan batch render Top {len(items)} clip...", stage="rendering")

        total = len(items)
        done_count = 0
        for idx, item in enumerate(items):
            item["status"] = "rendering"
            item["progress"] = 10
            base_pct = int(idx * 100 / total)
            setp(jid, max(5, base_pct), f"Merender Top {idx + 1}/{total}: {item['title'][:40]}...", stage="rendering")

            sub_jid = new_job("render")
            sub_req = RenderReq(
                project_id=project_id,
                clip_index=item["clip_index"],
                title=item["title"],
                start=item["start"],
                end=item["end"],
                format=req.format,
                video_quality=req.video_quality,
                subtitle_enabled=req.subtitle_enabled,
                subtitle_style=req.subtitle_style,
                subtitle_size=req.subtitle_size,
                subtitle_position=req.subtitle_position,
                subtitle_offset_ms=req.subtitle_offset_ms,
                highlight_color=req.highlight_color,
                social_preset=req.social_preset,
                smart_crop=req.smart_crop,
                silence_cut=req.silence_cut,
                music=req.music,
            )
            do_render(sub_jid, sub_req)
            sub_job = jobs.get(sub_jid) or {}
            if sub_job.get("status") == "done" and sub_job.get("result"):
                res = sub_job["result"]
                item.update(
                    status="done", progress=100,
                    file=res.get("file"), filename=res.get("filename"),
                    srt=res.get("srt"), ass=res.get("ass"),
                )
                done_count += 1
            else:
                item.update(status="failed", progress=100, error=sub_job.get("error") or "Gagal render")
            jobs[jid].update(
                progress=int((idx + 1) * 100 / total),
                items=items,
                updated_at=time.time(),
            )

        if done_count == 0:
            return fail(jid, "Semua clip pada batch Top 3 gagal dirender.")

        jobs[jid].update(
            status="done", stage="done", progress=100,
            message=f"Selesai merender {done_count}/{total} clip terbaik!",
            items=items,
            updated_at=time.time(),
            result={
                "project_id": project_id,
                "completed": done_count,
                "total": total,
                "items": items,
                "renders": db.list_renders(project_id),
            },
        )
    except Exception as e:
        fail(jid, friendly_error(e, "Batch render Top 3 gagal"))


# ---------- Mode Demo 1-Klik ----------

_DEMO_SRT = """1
00:00:00,400 --> 00:00:05,200
Rahasia kenapa 90 persen video podcast panjang sepi penonton saat dipotong jadi Shorts?

2
00:00:05,500 --> 00:00:11,500
Kesalahan pertama adalah langsung potong di tengah kalimat tanpa hook pembuka yang kuat.

3
00:00:11,800 --> 00:00:18,000
Penonton hanya butuh 3 detik pertama untuk memutuskan lanjut nonton atau langsung scroll!

4
00:00:18,500 --> 00:00:24,200
Ternyata kombinasi heatmap penonton, energi suara, dan skor AI bisa menaikkan akurasi momen viral.

5
00:00:25,000 --> 00:00:31,200
Pernah tidak kamu melihat subtitle karaoke kata per kata ala CapCut yang bikin mata betah nonton?

6
00:00:31,500 --> 00:00:38,400
Faktanya, 70 persen orang menonton TikTok dan Reels dalam kondisi suara kecil atau mute di awal!

7
00:00:38,800 --> 00:00:45,500
Jadi subtitle warna aktif yang rapi di zona aman sangat penting agar tidak tertutup tombol Like.

8
00:00:46,200 --> 00:00:52,500
Tips terakhir yang wajib dicoba: gunakan Smart Crop otomatis agar wajah pembicara selalu di tengah layar!

9
00:00:52,800 --> 00:00:59,400
Jangan biarkan kamera 9:16 malah memotong tembok kosong di antara dua narasumber podcast.

10
00:00:59,800 --> 00:01:06,500
Dengan ClipKu AI v3, cukup 1 klik Render Top 3 semua klip vertikal siap upload dalam hitungan detik.

11
00:01:06,800 --> 00:01:13,500
Semua diproses lokal di laptop atau Docker tanpa biaya langganan bulanan dan tanpa watermark paksa!
"""

_DEMO_HEATMAP = [
    {"start_time": 0.0, "end_time": 12.0, "value": 0.88},
    {"start_time": 12.0, "end_time": 24.0, "value": 0.62},
    {"start_time": 24.0, "end_time": 36.0, "value": 0.79},
    {"start_time": 36.0, "end_time": 46.0, "value": 0.45},
    {"start_time": 46.0, "end_time": 60.0, "value": 0.94},
    {"start_time": 60.0, "end_time": 74.0, "value": 0.72},
]


def _ensure_demo_assets():
    """Buat video contoh 74 detik + subtitle Indonesia sekali saja (cached di data/)."""
    vid = "up_demo_clipku"
    mp4 = pipeline.DATA / f"{vid}.mp4"
    srt = pipeline.DATA / f"{vid}.cap.id.srt"
    if not srt.exists():
        srt.write_text(_DEMO_SRT, encoding="utf-8")
    if not mp4.exists() or mp4.stat().st_size < 10000:
        pipeline.sh([
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "smptehdbars=size=1280x720:rate=24:duration=74",
            "-f", "lavfi", "-i",
            "aevalsrc=0.18*sin(2*PI*220*t)*(0.5+0.5*sin(2*PI*0.35*t)):s=16000:d=74",
            "-vf", "eq=brightness=-0.12:saturation=0.85,format=yuv420p",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "24",
            "-c:a", "aac", "-b:a", "96k", "-shortest", str(mp4),
        ])
    return vid, mp4


def do_analyze_demo(jid):
    try:
        setp(jid, 8, "Menyiapkan video demo ClipKu...", stage="queued")
        vid, mp4 = _ensure_demo_assets()
        settings = config.get_settings()
        meta = pipeline.probe_video(mp4)
        dur = float(meta["duration"] or 74.0)
        thumb = pipeline.make_thumbnail(mp4, vid, dur)
        info = {
            "id": vid,
            "title": "Demo Podcast AI — 3 Rahasia Bikin Shorts Viral (Contoh 1-Klik)",
            "uploader": "ClipKu AI Demo Studio",
            "duration": dur,
            "thumbnail": thumb,
            "webpage_url": "",
            "heatmap": _DEMO_HEATMAP,
            "source": "demo",
        }
        setp(jid, 24, "Mengekstrak audio & transkrip demo...", stage="transcribing")
        wav = pipeline.extract_audio(mp4, vid)
        segments = pipeline.load_cached_captions(vid) or []
        setp(jid, 55, "Menghitung skor viral 4 faktor...", stage="scoring")
        energy = pipeline.audio_energy(wav)
        clips = analyzer.find_clips(segments, energy, dur, max_clips=4, target=22.0, step=4.0, heatmap=_DEMO_HEATMAP)
        for c in clips:
            c["broll"] = analyzer.suggest_broll(c)

        ai_mode, ai_provider = "lite", ""
        if segments and settings.get("ai_mode") == "full" and config.ai_configured():
            setp(jid, 78, "Gemini menilai momen viral terbaik...", stage="scoring")
            try:
                reranked = ai.rerank_clips(clips)
                if reranked:
                    prov = config.ai_provider() or "gemini"
                    for i, c in enumerate(clips):
                        r = reranked.get(i)
                        if r:
                            analyzer.compute_viral_score(c, llm_score=r["score"], mode=prov)
                            c["category"] = r["category"]
                            if r.get("reason"):
                                c["viral_reason"] = r["reason"]
                                c["reasons"] = [r["reason"]] + [
                                    x for x in c["reasons"] if x != r["reason"]][:2]
                    clips.sort(key=lambda c: (-c["score"], c["start"]))
                    ai_mode, ai_provider = "full", prov
            except Exception:
                logger.warning("Rerank AI gagal (Mode Demo), fallback ke mode Lite", exc_info=True)
            if ai_mode != "full":
                info["ai_note"] = _ai_fallback_note()

        setp(jid, 92, "Menyimpan project demo...")
        pid = db.save_project(vid, f"upload://{mp4.name}", info, clips, segments, "demo-srt")
        jobs[jid].update(
            status="done", stage="done", progress=100, message="Selesai",
            updated_at=time.time(),
            result={
                "project_id": pid,
                "info": info,
                "transcript_source": "demo-srt",
                "ai_mode": ai_mode,
                "ai_provider": ai_provider,
                "ai_note": info.get("ai_note", ""),
                "clips": clips,
                "n_segments": len(segments),
            },
        )
    except Exception as e:
        fail(jid, friendly_error(e, "Mode demo gagal"))


# ---------- endpoints ----------

@app.post("/api/info")
def api_info(req: InfoReq):
    url, err = valid_youtube_url(req.url)
    if err:
        raise HTTPException(400, err)
    try:
        info = pipeline.fetch_info(url)
    except Exception as e:
        raise HTTPException(400, friendly_error(e, "Video tidak dapat diakses"))
    return {"info": info}


@app.post("/api/analyze")
def api_analyze(req: AnalyzeReq):
    url, err = valid_youtube_url(req.url)
    if err:
        raise HTTPException(400, err)
    jid = new_job("analyze")
    executor.submit(do_analyze, jid, url)
    return {"job_id": jid}


@app.post("/api/upload")
async def api_upload(
    file: UploadFile = File(...),
    subtitle: UploadFile | None = File(None),
    consent: bool = Form(False),  # AUDIT-F18: izin wajib dikirim eksplisit, bukan default
):
    """Upload file MP4/MOV milik sendiri (maks 2 GB) -> jalankan pipeline analisis."""
    if not consent:
        raise HTTPException(400, "Centang izin pemrosesan video dulu ya.")
    orig_name = Path(file.filename or "video.mp4").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTS:
        raise HTTPException(400, "Format tidak didukung. Upload file MP4 atau MOV.")

    vid = "up_" + uuid.uuid4().hex[:10]
    dst = pipeline.DATA / f"{vid}{ext}"
    total = 0
    try:
        with open(dst, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    out.close()
                    dst.unlink(missing_ok=True)
                    raise HTTPException(413, "Ukuran file melebihi batas maksimal 2 GB.")
                out.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        dst.unlink(missing_ok=True)
        raise HTTPException(400, f"Gagal menyimpan file upload: {clean_msg(e)}")
    finally:
        await file.close()

    if total < 1024:
        dst.unlink(missing_ok=True)
        raise HTTPException(400, "File video kosong atau terlalu kecil.")

    if subtitle and subtitle.filename:
        sub_ext = Path(subtitle.filename).suffix.lower()
        if sub_ext in ALLOWED_SUB_EXTS:
            sub_bytes = await subtitle.read(5 * 1024 * 1024)
            if sub_bytes:
                (pipeline.DATA / f"{vid}.cap.id{sub_ext}").write_bytes(sub_bytes)
        await subtitle.close()

    title = Path(orig_name).stem.replace("_", " ").replace("-", " ").strip() or "Video Upload"
    jid = new_job("upload")
    executor.submit(do_analyze_upload, jid, vid, dst, title)
    return {"job_id": jid}


@app.post("/api/content")
def api_content(req: ContentReq):
    proj = db.get_project(req.project_id)
    if not proj:
        raise HTTPException(404, "Project tidak ditemukan.")
    clips = proj["clips"]
    if req.clip_index == -1:
        if req.start is None or req.end is None or req.end <= req.start:
            raise HTTPException(400, "Rentang waktu klip manual tidak valid.")
        clip = _build_manual_clip(proj, float(req.start), float(req.end))
    else:
        if not (0 <= req.clip_index < len(clips)):
            raise HTTPException(400, "Clip tidak valid.")
        clip = clips[req.clip_index]
    settings = config.get_settings()
    if clip.get("text") and settings.get("ai_mode") == "full" and config.ai_configured():
        try:
            data = ai.generate_content(clip, proj["title"])
            if data:
                data["mode"] = "full"
                return data
        except Exception:
            logger.warning("Konten AI (judul/hook) gagal untuk project %s, fallback ke mode Lite",
                           req.project_id, exc_info=True)
    data = analyzer.lite_content(clip, proj["title"])
    data["mode"] = "lite"
    return data


@app.get("/api/projects/{pid}/excerpt")
def api_project_excerpt(pid: str, start: float, end: float):
    """Pratinjau transkrip & saran B-Roll untuk rentang klip manual [start, end]."""
    proj = db.get_project(pid)
    if not proj:
        raise HTTPException(404, "Project tidak ditemukan.")
    dur = float(proj["duration"] or 0)
    s = max(0.0, float(start))
    e = min(dur or float(end), float(end))
    if e - s < 1.0:
        raise HTTPException(400, "Rentang waktu minimal 1 detik.")
    return {"clip": _build_manual_clip(proj, s, e)}


@app.get("/api/projects/{pid}/media")
def api_project_media(pid: str):
    """Stream file video lokal (MP4/MOV) untuk preview player dengan dukungan HTTP Range seek."""
    proj = db.get_project(pid)
    if not proj:
        raise HTTPException(404, "Project tidak ditemukan.")
    p = pipeline.find_local_video(proj["video_id"])
    if not p:
        raise HTTPException(404, "Video lokal tidak tersedia.")
    media = "video/quicktime" if p.suffix.lower() == ".mov" else "video/mp4"
    return FileResponse(p, media_type=media, headers={"Accept-Ranges": "bytes"})


def _check_crop_x(req: RenderReq):
    """crop_x opsional, tapi kalau diisi wajib angka 0.0-1.0 (EVAL-10 R1)."""
    if req.crop_x is None:
        return
    if not math.isfinite(req.crop_x) or not 0.0 <= req.crop_x <= 1.0:
        raise HTTPException(400, "crop_x harus angka 0.0 (paling kiri) sampai 1.0 (paling kanan), "
                                 "atau dikosongkan supaya Smart Crop memilih otomatis.")


@app.post("/api/render")
def api_render(req: RenderReq):
    _check_crop_x(req)
    jid = new_job("render")
    executor.submit(do_render, jid, req)
    return {"job_id": jid}


@app.post("/api/render-nle")
def api_render_nle(req: RenderReq):
    _check_crop_x(req)
    jid = new_job("render_nle")
    executor.submit(do_render, jid, req)
    return {"job_id": jid}


def do_compilation(jid: str, req: CompilationReq):
    downloaded_temp_files: list[Path] = []
    try:
        items = req.items
        n = len(items)
        comp_title = (req.title or "").strip() or "Kompilasi Short"

        resolved_infos = []
        total_dur = 0.0
        for idx, it in enumerate(items):
            setp(jid, 4 + int((idx / n) * 20), f"Memeriksa klip {idx + 1}/{n}...", stage="downloading")
            info = pipeline.fetch_info(it.url)
            dur = float(info.get("duration") or 0)
            if dur <= 0:
                return fail(jid, f"Durasi klip #{idx + 1} tidak terbaca (mungkin live streaming).")
            if it.end is None and dur > 60.5:
                return fail(
                    jid,
                    f"Klip #{idx + 1} ({(info.get('title') or '')[:40]}) berdurasi {int(round(dur))} detik — maksimal 60 detik per klip Short.",
                )
            s = max(0.0, float(it.start or 0))
            e = min(dur, float(it.end)) if it.end is not None else dur
            clip_dur = e - s
            if clip_dur < 0.5:
                return fail(jid, f"Durasi klip #{idx + 1} terlalu pendek (minimal 0.5 detik).")
            if clip_dur > 60.5:
                return fail(jid, f"Klip #{idx + 1} berdurasi {int(round(clip_dur))} detik (maksimal 60 detik per klip).")
            total_dur += clip_dur
            resolved_infos.append((it, info, s, e))

        if total_dur > 600.5:
            return fail(jid, "Total durasi kompilasi melebihi batas 10 menit (600 detik).")

        dl_cache: dict[str, Path] = {}
        clip_specs: list[dict] = []
        for idx, (it, info, s, e) in enumerate(resolved_infos):
            vid = info["id"]
            url = info.get("webpage_url") or it.url
            if vid not in dl_cache:
                base_p = 25 + int((idx / n) * 40)
                span_p = max(1, int(40 / n))
                setp(jid, base_p, f"Mengunduh klip {idx + 1}/{n}...", stage="downloading")
                expected_720 = pipeline.DATA / f"{vid}_720p.mp4"
                existed_before = expected_720.exists()

                def _on_dl(p, m, bp=base_p, sp=span_p, i=idx):
                    setp(jid, bp + int(p * sp / 100), f"Klip {i + 1}/{n}: {m}", stage="downloading")

                mp4 = pipeline.download_video(vid, url, max_height=720, progress_cb=_on_dl)
                dl_cache[vid] = mp4
                if not existed_before and mp4 not in downloaded_temp_files:
                    downloaded_temp_files.append(mp4)
            clip_specs.append({"path": dl_cache[vid], "start": s, "end": e})

        ts_name = datetime.now().strftime("compilation_%Y%m%d_%H%M.mp4")
        out_path = pipeline.DATA / ts_name
        if out_path.exists():
            out_path = pipeline.DATA / datetime.now().strftime("compilation_%Y%m%d_%H%M%S.mp4")

        def _on_norm(done_idx, tot, msg):
            pct = 65 + int((done_idx / max(1, tot)) * 28)
            setp(jid, pct, msg, stage="rendering")

        pipeline.normalize_and_concat(clip_specs, out_path, progress_cb=_on_norm)

        setp(jid, 96, "Menyimpan riwayat kompilasi...", stage="rendering")
        meta = pipeline.probe_video(out_path)
        first_info = resolved_infos[0][1]
        proj_info = {
            "id": f"comp_{jid[:8]}",
            "title": comp_title,
            "uploader": f"Kompilasi {n} Short",
            "duration": float(meta.get("duration") or total_dur),
            "thumbnail": first_info.get("thumbnail") or "",
            "webpage_url": "",
            "heatmap": [],
        }
        pid = db.save_project(
            proj_info["id"], "compilation://", proj_info, [], [], "compilation",
            status="completed", project_type="compilation",
        )
        db.save_render(pid, 0, 0.0, proj_info["duration"], "9:16", comp_title, out_path.name)

        jobs[jid].update(
            status="done", stage="done", progress=100, message="Kompilasi selesai",
            updated_at=time.time(),
            result={
                "project_id": pid,
                "title": comp_title,
                "file": out_path.name,
                "download_url": f"/api/download/{out_path.name}",
                "duration": round(float(meta.get("duration") or total_dur), 2),
                "width": meta.get("width") or 1080,
                "height": meta.get("height") or 1920,
                "has_audio": bool(meta.get("has_audio")),
                "n_clips": n,
            },
        )
    except Exception as e:
        fail(jid, friendly_error(e, "Kompilasi gagal"))
    finally:
        for p in downloaded_temp_files:
            try:
                Path(p).unlink(missing_ok=True)
            except Exception:
                pass


@app.post("/api/search-shorts")
def api_search_shorts(req: SearchShortsReq):
    q = (req.q or "").strip()
    if not q:
        raise HTTPException(400, "Masukkan kata kunci pencarian dulu ya.")
    n = max(1, min(int(req.max_results or 12), 25))
    try:
        results = pipeline.search_shorts(q, max_results=n)
        return {"results": results}
    except Exception as e:
        raise HTTPException(502, friendly_error(e, "Pencarian gagal"))


@app.post("/api/compilation")
def api_compilation(req: CompilationReq):
    if not req.items:
        raise HTTPException(400, "Tambahkan minimal 1 klip Short terlebih dahulu.")
    if len(req.items) > 10:
        raise HTTPException(400, "Maksimal 10 klip per kompilasi.")
    for idx, it in enumerate(req.items, 1):
        u, err = valid_youtube_url(it.url)
        if err:
            raise HTTPException(400, f"Klip #{idx}: {err}")
        if not pipeline._video_id(u):
            raise HTTPException(400, f"Klip #{idx}: URL YouTube tidak valid (ID video tidak ditemukan).")
        if float(it.start or 0) < 0:
            raise HTTPException(400, f"Klip #{idx}: Waktu mulai tidak boleh negatif.")
        if it.end is not None:
            if float(it.end) <= float(it.start or 0):
                raise HTTPException(400, f"Klip #{idx}: Waktu selesai harus lebih besar dari waktu mulai.")
            if (float(it.end) - float(it.start or 0)) > 60.5:
                raise HTTPException(400, f"Klip #{idx}: Durasi trim maksimal 60 detik.")
    jid = new_job("compilation")
    executor.submit(do_compilation, jid, req)
    return {"job_id": jid}


def _find_upload_file(file_id: str, allowed_exts: set[str]) -> Path | None:
    fid = re.sub(r"[^A-Za-z0-9_-]", "", (file_id or "").strip())
    if not fid:
        return None
    for ext in allowed_exts:
        p = UPLOADS_DIR / f"{fid}{ext}"
        if p.exists() and p.is_file():
            return p
    return None


@app.post("/api/album/audio")
async def api_album_audio(file: UploadFile = File(...)):
    """Upload 1 file audio (MP3/WAV/FLAC) ke data/uploads/, probe durasi via ffprobe."""
    UPLOADS_DIR.mkdir(exist_ok=True)
    orig_name = Path(file.filename or "audio.mp3").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTS:
        await file.close()
        raise HTTPException(400, "Format audio tidak didukung. Upload file MP3, WAV, atau FLAC.")

    audio_id = "aud_" + uuid.uuid4().hex[:10]
    dst = UPLOADS_DIR / f"{audio_id}{ext}"
    total = 0
    try:
        with open(dst, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    out.close()
                    dst.unlink(missing_ok=True)
                    raise HTTPException(413, "Ukuran file audio melebihi batas maksimal 2 GB.")
                out.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        dst.unlink(missing_ok=True)
        raise HTTPException(400, f"Gagal menyimpan file audio: {clean_msg(e)}")
    finally:
        await file.close()

    if total < 256:
        dst.unlink(missing_ok=True)
        raise HTTPException(400, "File audio kosong atau rusak.")

    try:
        meta = pipeline.probe_audio(dst)
    except Exception as e:
        dst.unlink(missing_ok=True)
        raise HTTPException(400, f"File audio tidak valid: {clean_msg(e)}")

    dur = float(meta["duration"])
    if dur > 900.5:
        dst.unlink(missing_ok=True)
        raise HTTPException(400, f"Durasi lagu {int(round(dur/60))} menit — maksimal 15 menit per lagu.")

    title = Path(orig_name).stem.replace("_", " ").replace("-", " ").strip() or "Lagu"
    meta_path = UPLOADS_DIR / f"{audio_id}.json"
    meta_path.write_text(
        json.dumps({"audio_id": audio_id, "title": title, "filename": orig_name, "duration": round(dur, 3)}, ensure_ascii=False),
        encoding="utf-8",
    )
    return {"audio_id": audio_id, "title": title, "duration": round(dur, 3)}


@app.post("/api/album/visual")
async def api_album_visual(file: UploadFile = File(...)):
    """Upload visual untuk Album Mode: video loop (MP4/MOV <= 60 dtk) atau gambar cover (JPG/PNG/WEBP)."""
    UPLOADS_DIR.mkdir(exist_ok=True)
    orig_name = Path(file.filename or "visual").name
    ext = Path(orig_name).suffix.lower()
    if ext in ALLOWED_VIDEO_EXTS:
        vtype = "video"
    elif ext in ALLOWED_IMAGE_EXTS:
        vtype = "image"
    else:
        await file.close()
        raise HTTPException(400, "Format visual tidak didukung. Gunakan MP4/MOV (video) atau JPG/PNG/WEBP (gambar).")

    file_id = "vis_" + uuid.uuid4().hex[:10]
    dst = UPLOADS_DIR / f"{file_id}{ext}"
    total = 0
    try:
        with open(dst, "wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    out.close()
                    dst.unlink(missing_ok=True)
                    raise HTTPException(413, "Ukuran file visual melebihi batas maksimal 2 GB.")
                out.write(chunk)
    except HTTPException:
        raise
    except Exception as e:
        dst.unlink(missing_ok=True)
        raise HTTPException(400, f"Gagal menyimpan file visual: {clean_msg(e)}")
    finally:
        await file.close()

    if total < 256:
        dst.unlink(missing_ok=True)
        raise HTTPException(400, "File visual kosong atau rusak.")

    dur = 0.0
    if vtype == "video":
        try:
            meta = pipeline.probe_video(dst)
            dur = float(meta.get("duration") or 0)
        except Exception as e:
            dst.unlink(missing_ok=True)
            raise HTTPException(400, f"File video tidak valid: {clean_msg(e)}")
        if dur <= 0:
            dst.unlink(missing_ok=True)
            raise HTTPException(400, "Durasi video tidak terbaca.")
        if dur > 60.5:
            dst.unlink(missing_ok=True)
            raise HTTPException(400, f"Durasi video loop {int(round(dur))} detik — maksimal 60 detik.")

    return {"file_id": file_id, "type": vtype, "duration": round(dur, 2), "filename": orig_name}


def _resolve_audio_title(audio_id: str, req_title: str | None, p: Path, idx: int) -> str:
    t = (req_title or "").strip()
    if t and not t.startswith("aud_"):
        return t
    meta_path = UPLOADS_DIR / f"{re.sub(r'[^A-Za-z0-9_-]', '', audio_id)}.json"
    if meta_path.exists():
        try:
            m = json.loads(meta_path.read_text(encoding="utf-8"))
            mt = (m.get("title") or "").strip()
            if mt:
                return mt
            fn = (m.get("filename") or "").strip()
            if fn:
                return Path(fn).stem.replace("_", " ").replace("-", " ").strip() or f"Lagu {idx}"
        except Exception:
            pass
    if p.stem and not p.stem.startswith("aud_"):
        return p.stem
    return f"Lagu {idx}"


def do_album(jid: str, req: AlbumReq):
    temp_yt_files: list[Path] = []
    try:
        vtype = (req.visual.type or "").strip().lower()
        album_title = (req.title or "").strip() or "Album Musik"
        fmt = "9:16" if req.format == "9:16" else "16:9"

        # 1) Siapkan lagu-lagu dari data/uploads/
        track_specs = []
        total_dur = 0.0
        for idx, tr in enumerate(req.tracks, 1):
            p = _find_upload_file(tr.audio_id, ALLOWED_AUDIO_EXTS)
            if not p:
                return fail(jid, f"File lagu #{idx} tidak ditemukan. Upload ulang lagu tersebut.")
            meta = pipeline.probe_audio(p)
            d = float(meta["duration"])
            if d > 900.5:
                return fail(jid, f"Lagu #{idx} melebihi batas 15 menit.")
            total_dur += d
            resolved_title = _resolve_audio_title(tr.audio_id, tr.title, p, idx)
            track_specs.append({"path": p, "title": resolved_title})

        if total_dur <= 0 or total_dur > 5400.5:
            return fail(jid, "Total durasi album harus antara 1 detik hingga 90 menit.")

        # 2) Siapkan visual (upload lokal atau YouTube)
        if vtype == "youtube":
            setp(jid, 6, "Memeriksa video YouTube...", stage="downloading")
            info = pipeline.fetch_info(req.visual.url)
            vdur = float(info.get("duration") or 0)
            if vdur <= 0:
                return fail(jid, "Durasi video YouTube tidak terbaca (mungkin live streaming).")
            if vdur > 60.5:
                return fail(jid, f"Video YouTube berdurasi {int(round(vdur))} detik — maksimal 60 detik untuk loop.")
            vid = info["id"]
            expected_720 = pipeline.DATA / f"{vid}_720p.mp4"
            existed_before = expected_720.exists()

            def _on_dl(p, m):
                setp(jid, 6 + int(p * 0.14), m, stage="downloading")

            vis_path = pipeline.download_video(vid, info.get("webpage_url") or req.visual.url, max_height=720, progress_cb=_on_dl)
            if not existed_before:
                temp_yt_files.append(vis_path)
            render_vtype = "video"
        elif vtype == "video":
            vis_path = _find_upload_file(req.visual.file_id or "", ALLOWED_VIDEO_EXTS)
            if not vis_path:
                return fail(jid, "File video loop tidak ditemukan. Upload ulang video.")
            vmeta = pipeline.probe_video(vis_path)
            if float(vmeta.get("duration") or 0) > 60.5:
                return fail(jid, "Durasi video loop maksimal 60 detik.")
            render_vtype = "video"
        elif vtype == "image":
            vis_path = _find_upload_file(req.visual.file_id or "", ALLOWED_IMAGE_EXTS)
            if not vis_path:
                return fail(jid, "File gambar cover tidak ditemukan. Upload ulang gambar.")
            render_vtype = "image"
        else:
            return fail(jid, "Tipe visual tidak valid.")

        ts_name = datetime.now().strftime("album_%Y%m%d_%H%M.mp4")
        out_path = pipeline.DATA / ts_name
        if out_path.exists():
            out_path = pipeline.DATA / datetime.now().strftime("album_%Y%m%d_%H%M%S.mp4")

        def _on_prog(p, msg):
            setp(jid, p, msg, stage="rendering")

        res = pipeline.render_album(
            visual_path=vis_path,
            visual_type=render_vtype,
            tracks=track_specs,
            out_path=out_path,
            album_title=album_title,
            fmt=fmt,
            crossfade=2.0 if req.crossfade else 0.0,
            show_titles=bool(req.show_titles),
            progress_cb=_on_prog,
        )

        setp(jid, 97, "Menyimpan riwayat album...", stage="rendering")
        proj_info = {
            "id": f"alb_{jid[:8]}",
            "title": album_title,
            "uploader": f"Album {len(track_specs)} Lagu ({fmt})",
            "duration": float(res["duration"]),
            "thumbnail": "",
            "webpage_url": "",
            "heatmap": [],
        }
        pid = db.save_project(
            proj_info["id"], "album://", proj_info, [], [], "album",
            status="completed", project_type="album",
        )
        db.save_render(pid, 0, 0.0, proj_info["duration"], fmt, album_title, res["file"])

        jobs[jid].update(
            status="done", stage="done", progress=100, message="Video album selesai",
            updated_at=time.time(),
            result={
                "project_id": pid,
                "title": album_title,
                "format": fmt,
                "file": res["file"],
                "tracklist_file": res["tracklist_file"],
                "download_url": f"/api/download/{res['file']}",
                "tracklist_url": f"/api/download/{res['tracklist_file']}",
                "duration": round(float(res["duration"]), 2),
                "width": res["width"],
                "height": res["height"],
                "n_tracks": len(track_specs),
                "track_starts": res["track_starts"],
            },
        )
    except Exception as e:
        fail(jid, friendly_error(e, "Render album gagal"))
    finally:
        for p in temp_yt_files:
            try:
                Path(p).unlink(missing_ok=True)
            except Exception:
                pass


@app.post("/api/album")
def api_album(req: AlbumReq):
    if not req.tracks:
        raise HTTPException(400, "Tambahkan minimal 1 lagu terlebih dahulu.")
    if len(req.tracks) > 10:
        raise HTTPException(400, "Maksimal 10 lagu per album.")
    if req.format not in ("16:9", "9:16"):
        raise HTTPException(400, "Format video harus 16:9 atau 9:16.")
    vtype = (req.visual.type or "").strip().lower()
    if vtype not in ("video", "image", "youtube"):
        raise HTTPException(400, "Tipe visual harus video, image, atau youtube.")
    if vtype == "youtube":
        u, err = valid_youtube_url(req.visual.url or "")
        if err:
            raise HTTPException(400, err)
        if not pipeline._video_id(u):
            raise HTTPException(400, "Link YouTube visual tidak valid.")
    else:
        allowed = ALLOWED_VIDEO_EXTS if vtype == "video" else ALLOWED_IMAGE_EXTS
        if not _find_upload_file(req.visual.file_id or "", allowed):
            raise HTTPException(400, "Upload visual (video atau gambar cover) terlebih dahulu.")

    total_est = 0.0
    for idx, tr in enumerate(req.tracks, 1):
        p = _find_upload_file(tr.audio_id, ALLOWED_AUDIO_EXTS)
        if not p:
            raise HTTPException(400, f"Lagu #{idx} tidak ditemukan di server.")
        d = float(pipeline.probe_audio(p)["duration"])
        if d > 900.5:
            raise HTTPException(400, f"Lagu #{idx} melebihi batas maksimal 15 menit.")
        total_est += d
    if total_est > 5400.5:
        raise HTTPException(400, "Total durasi album melebihi batas maksimal 90 menit.")

    jid = new_job("album")
    executor.submit(do_album, jid, req)
    return {"job_id": jid}


@app.get("/api/trending")
def api_trending_get(country: str = "ID", category: str = "all", refresh: bool = False):
    try:
        return trending.get_trending(country=country, category=category, refresh=refresh)
    except Exception as e:
        raise HTTPException(502, friendly_error(e, "Gagal memuat topik trending"))


@app.post("/api/trending")
def api_trending_post(req: TrendingReq):
    try:
        return trending.get_trending(country=req.country, category=req.category, refresh=req.refresh)
    except Exception as e:
        raise HTTPException(502, friendly_error(e, "Gagal memuat topik trending"))


class PreviewStreamReq(BaseModel):
    url: str


@app.post("/api/trending/preview-stream")
def api_trending_preview_stream(req: PreviewStreamReq):
    try:
        return trending.resolve_preview_stream(req.url)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(502, friendly_error(e, "Gagal memuat preview video"))


@app.get("/api/trending/threads")
def api_trending_threads_get(q: str = ""):
    if not (q or "").strip():
        raise HTTPException(400, "Masukkan kata kunci topik dulu ya.")
    return trending.search_threads_bahan(q)


@app.post("/api/trending/threads")
def api_trending_threads_post(req: ThreadsReq):
    if not (req.q or "").strip():
        raise HTTPException(400, "Masukkan kata kunci topik dulu ya.")
    return trending.search_threads_bahan(req.q)


@app.post("/api/trending/generate-ig")
def api_trending_generate_ig(req: GenerateIGReq):
    topic = (req.topic or "").strip()
    if not topic:
        raise HTTPException(400, "Topik tidak boleh kosong.")
    return trending.generate_ig_content(topic=topic, category=req.category, articles=req.articles)


@app.post("/api/trending/footage")
def api_trending_footage(req: FootageReq):
    q = (req.q or "").strip()
    if not q:
        raise HTTPException(400, "Masukkan kata kunci pencarian footage dulu ya.")
    return trending.search_footage(q, orientation=req.orientation)


@app.post("/api/trending/extract-facts")
def api_trending_extract_facts(req: ExtractFactsReq):
    if not (req.url or "").strip() and not (req.title or "").strip():
        raise HTTPException(400, "URL atau judul artikel diperlukan.")
    if (req.url or "").strip():
        err = pipeline.public_url_error(req.url)
        if err:
            raise HTTPException(400, err)
    return trending.extract_article_facts(
        url=req.url,
        fallback_title=req.title,
        fallback_media=req.media,
        fallback_date=req.date,
    )


@app.post("/api/trending/screenshot")
async def api_trending_screenshot(
    file: UploadFile = File(...),
    source_label: str = Form(""),
):
    """Upload screenshot lokal dari HP/komputer + Label Sumber wajib."""
    lbl = (source_label or "").strip()
    if not lbl:
        await file.close()
        raise HTTPException(400, "Label sumber wajib diisi (mis. Sumber: Kompas, 6 Des 2026).")
    UPLOADS_DIR.mkdir(exist_ok=True)
    orig = Path(file.filename or "screenshot.png").name
    ext = Path(orig).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        await file.close()
        raise HTTPException(400, "Format screenshot tidak didukung. Gunakan JPG, PNG, atau WEBP.")
    fid = "scr_" + uuid.uuid4().hex[:10]
    dst = UPLOADS_DIR / f"{fid}{ext}"
    data = await file.read(20 * 1024 * 1024)
    await file.close()
    if len(data) < 100:
        raise HTTPException(400, "File screenshot kosong atau rusak.")
    dst.write_bytes(data)
    return {"file_id": fid, "source_label": lbl, "filename": orig}


def do_fact_video(jid: str, req: FactVideoReq):
    try:
        vtitle = (req.title or "").strip() or "Video Fakta"
        seg_specs = []
        for idx, s in enumerate(req.segments, 1):
            scr_path = None
            if s.screenshot_file_id:
                scr_path = _find_upload_file(s.screenshot_file_id, ALLOWED_IMAGE_EXTS)
                if not scr_path:
                    return fail(jid, f"Screenshot segmen #{idx} tidak ditemukan.")
            seg_specs.append({
                "type": s.type,
                "text": (s.text or "").strip(),
                "source_label": (s.source_label or "").strip() or "Sumber: Media Publik",
                "duration": float(s.duration or 5.0),
                "og_image_url": (s.og_image_url or "").strip(),
                "screenshot_path": str(scr_path) if scr_path else "",
                "footage_url": (s.footage_url or "").strip(),
                "footage_type": (s.footage_type or "image").strip(),
                "source_platform": (s.source_platform or "").strip(),
                "license_label": (s.license_label or "").strip(),
            })

        ts_name = datetime.now().strftime("fact_%Y%m%d_%H%M.mp4")
        out_path = pipeline.DATA / ts_name
        if out_path.exists():
            out_path = pipeline.DATA / datetime.now().strftime("fact_%Y%m%d_%H%M%S.mp4")

        def _on_prog(p, msg):
            setp(jid, p, msg, stage="rendering")

        res = pipeline.render_fact_video(seg_specs, out_path, title=vtitle, progress_cb=_on_prog)
        setp(jid, 97, "Menyimpan riwayat Video Fakta...", stage="rendering")
        proj_info = {
            "id": f"fact_{jid[:8]}",
            "title": vtitle,
            "uploader": f"Video Fakta ({res['n_segments']} segmen)",
            "duration": float(res["duration"]),
            "thumbnail": "",
            "webpage_url": "",
            "heatmap": [],
        }
        pid = db.save_project(
            proj_info["id"], "fact://", proj_info, [], [], "fact_video",
            status="completed", project_type="fact_video",
        )
        db.save_render(pid, 0, 0.0, proj_info["duration"], "9:16", vtitle, res["file"])
        jobs[jid].update(
            status="done", stage="done", progress=100, message="Video Fakta selesai",
            updated_at=time.time(),
            result={
                "project_id": pid,
                "title": vtitle,
                "file": res["file"],
                "download_url": f"/api/download/{res['file']}",
                "duration": res["duration"],
                "width": res["width"],
                "height": res["height"],
                "n_segments": res["n_segments"],
            },
        )
    except Exception as e:
        fail(jid, friendly_error(e, "Render Video Fakta gagal"))


@app.post("/api/trending/render-video")
def api_trending_render_video(req: FactVideoReq):
    if not req.segments:
        raise HTTPException(400, "Tambahkan minimal 1 segmen fakta atau headline.")
    if len(req.segments) > 8:
        raise HTTPException(400, "Maksimal 8 segmen per Video Fakta.")
    for idx, s in enumerate(req.segments, 1):
        if not (s.source_label or "").strip():
            raise HTTPException(400, f"Segmen #{idx}: Label sumber wajib diisi (mis. Sumber: Kompas, 6 Des 2026).")
        if not (s.text or "").strip() and not s.screenshot_file_id:
            raise HTTPException(400, f"Segmen #{idx}: Isi teks fakta/headline atau upload screenshot.")
    jid = new_job("fact_video")
    executor.submit(do_fact_video, jid, req)
    return {"job_id": jid}


@app.get("/api/jobs/{jid}")
def api_job(jid: str):
    job = jobs.get(jid)
    if not job:
        raise HTTPException(404, JOB_GONE_MSG)
    return job


@app.get("/api/jobs/{jid}/events")
async def api_job_events(jid: str):
    """Server-Sent Events (SSE) untuk progress live job:
    queued -> transcribing -> scoring -> rendering -> done / failed."""
    if jid not in jobs:
        raise HTTPException(404, JOB_GONE_MSG)

    async def gen():
        last_sig = None
        idle_ticks = 0
        while True:
            job = jobs.get(jid)
            if not job:
                break
            payload = {
                "id": job["id"],
                "type": job["type"],
                "status": job["status"],
                "stage": job.get("stage") or job["status"],
                "progress": job.get("progress", 0),
                "message": job.get("message", ""),
                "items": job.get("items") or [],
                "result": job.get("result") if job["status"] == "done" else None,
                "error": job.get("error"),
            }
            sig = (payload["status"], payload["stage"], payload["progress"],
                   payload["message"], len([x for x in payload["items"] if x.get("status") == "done"]),
                   job.get("updated_at"))
            if sig != last_sig:
                last_sig = sig
                idle_ticks = 0
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            else:
                idle_ticks += 1
                if idle_ticks >= 30:  # heartbeat ~15 dtk
                    idle_ticks = 0
                    yield ": keep-alive\n\n"
            if job["status"] in ("done", "error"):
                break
            await asyncio.sleep(0.45)

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/jobs/{job_id}/render-top3")
def api_render_top3(job_id: str, req: BatchRenderReq | None = None):
    """Render 3 clip terbaik sekaligus dalam background job queue.
    Menerima job_id hasil analisis/upload ATAU project_id langsung."""
    project_id = None
    job = jobs.get(job_id)
    if job and isinstance(job.get("result"), dict):
        project_id = job["result"].get("project_id")
    if not project_id and db.get_project(job_id):
        project_id = job_id
    if not project_id:
        raise HTTPException(404, "Project/Job tidak ditemukan.")
    batch_jid = new_job("render_top3")
    executor.submit(do_render_top3, batch_jid, project_id, req or BatchRenderReq())
    return {"job_id": batch_jid, "project_id": project_id}


@app.post("/api/demo")
def api_demo():
    """Jalankan Mode Demo 1-Klik dengan video contoh lokal (tanpa YouTube)."""
    jid = new_job("demo")
    executor.submit(do_analyze_demo, jid)
    return {"job_id": jid}


@app.get("/api/eval")
def api_eval():
    """Ringkasan hasil evaluasi (dibaca langsung dari data/eval.json, tanpa hitung ulang)."""
    eval_path = pipeline.DATA / "eval.json"
    if not eval_path.exists():
        return {"available": False, "message": "Belum ada data/eval.json. Jalankan eval/run_eval.py."}
    try:
        data = json.loads(eval_path.read_text(encoding="utf-8"))
        data["available"] = True
        return data
    except Exception:
        raise HTTPException(500, "Format data/eval.json tidak valid.")


@app.delete("/api/renders/{rid}")
def api_delete_render(rid: str):
    """Hapus satu riwayat render + file outputnya dari folder data/."""
    row = db.get_render(rid)
    if not row:
        raise HTTPException(404, "Render tidak ditemukan.")
    db.delete_render(rid)
    fname = Path(row.get("file") or "").name
    # Riwayat lama bisa berbagi satu file (nama deterministik sebelum AUDIT-F04):
    # file hanya dihapus bila tidak ada entri render lain yang masih memakainya.
    if fname and fname not in db.list_active_refs()[1]:
        stem = Path(fname).stem
        for n in (fname, f"{stem}.srt", f"{stem}.ass", f"{stem}_tracklist.txt"):
            _safe_unlink_in_data(pipeline.DATA / n)
    return {"ok": True}


# Subtitle render LAMA (sebelum AUDIT-F04): {vid}_{clipN|manual}_{9x16|1x1|16x9}[_nle].{srt|ass}.
# Render baru menamai subtitle sama dengan stem MP4-nya ({stem}.srt / {stem}.ass).
_RENDER_SUB_RE = re.compile(r"^(?P<vid>.+)_(?:clip\d+|manual)_(?:9x16|1x1|16x9)(?:_nle)?\.(?:srt|ass)$")


def _is_render_output(name: str) -> bool:
    """True hanya untuk file hasil yang sah (terdaftar di SQLite), bukan sembarang file di data/
    seperti settings.json, cookies.txt, clipku.db, wav, atau unduhan sumber (AUDIT-F01)."""
    vids, render_files, thumbs = db.list_active_refs()
    if name in render_files:
        return True
    if name.endswith("_tracklist.txt"):
        return name[: -len("_tracklist.txt")] + ".mp4" in render_files
    if Path(name).suffix in (".srt", ".ass") and Path(name).stem + ".mp4" in render_files:
        return True
    if f"/api/download/{name}" in thumbs:
        return True
    m = _RENDER_SUB_RE.match(name)
    return bool(m and m.group("vid") in vids)


@app.get("/api/download/{name}")
def api_download(name: str):
    data_root = pipeline.DATA.resolve()
    p = (pipeline.DATA / name).resolve()
    if p.parent != data_root or not _is_render_output(name) or not p.is_file():
        raise HTTPException(404, "File tidak ditemukan.")
    media = {
        "mp4": "video/mp4", "mov": "video/quicktime",
        "srt": "text/plain; charset=utf-8", "ass": "text/plain; charset=utf-8",
        "txt": "text/plain; charset=utf-8", "wav": "audio/wav",
        "jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp",
    }.get(p.suffix.lstrip(".").lower(), "application/octet-stream")
    return FileResponse(p, filename=name, media_type=media)


@app.get("/api/projects")
def api_projects():
    return {"projects": db.list_projects()}


@app.get("/api/projects/{pid}")
def api_project(pid: str):
    proj = db.get_project(pid)
    if not proj:
        raise HTTPException(404, "Project tidak ditemukan.")
    info = proj["info"] if isinstance(proj.get("info"), dict) else {}
    # EVAL-10 #6: mode = cara klip project ini benar-benar dinilai (score_breakdown.mode),
    # bukan Pengaturan saat ini. Project yang turun ke LITE karena Gemini gagal tidak boleh tampil "full".
    used = sorted({(c.get("score_breakdown") or {}).get("mode") for c in (proj["clips"] or [])} - {None, "lite"})
    return {
        "project_id": pid,
        "project_type": proj.get("project_type") or "analysis",
        "info": proj["info"],
        "transcript_source": proj["transcript_source"],
        "transcript_note": info.get("transcript_note", ""),
        "ai_mode": "full" if used else "lite",
        "ai_provider": used[0] if used else "",
        "ai_note": info.get("ai_note", ""),
        "clips": proj["clips"],
        "renders": db.list_renders(pid),
    }


def _safe_unlink_in_data(path: Path) -> int:
    """Hapus file hanya jika berada di dalam pipeline.DATA (anti path-traversal). Return bytes freed."""
    try:
        data_root = pipeline.DATA.resolve()
        rp = path.resolve()
        if not str(rp).startswith(str(data_root) + os.sep) and rp != data_root:
            return 0
        if rp.is_file():
            sz = rp.stat().st_size
            rp.unlink(missing_ok=True)
            return sz
    except Exception:
        pass
    return 0


def _extract_download_name(url_or_path: str | None) -> str:
    s = (url_or_path or "").strip()
    if "/api/download/" in s:
        return Path(s.split("/api/download/", 1)[1].split("?", 1)[0]).name
    return ""


@app.delete("/api/projects/{pid}")
def api_delete_project(pid: str):
    info = db.delete_project(pid)
    if not info:
        raise HTTPException(404, "Project tidak ditemukan.")

    deleted = 0
    still_used = db.list_active_refs()[1]  # file render lama yang juga dipakai project lain (AUDIT-F04)
    for rf in info.get("render_files") or []:
        if Path(rf).name in still_used:
            continue
        p = pipeline.DATA / Path(rf).name
        if _safe_unlink_in_data(p):
            deleted += 1
        stem = p.stem
        for sub_ext in (".srt", ".ass", "_tracklist.txt"):
            if _safe_unlink_in_data(pipeline.DATA / f"{stem}{sub_ext}"):
                deleted += 1

    tname = _extract_download_name(info.get("thumbnail"))
    if tname and not info.get("vid_still_used"):
        if _safe_unlink_in_data(pipeline.DATA / tname):
            deleted += 1

    vid = info.get("video_id") or ""
    if vid and not info.get("vid_still_used"):
        for cand in pipeline.DATA.glob(f"{vid}*"):
            if cand.is_file() and _safe_unlink_in_data(cand):
                deleted += 1

    return {"ok": True, "deleted_files": deleted}


@app.get("/api/settings")
def api_settings():
    s = config.service_status()
    s["version"] = VERSION
    return s


@app.post("/api/settings")
def api_update_settings(req: SettingsReq):
    try:
        saved = dict(config.save_settings(req.patch))
        saved["youtube_api_key"] = ""
        return {
            "settings": saved,
            "youtube_api_configured": config.youtube_api_configured(),
            "youtube_trend_source": "YouTube API v3 (Resmi)" if config.youtube_api_configured() else "Fallback yt-dlp",
        }
    except ValueError as e:
        raise HTTPException(400, str(e))


class CookiesReq(BaseModel):
    content: str = ""


@app.post("/api/cookies")
def api_save_cookies(req: CookiesReq):
    """Simpan cookies.txt dari tempelan user (tanpa perlu cari folder data/)."""
    text = (req.content or "").strip()
    if len(text) < 200 or len(text) > 1_000_000:
        raise HTTPException(400, "Isi cookies.txt tidak valid (terlalu pendek/panjang).")
    if "youtube.com" not in text and "youtu.be" not in text:
        raise HTTPException(400, "Tidak terlihat seperti cookies YouTube.")
    if "\t" not in text and "Netscape" not in text:
        raise HTTPException(400, "Format bukan Netscape cookies. Export ulang via ekstensi 'Get cookies.txt LOCALLY'.")
    ck = pipeline.DATA / "cookies.txt"
    ck.write_text(text, encoding="utf-8")
    return {"ok": True, "size": ck.stat().st_size}


@app.delete("/api/cookies")
def api_delete_cookies():
    ck = pipeline.DATA / "cookies.txt"
    ck.unlink(missing_ok=True)
    return {"ok": True}


class CleanupReq(BaseModel):
    confirm: bool = False


@app.post("/api/cleanup")
def api_cleanup(req: CleanupReq | None = None):
    if not (req and req.confirm is True):
        raise HTTPException(400, "Konfirmasi pembersihan diperlukan (kirim {\"confirm\": true}).")

    active_vids, active_renders, active_thumbs = db.list_active_refs()
    keep_names = {"clipku.db", "settings.json", "eval.json", "cookies.txt"}
    for rf in active_renders:
        bname = Path(rf).name
        keep_names.add(bname)
        stem = Path(bname).stem
        keep_names.update({f"{stem}.srt", f"{stem}.ass", f"{stem}_tracklist.txt"})
    for th in active_thumbs:
        tname = _extract_download_name(th)
        if tname:
            keep_names.add(tname)

    freed, count = 0, 0
    for p in pipeline.DATA.iterdir():
        if not p.is_file():
            continue
        if p.name in keep_names or p.suffix == ".env":
            continue
        if any(p.name.startswith(vid) for vid in active_vids if vid):
            continue
        sz = _safe_unlink_in_data(p)
        if sz or not p.exists():
            freed += sz
            count += 1
    return {"deleted": count, "freed_mb": round(freed / 1024 / 1024, 1)}


@app.get("/favicon.ico", include_in_schema=False)
def api_favicon_ico():
    fav = BASE / "static" / "favicon.svg"
    if fav.exists():
        return FileResponse(str(fav), media_type="image/svg+xml")
    raise HTTPException(404)


app.mount("/static", StaticFiles(directory=str(BASE / "static")), name="static_assets")
app.mount("/", StaticFiles(directory=str(BASE / "static"), html=True), name="static")
