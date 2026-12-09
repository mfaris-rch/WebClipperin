"""Download YouTube, transkrip (caption/Whisper), energi audio, render clip."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import textwrap
import time
import urllib.parse
import urllib.request
import uuid
import wave
from pathlib import Path

import numpy as np
import yt_dlp


def _fix_proxy_env():
    """httpx (dipakai huggingface_hub) gagal parse entri IPv6 bracket
    seperti [::1] di no_proxy -> buang bracket-nya."""
    for k in ("no_proxy", "NO_PROXY"):
        v = os.environ.get(k)
        if v and ("[" in v or "]" in v):
            os.environ[k] = v.replace("[", "").replace("]", "")


def _use_system_ca_bundle():
    """yt-dlp memaksa memakai certifi.where(). Di sandbox ini CA egress
    bisa berganti (rotasi), jadi arahkan certifi.where() ke system bundle
    yang selalu fresh. Di mesin user (file tidak ada) -> fallback normal."""
    try:
        import certifi  # type: ignore[import-not-found]
        _orig_where = certifi.where

        def _where():
            for cand in (os.environ.get("SSL_CERT_FILE", ""),
                         "/etc/ssl/certs/ca-certificates.crt"):
                if cand and os.path.isfile(cand):
                    return cand
            return _orig_where()

        certifi.where = _where
    except Exception:
        pass


_fix_proxy_env()
_use_system_ca_bundle()

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)

FONTS_DIR = BASE / "fonts"  # font DejaVu dibundel di zip


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout)[-2000:])
    return r


def _base_opts(browser=None, strategy="default"):
    # Urutan auth: cookies.txt manual (folder data/) -> cookies browser otomatis
    # (saat kena blokir) -> tanpa auth.
    opts = {
        "quiet": True,
        "noplaylist": True,
        "socket_timeout": 30,
        "retries": 10,
        "fragment_retries": 10,
        "retry_sleep": 2,
    }
    if strategy == "stealth":
        # Hindari web client sepenuhnya (sumber umum "Sign in to confirm
        # you're not a bot"): pakai Innertube API langsung via android,
        # lewati fetch halaman watch & configs.
        opts["extractor_args"] = {"youtube": {
            "player_client": ["android"],
            "player_skip": ["webpage", "configs"],
        }}
        opts["http_headers"] = dict(_HTTP_HEADERS)
    # Catatan: pada strategy "default", biarkan yt-dlp memakai client bawaan
    # agar stream DASH 1080p & audio-only ringan tetap tersedia (android tanpa PO token
    # sering turun ke 360p format 18).
    ck = DATA / "cookies.txt"
    try:
        if browser:
            # browser diminta eksplisit -> paksa cookies browser,
            # JANGAN pakai cookies.txt (bisa sudah invalid/kedaluwarsa)
            opts["cookiesfrombrowser"] = (browser, None, None, None)
        elif ck.exists() and ck.stat().st_size > 100:
            opts["cookiefile"] = str(ck)
    except Exception:
        pass
    return opts


_BROWSERS = ("chrome", "edge", "firefox", "brave")


def _is_bot_error(e):
    low = str(e).lower()
    return ("sign in to confirm" in low or "not a bot" in low
            or "too many requests" in low or "http error 429" in low)


def _with_cookie_fallback(make_opts, run):
    """Jalankan run(ydl) dengan strategi berlapis bila kena blokir bot:
    1) standar, 2) stealth (tanpa web client), 3) cookies browser."""
    try:
        with yt_dlp.YoutubeDL(make_opts(None)) as ydl:
            return run(ydl)
    except Exception as e:
        if not _is_bot_error(e):
            raise
    try:
        with yt_dlp.YoutubeDL(make_opts(None, "stealth")) as ydl:
            return run(ydl)
    except Exception as e:
        if not _is_bot_error(e):
            raise
    return _try_browsers(make_opts, run)


def _try_browsers(make_opts, run):
    """Coba tiap browser satu per satu; yang gagal dibaca (terkunci/DPAPI/
    tak ada) dilewati, bukan dijadikan error fatal."""
    last = None
    for b in _BROWSERS:
        try:
            with yt_dlp.YoutubeDL(make_opts(b)) as ydl:
                return run(ydl)
        except Exception as e2:
            last = e2
            low = str(e2).lower()
            # lanjut ke browser berikutnya bila: masih diblokir, atau
            # cookies browser tsb tidak bisa dibaca (terkunci / DPAPI /
            # enkripsi baru Chrome / database terkunci) — bukan error fatal.
            if (_is_bot_error(e2) or "cookie" in low or "browser" in low
                    or "dpapi" in low or "decrypt" in low or "locked" in low):
                continue
            raise
    raise last or RuntimeError("Semua browser gagal.")


# ---------- info video via HTTP polos (tanpa cookies) ----------
# Gaya repo referensi youtube-heatmap-clipper: request biasa + User-Agent
# browser, parse ytInitialPlayerResponse di HTML. Tidak butuh yt-dlp,
# tidak butuh cookies browser, tidak kena error DPAPI.

_HTTP_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
_HTTP_HEADERS = {
    "User-Agent": _HTTP_UA,
    "Accept": ("text/html,application/xhtml+xml,application/xml;q=0.9,"
               "image/avif,image/webp,*/*;q=0.8"),
    "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}


def detect_platform(url: str) -> str | None:
    low = (url or "").strip().lower()
    if "youtube.com" in low or "youtu.be" in low:
        return "youtube"
    if "tiktok.com" in low:
        return "tiktok"
    if "instagram.com" in low or "instagr.am" in low:
        return "instagram"
    return None


def _video_id(url):
    u = (url or "").strip()
    plat = detect_platform(u)
    if plat == "tiktok":
        m = re.search(r"/video/(\d+)", u)
        if m:
            return f"tt_{m.group(1)}"
        return f"tt_{hashlib.sha1(u.encode('utf-8')).hexdigest()[:10]}"
    if plat == "instagram":
        m = re.search(r"/(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)", u)
        if m:
            return f"ig_{m.group(1)}"
        return f"ig_{hashlib.sha1(u.encode('utf-8')).hexdigest()[:10]}"
    m = re.search(r"(?:v=|youtu\.be/|/shorts/|/embed/)([A-Za-z0-9_-]{11})", u)
    return m.group(1) if m else None


def _http_get(url, timeout=25):
    req = urllib.request.Request(url, headers=_HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _extract_json_balanced(html, marker):
    """Ambil objek JSON pertama setelah marker (kurung seimbang,
    string-aware agar tidak terkecoh kurung di dalam teks)."""
    i = html.find(marker)
    if i < 0:
        return None
    j = html.find("{", i + len(marker))
    if j < 0:
        return None
    depth, k, in_str, esc = 0, j, False, False
    while k < len(html):
        ch = html[k]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(html[j:k + 1])
                    except Exception:
                        return None
        k += 1
    return None


def _heatmap_from_html(html):
    """Parse marker Most Replayed dari HTML (format baru macroMarkers
    maupun format lama heatMarkerRenderer)."""
    out = []
    for m in re.finditer(
            r"\{[^{}]*\"intensityScoreNormalized\"\s*:\s*([\d.]+)[^{}]*\}", html):
        obj = m.group(0)
        s = re.search(r"\"startMillis\"\s*:\s*\"?(\d+)\"?", obj)
        d = re.search(r"\"durationMillis\"\s*:\s*\"?(\d+)\"?", obj)
        if not (s and d):
            continue
        try:
            start = int(s.group(1)) / 1000.0
            dur = int(d.group(1)) / 1000.0
            val = float(m.group(1))
        except ValueError:
            continue
        out.append({"start_time": start, "end_time": start + dur,
                    "value": val})
    if out:
        return out
    # format lama (seperti dipakai repo referensi)
    m = re.search(r"\"heatMarkerRenderer\"\s*:\s*\{([^{}]*)\}", html)
    if m:
        obj = m.group(1)
        s = re.search(r"\"timeRangeStartMillis\"\s*:\s*\"?(\d+)\"?", obj)
        v = re.search(r"\"markerIntensity\"\s*:\s*([\d.]+)", obj)
        if s and v:
            try:
                start = int(s.group(1)) / 1000.0
                out.append({"start_time": start, "end_time": start + 30.0,
                            "value": float(v.group(1))})
            except ValueError:
                pass
    return out


def fetch_info_http(url):
    """Ambil info video + heatmap via HTTP polos (tanpa cookies/yt-dlp).
    Dipakai saat yt-dlp kena blokir bot dan cookies browser tak terbaca.
    Coba halaman watch biasa, lalu halaman embed (youtube-nocookie)."""
    vid = _video_id(url)
    if not vid:
        raise ValueError("URL tidak valid / bukan video tunggal.")
    pages = [
        f"https://www.youtube.com/watch?v={vid}",
        f"https://www.youtube-nocookie.com/embed/{vid}",
    ]
    last_err = None
    for page in pages:
        try:
            html = _http_get(page)
        except Exception as e:
            last_err = e
            continue
        if "ytInitialPlayerResponse" not in html:
            last_err = ValueError("Sign in to confirm you're not a bot")
            continue
        data = _extract_json_balanced(html, "ytInitialPlayerResponse") or {}
        vd = data.get("videoDetails") or {}
        if not vd.get("videoId"):
            last_err = ValueError("Sign in to confirm you're not a bot")
            continue
        thumbs = (vd.get("thumbnail") or {}).get("thumbnails") or []
        try:
            duration = int(vd.get("lengthSeconds") or 0)
        except (TypeError, ValueError):
            duration = 0
        return {
            "id": vd.get("videoId") or vid,
            "title": vd.get("title") or "",
            "duration": duration,
            "thumbnail": (thumbs[-1] or {}).get("url", "") if thumbs else "",
            "uploader": vd.get("author") or "",
            "webpage_url": f"https://www.youtube.com/watch?v={vid}",
            "heatmap": _heatmap_from_html(html),
            "source": "http",
        }
    raise last_err or ValueError("Sign in to confirm you're not a bot")


# ---------- YouTube ----------

def fetch_info(url):
    plat = detect_platform(url) or "youtube"

    def run(ydl):
        info = ydl.extract_info(url, download=False)
        if not info or info.get("_type") == "playlist":
            raise ValueError("URL tidak valid / bukan video tunggal.")
        raw_url = info.get("webpage_url") or url
        if plat == "youtube":
            vid = info["id"]
        else:
            vid = _video_id(raw_url) or _video_id(url) or f"{plat[:2]}_{info['id']}"
        return {
            "id": vid,
            "title": info.get("title") or info.get("fulltitle") or f"Video {plat.title()}",
            "duration": info.get("duration") or 0,
            "thumbnail": info.get("thumbnail") or "",
            "uploader": info.get("uploader") or info.get("channel") or plat.title(),
            "webpage_url": raw_url,
            # data "Most Replayed" YouTube (bisa kosong bila video baru / non-YT)
            "heatmap": info.get("heatmap") or [],
            "source": "ytdlp",
            "platform": plat,
        }
    # Untuk TikTok / Instagram: langsung yt-dlp standar -> fallback cookies browser
    if plat != "youtube":
        try:
            with yt_dlp.YoutubeDL(_base_opts(None)) as ydl:
                return run(ydl)
        except Exception as e:
            if not _is_bot_error(e) and "login" not in str(e).lower() and "cookie" not in str(e).lower():
                raise
            return _try_browsers(lambda b, s="default": _base_opts(b, s), run)

    # 1) yt-dlp standar tanpa auth (cepat & lengkap bila tidak diblokir)
    stages = []
    try:
        with yt_dlp.YoutubeDL(_base_opts(None)) as ydl:
            return run(ydl)
    except Exception as e:
        if not _is_bot_error(e):
            raise
        stages.append("yt-dlp diblokir")
    # 2) yt-dlp stealth: lewati web client sepenuhnya (tanpa auth)
    try:
        with yt_dlp.YoutubeDL(_base_opts(None, "stealth")) as ydl:
            return run(ydl)
    except Exception as e:
        if not _is_bot_error(e):
            raise
        stages.append("yt-dlp stealth diblokir")
    # 3) HTTP polos tanpa cookies — tidak butuh yt-dlp/browser/DPAPI
    try:
        return fetch_info_http(url)
    except Exception as e:
        stages.append("http gagal")
    # 4) yt-dlp + cookies browser (satu per satu, yang gagal dilewati)
    try:
        return _try_browsers(lambda b, s="default": _base_opts(b, s), run)
    except Exception as e:
        stages.append("cookies gagal")
        raise _StageError(str(e), stages) from e


class _StageError(Exception):
    """Error info video + catatan tahap mana saja yang sudah dicoba."""
    def __init__(self, msg, stages):
        super().__init__(msg)
        self.stages = stages


def download_audio(vid, url):
    wav = DATA / f"{vid}.wav"
    if wav.exists() and wav.stat().st_size > 1000:
        return wav
    tmp_tmpl = str(DATA / f"{vid}.audio.%(ext)s")

    def run(ydl):
        ydl.download([url])
    _with_cookie_fallback(
        lambda b, s="default": {**_base_opts(b, s),
                   "format": "bestaudio[abr<=128]/bestaudio/worst[height<=360]/best",
                   "outtmpl": tmp_tmpl}, run)
    src = next((p for p in DATA.glob(f"{vid}.audio.*") if p.suffix != ".wav"), None)
    if not src:
        raise RuntimeError("Gagal mengunduh audio.")
    sh(["ffmpeg", "-y", "-i", str(src), "-ar", "16000", "-ac", "1",
        "-c:a", "pcm_s16le", str(wav)])
    return wav


def _video_format_spec(max_height=1080):
    h = int(max_height or 1080)
    return (
        f"bestvideo[height<={h}][vcodec^=avc1]+bestaudio[acodec^=mp4a]/"
        f"bestvideo[height<={h}]+bestaudio/"
        f"best[height<={h}]/best"
    )


def _dl_hook(progress_cb, label="video"):
    """Hook progress yt-dlp agar UI tidak terlihat macet di 6% saat mengunduh."""
    last_pct = [-1]

    def hook(d):
        if not progress_cb:
            return
        st = d.get("status")
        if st == "downloading":
            tot = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            dl = d.get("downloaded_bytes") or 0
            if tot > 0:
                p = int(min(99, max(0, dl * 100 / tot)))
                if p >= last_pct[0] + 4:
                    last_pct[0] = p
                    spd = d.get("speed") or 0
                    spd_s = f" ({spd / (1024 * 1024):.1f} MB/s)" if spd > 0 else ""
                    progress_cb(p, f"Mengunduh {label}... {p}%{spd_s}")
        elif st == "finished":
            progress_cb(100, f"Menggabungkan stream {label}...")

    return hook


def download_video(vid, url, max_height=1080, progress_cb=None):
    h = 1080 if int(max_height or 1080) >= 1080 else 720
    mp4 = DATA / f"{vid}_{h}p.mp4"
    if mp4.exists() and mp4.stat().st_size > 1000:
        return mp4

    def run(ydl):
        ydl.download([url])
    hooks = [_dl_hook(progress_cb, f"video {h}p")] if progress_cb else []
    _with_cookie_fallback(
        lambda b, s="default": {**_base_opts(b, s),
                   "format": _video_format_spec(h),
                   "merge_output_format": "mp4",
                   "progress_hooks": hooks,
                   "outtmpl": str(DATA / f"{vid}_{h}p.video.%(ext)s")}, run)
    src = next((p for p in DATA.glob(f"{vid}_{h}p.video.*")), None)
    if not src:
        raise RuntimeError("Gagal mengunduh video.")
    if src.suffix != ".mp4":
        sh(["ffmpeg", "-y", "-i", str(src), "-c", "copy", str(mp4)])
        src.unlink(missing_ok=True)
    else:
        src.rename(mp4)
    return mp4


def download_video_range(vid, url, start, end, max_height=1080, progress_cb=None):
    """Unduh hanya rentang clip [start-5, end+5] agar cepat & hemat disk.
    Return (path, offset_start_dalam_file). Fallback ke download_video penuh jika gagal."""
    h = 1080 if int(max_height or 1080) >= 1080 else 720
    full_cached = DATA / f"{vid}_{h}p.mp4"
    if full_cached.exists() and full_cached.stat().st_size > 1000:
        return full_cached, 0.0
    pad_s = max(0.0, float(start) - 5.0)
    pad_e = float(end) + 5.0
    seg_mp4 = DATA / f"{vid}_{h}p_{int(pad_s)}_{int(pad_e)}.mp4"
    if seg_mp4.exists() and seg_mp4.stat().st_size > 1000:
        return seg_mp4, pad_s
    try:
        from yt_dlp.utils import download_range_func

        def run(ydl):
            ydl.download([url])
        hooks = [_dl_hook(progress_cb, f"potongan {h}p")] if progress_cb else []
        _with_cookie_fallback(
            lambda b, s="default": {
                **_base_opts(b, s),
                "format": _video_format_spec(h),
                "merge_output_format": "mp4",
                "download_ranges": download_range_func(None, [(pad_s, pad_e)]),
                "progress_hooks": hooks,
                "outtmpl": str(DATA / f"{vid}_{h}p_seg.%(ext)s"),
            },
            run,
        )
        src = next((p for p in DATA.glob(f"{vid}_{h}p_seg.*")), None)
        if src and src.stat().st_size > 1000:
            if src.suffix != ".mp4":
                sh(["ffmpeg", "-y", "-i", str(src), "-c", "copy", str(seg_mp4)])
                src.unlink(missing_ok=True)
            else:
                src.rename(seg_mp4)
            return seg_mp4, pad_s
    except Exception:
        for p in DATA.glob(f"{vid}_{h}p_seg.*"):
            p.unlink(missing_ok=True)
    return download_video(vid, url, max_height=h, progress_cb=progress_cb), 0.0


# ---------- Transkrip ----------

TS_RE = re.compile(
    r"(\d{2}):(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*"
    r"(\d{2}):(\d{2}):(\d{2})[.,](\d{3})"
)


def _ts(g):
    return int(g[0]) * 3600 + int(g[1]) * 60 + int(g[2]) + int(g[3]) / 1000


def parse_subs(path):
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    blocks = re.split(r"\n\s*\n", text)
    segs = []
    for b in blocks:
        m = TS_RE.search(b)
        if not m:
            continue
        g = m.groups()
        s, e = _ts(g[:4]), _ts(g[4:])
        lines = [ln for ln in b.splitlines()
                 if "-->" not in ln and ln.strip() and not ln.strip().isdigit()]
        t = re.sub(r"<[^>]+>", "", " ".join(lines)).strip()
        # buang tag posisi WebVTT
        t = re.sub(r"^(align|position|line|size):\S+\s*", "", t).strip()
        if t:
            segs.append((s, e, t))
    # gabungkan baris auto-caption yang berulang & buang cue transisi 10ms YouTube VTT
    dedup = []
    for s, e, t in segs:
        if e - s < 0.08:
            continue
        if dedup:
            prev_s, prev_e, prev_t = dedup[-1]
            if prev_t == t:
                dedup[-1] = (prev_s, e, t)
                continue
            # YouTube rolling VTT: baris baru diawali salinan/overlap akhir baris sebelumnya
            if prev_t:
                if t.startswith(prev_t + " "):
                    t = t[len(prev_t):].strip()
                else:
                    pw = prev_t.split()
                    cw = t.split()
                    max_k = min(len(pw), len(cw))
                    overlap = 0
                    for k in range(max_k, 1, -1):
                        if pw[-k:] == cw[:k]:
                            overlap = k
                            break
                    if overlap:
                        t = " ".join(cw[overlap:]).strip()
                if not t:
                    continue
        dedup.append((s, e, t))
    return dedup


def load_cached_captions(vid):
    """Baca file caption .vtt/.srt yang sudah terunduh di folder data/ untuk vid."""
    cands = []
    for lang in ("id", "id-ID", "id-orig", "en", "en-US", "en-orig"):
        for ext in ("vtt", "srt"):
            p = DATA / f"{vid}.cap.{lang}.{ext}"
            if p.exists():
                cands.append(p)
    for p in sorted(DATA.glob(f"{vid}.cap.*")):
        if p.suffix.lower() in (".vtt", ".srt") and p not in cands:
            cands.append(p)
    for p in cands:
        segs = parse_subs(p)
        if len(segs) >= 1:
            return segs
    return None


def fetch_captions(vid, url):
    # pakai cache jika sudah terunduh
    cached = load_cached_captions(vid)
    if cached:
        return cached

    def run(ydl):
        ydl.download([url])
    try:
        _with_cookie_fallback(
            lambda b, s="default": {**_base_opts(b, s),
                       "writesubtitles": True,
                       "writeautomaticsub": True,
                       "subtitleslangs": ["id", "id-ID", "id-orig", "en", "en-US", "en-orig"],
                       "skip_download": True,
                       "outtmpl": str(DATA / f"{vid}.cap.%(ext)s")}, run)
    except Exception:
        # tetap cek file yang mungkin sudah berhasil terunduh sebagian (mis. id sukses, en gagal)
        pass
    return load_cached_captions(vid)


def _patch_av():
    """faster-whisper 1.2.x memanggil av.open(..., metadata_errors='ignore'),
    parameter yang sudah dihapus di PyAV >= 12. Buang kwarg itu bila tak didukung."""
    try:
        import av  # type: ignore[import-not-found]
        _orig_open = av.open

        def _safe_open(*args, **kwargs):
            kwargs.pop("metadata_errors", None)
            return _orig_open(*args, **kwargs)

        av.open = _safe_open
    except ImportError:
        pass


# ---------- Video lokal (Upload MP4/MOV) ----------

def probe_video(video_path):
    """Baca metadata video lokal via ffprobe -> dict(duration, width, height, has_audio)."""
    r = sh([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(video_path),
    ])
    data = json.loads(r.stdout or "{}")
    fmt = data.get("format") or {}
    streams = data.get("streams") or []
    vstream = next((s for s in streams if s.get("codec_type") == "video"), None)
    astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not vstream:
        raise ValueError("File tidak memiliki stream video yang valid.")
    dur = 0.0
    for cand in (fmt.get("duration"), vstream.get("duration")):
        try:
            if cand and float(cand) > 0:
                dur = float(cand)
                break
        except (TypeError, ValueError):
            pass
    return {
        "duration": dur,
        "width": int(vstream.get("width") or 0),
        "height": int(vstream.get("height") or 0),
        "has_audio": astream is not None,
    }


def extract_audio(video_path, vid):
    """Ekstrak audio 16kHz mono WAV dari file video lokal."""
    wav = DATA / f"{vid}.wav"
    if wav.exists() and wav.stat().st_size > 1000:
        return wav
    sh(["ffmpeg", "-y", "-i", str(video_path), "-vn", "-ar", "16000", "-ac", "1",
        "-c:a", "pcm_s16le", str(wav)])
    return wav


def make_thumbnail(video_path, vid, duration=0.0):
    """Buat thumbnail JPEG lokal dari file upload -> URL /api/download/... atau ''."""
    thumb = DATA / f"{vid}_thumb.jpg"
    try:
        t = min(5.0, max(0.5, float(duration or 0.0) * 0.15))
        sh(["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", str(video_path),
            "-frames:v", "1", "-vf", "scale=480:-1", "-q:v", "5", "-update", "1", str(thumb)])
        if thumb.exists() and thumb.stat().st_size > 100:
            return f"/api/download/{thumb.name}"
    except Exception:
        pass
    return ""


def find_local_video(vid):
    """Cari file video lokal / hasil unduhan berdasarkan vid."""
    for name in (f"{vid}.mp4", f"{vid}.mov", f"{vid}_1080p.mp4", f"{vid}_720p.mp4"):
        p = DATA / name
        if p.exists() and p.stat().st_size > 1000:
            return p
    return None


# ---------- Energi audio ----------

def audio_energy(wav, frame_sec=0.5):
    with wave.open(str(wav), "rb") as w:
        n = w.getnframes()
        fr = w.getframerate()
        ch = w.getnchannels()
        raw = w.readframes(n)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if ch > 1:
        arr = arr.reshape(-1, ch).mean(axis=1)
    hop = max(1, int(fr * frame_sec))
    out = []
    for i in range(0, len(arr), hop):
        frame = arr[i:i + hop]
        rms = float(np.sqrt(np.mean(frame ** 2))) if len(frame) else 0.0
        out.append((i / fr, rms))
    return out


# ---------- Render ----------

# format -> (lebar, tinggi, rasio target)
FORMATS = {
    "9:16": (1080, 1920, 9 / 16),
    "1:1": (1080, 1080, 1.0),
    "16:9": (1280, 720, 16 / 9),
}


def _tl_xy_expr(smart_x=None, smart_timeline=None, t_offset=0.0):
    """Bangun ekspresi FFmpeg (x_expr, y_expr, zoom_expr) dari smart_timeline.
    Mendukung tuple 2-elemen (t_end, x) maupun 4-elemen (t_end, x, y, zoom)."""
    if smart_timeline:
        segs = smart_timeline[:16]

        def _unpack(item):
            if len(item) >= 4:
                return float(item[0]), float(item[1]), float(item[2]), float(item[3])
            return float(item[0]), float(item[1]), 0.38, 1.0

        _, lx, ly, lz = _unpack(segs[-1])
        ex = f"{min(0.95, max(0.05, lx)):.4f}"
        ey = f"{min(0.85, max(0.15, ly)):.4f}"
        # w/h pada filter crop FFmpeg harus konstan (tidak boleh mengandung variabel t)
        ez = f"{min(1.40, max(1.0, lz)):.3f}"
        for item in reversed(segs[:-1]):
            t_end, sx, sy, _ = _unpack(item)
            t_abs = float(t_offset) + float(t_end)
            vx = min(0.95, max(0.05, sx))
            vy = min(0.85, max(0.15, sy))
            ex = f"if(lt(t\\,{t_abs:.2f})\\,{vx:.4f}\\,{ex})"
            ey = f"if(lt(t\\,{t_abs:.2f})\\,{vy:.4f}\\,{ey})"
        return ex, ey, ez
    if smart_x is not None:
        sx = min(0.95, max(0.05, float(smart_x)))
        return f"{sx:.4f}", "0.3800", "1.000"
    return None, None, None


def _probe_video_size(video_path):
    """Ambil resolusi asli (orig_w, orig_h) video sumber via ffprobe."""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0",
             "-show_entries", "stream=width,height", "-of", "csv=s=x:p=0", str(video_path)],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode == 0 and "x" in (r.stdout or ""):
            w_s, h_s = r.stdout.strip().splitlines()[0].split("x", 1)
            return int(w_s), int(h_s)
    except Exception:
        pass
    return None, None


def _crop_filter(target_ratio, crop_position, smart_x=None, smart_timeline=None, t_offset=0.0, orig_size=None):
    """Crop sumber ke rasio target dengan Full Height 1.0x (crop_h = orig_h, crop_w = int(orig_h * ratio)),
    titik tengah tepat di median wajah (tanpa offset buatan/clamp 0.08), serta clamp batas layar."""
    r = f"{target_ratio:.6f}"
    if target_ratio >= 1:
        return f"crop=iw:min(ih\\,iw*{9/16:.6f})"
    ex, ey, ez = _tl_xy_expr(smart_x=smart_x, smart_timeline=smart_timeline, t_offset=t_offset)
    if ex is not None:
        z = min(1.32, max(1.0, float(ez or 1.0)))
        orig_w, orig_h = orig_size if orig_size else (None, None)
        if orig_w and orig_h and orig_w > 0 and orig_h > 0:
            crop_h = int(orig_h / z)
            crop_w = min(int(orig_w), int(crop_h * target_ratio))
            if smart_timeline and len(smart_timeline) > 1:
                x = f"clip(({ex})*{orig_w}-{crop_w / 2:.1f}\\,0\\,{orig_w - crop_w})"
                y = f"clip(({ey})*{orig_h}-{crop_h * 0.38:.1f}\\,0\\,{orig_h - crop_h})"
                nx = float(smart_timeline[0][1])
                ny = float(smart_timeline[0][2]) if len(smart_timeline[0]) >= 3 else 0.38
                dbg_x = max(0, min(int(nx * orig_w - crop_w / 2), orig_w - crop_w))
                dbg_y = max(0, min(int(ny * orig_h - crop_h * 0.38), orig_h - crop_h))
                print(f"[SmartCrop] orig={orig_w}x{orig_h} shots={len(smart_timeline)} "
                      f"norm=({nx:.4f},{ny:.4f}) crop={crop_w}x{crop_h} x={dbg_x} y={dbg_y}", flush=True)
                return f"crop={crop_w}:{crop_h}:{x}:{y}"
            if smart_timeline:
                nx = float(smart_timeline[0][1])
                ny = float(smart_timeline[0][2]) if len(smart_timeline[0]) >= 3 else 0.38
            else:
                nx = float(smart_x)
                ny = 0.38
            target_px_x = nx * orig_w
            target_px_y = ny * orig_h
            crop_x = max(0, min(int(target_px_x - (crop_w / 2)), orig_w - crop_w))
            crop_y = max(0, min(int(target_px_y - (crop_h * 0.38)), orig_h - crop_h))
            print(f"[SmartCrop] orig={orig_w}x{orig_h} norm=({nx:.4f},{ny:.4f}) "
                  f"crop={crop_w}x{crop_h} x={crop_x} y={crop_y}", flush=True)
            return f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y}"
        cw = f"trunc(min(iw\\,ih*{r}))"
        ch = "ih"
        x = f"clip(({ex})*iw-ow/2\\,0\\,iw-ow)"
        y = f"clip(({ey})*ih-0.38*oh\\,0\\,ih-oh)"
        return f"crop={cw}:{ch}:{x}:{y}"
    w = f"min(iw\\,ih*{r})"
    x = {"left": "0", "center": f"(iw-{w})/2", "right": f"(iw-{w})"}.get(
        crop_position, f"(iw-{w})/2")
    return f"crop={w}:ih:{x}:0"


# ---------- Deteksi wajah (opsional, butuh opencv) ----------

def cv2_available():
    try:
        import cv2  # noqa: F401
        return True
    except Exception:
        return False


def _yunet_detector(cv2, sw, sh_):
    """Muat OpenCV YuNet ONNX dari data/models/face_detection_yunet_2023mar.onnx."""
    model = DATA / "models" / "face_detection_yunet_2023mar.onnx"
    if not model.exists() or not hasattr(cv2, "FaceDetectorYN"):
        return None
    try:
        return cv2.FaceDetectorYN.create(str(model), "", (sw, sh_), 0.5, 0.3, 5000)
    except Exception:
        return None


def _headroom_zoom(cy_norm):
    """Zoom vertikal (1.0..1.32): aktif hanya bila pembicara duduk rendah (cy > 0.44)
    agar ruang dinding kosong di atas kepala terpotong dan wajah lebih dekat."""
    cy = float(cy_norm)
    if cy <= 0.42:
        return 1.0
    return round(min(1.32, 1.12 + (cy - 0.42) * 0.85), 2)


def _subject_fallback_pt(cv2, small_bgr, small, prev_small, sw, sh_, is_cut):
    """Fallback berbasis gerak aktif (motion-only) saat face detector tidak menemukan wajah.
    Tidak memakai tepi/warna statis agar tidak pernah mengunci benda mati di latar (rak, lemari, poster)."""
    if prev_small is None or prev_small.shape != small.shape or is_cut:
        return None
    y0, y1 = int(sh_ * 0.14), int(sh_ * 0.74)
    mot = cv2.absdiff(prev_small[y0:y1, :], small[y0:y1, :]).astype(np.float32)
    mot[mot < 14.0] = 0.0
    col = mot.mean(axis=0)
    kw = max(28, int(sw * 0.14))
    sm_x = np.convolve(col, np.ones(kw) / kw, mode="same")
    if float(sm_x.max()) < 0.65:
        return None
    pk_x = int(np.argmax(sm_x))
    bx0, bx1 = max(0, pk_x - kw), min(sw, pk_x + kw)
    row = mot[:, bx0:bx1].mean(axis=1)
    kh = max(12, int((y1 - y0) * 0.14))
    sm_y = np.convolve(row, np.ones(kh) / kh, mode="same")
    pk_y = y0 + int(np.argmax(sm_y))
    cx = max(0.12, min(0.88, pk_x / float(sw)))
    cy = max(0.24, min(0.62, pk_y / float(sh_)))
    return (cx, cy)


def _median_no_outliers(vals):
    """Ambil nilai median setelah membuang outlier (IQR / jarak > 0.16 dari median awal)."""
    arr = np.asarray(vals, dtype=np.float64)
    if arr.size == 0:
        return None
    med = float(np.median(arr))
    if arr.size < 4:
        return med
    q1, q3 = float(np.percentile(arr, 25)), float(np.percentile(arr, 75))
    iqr = max(0.06, q3 - q1)
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    kept = arr[(arr >= lo) & (arr <= hi)]
    return float(np.median(kept)) if kept.size else med


def _apply_look_room(ax):
    """Inward Look-Room untuk pembicara podcast kiri/kanan:
    - Kiri (< 0.45): geser +0.04 ke kanan
    - Kanan (> 0.55): geser -0.04 ke kiri."""
    ax = float(ax)
    if ax < 0.45:
        ax += 0.04
    elif ax > 0.55:
        ax -= 0.04
    return max(0.14, min(0.86, ax))


def _sample_audio_energy(video_path, start, dur, n_samples):
    """Ambil energi RMS audio ternormalisasi (0..1) per titik sampel untuk pembobotan pembicara aktif."""
    try:
        cmd = [
            "ffmpeg", "-v", "error", "-ss", f"{max(0.0, float(start)):.3f}",
            "-t", f"{max(1.0, float(dur)):.3f}", "-i", str(video_path),
            "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1",
        ]
        r = subprocess.run(cmd, capture_output=True, timeout=15)
        if r.returncode != 0 or not r.stdout:
            return [0.5] * n_samples
        pcm = np.frombuffer(r.stdout, dtype=np.int16).astype(np.float32)
        if pcm.size < n_samples:
            return [0.5] * n_samples
        chunks = np.array_split(pcm, n_samples)
        rms = np.array([float(np.sqrt(np.mean(c * c))) if c.size else 0.0 for c in chunks], dtype=np.float32)
        mx = float(rms.max())
        if mx <= 1e-3:
            return [0.5] * n_samples
        return [float(v / mx) for v in rms]
    except Exception:
        return [0.5] * n_samples


def _merge_faces(faces):
    """Gabungkan deteksi wajah yang tumpang tindih (mis. frontal + profile)."""
    merged = []
    for fx, fy, fw, fh in sorted(faces, key=lambda f: f[2] * f[3], reverse=True):
        cx, cy = fx + fw / 2.0, fy + fh / 2.0
        dup = False
        for mx, my, mw, mh in merged:
            mcx, mcy = mx + mw / 2.0, my + mh / 2.0
            if abs(cx - mcx) < max(fw, mw) * 0.55 and abs(cy - mcy) < max(fh, mh) * 0.55:
                dup = True
                break
        if not dup:
            merged.append((int(fx), int(fy), int(fw), int(fh)))
    return merged


def _mediapipe_detector():
    """Opsional: muat MediaPipe FaceDetection jika tersedia di environment."""
    try:
        import mediapipe as mp  # type: ignore
        fd = getattr(getattr(mp, "solutions", None), "face_detection", None)
        if fd is not None:
            return fd.FaceDetection(model_selection=1, min_detection_confidence=0.35)
    except Exception:
        pass
    return None


def _region_motion_target(cv2, small, prev_small, sw, sh_):
    """Hitung target tubuh/gerak pada region kiri (0.05..0.45) atau kanan (0.55..0.95).
    Tidak pernah mengembalikan titik tengah kosong (0.50)."""
    if prev_small is None or prev_small.shape != small.shape:
        return None
    diff = cv2.absdiff(prev_small, small)
    diff[diff < 10] = 0
    y_lim = int(sh_ * 0.80)
    lx0, lx1 = max(0, int(sw * 0.05)), max(1, int(sw * 0.45))
    rx0, rx1 = min(sw - 1, int(sw * 0.55)), max(1, int(sw * 0.95))
    l_roi = diff[:y_lim, lx0:lx1]
    r_roi = diff[:y_lim, rx0:rx1]
    l_score = float(l_roi.mean()) if l_roi.size else 0.0
    r_score = float(r_roi.mean()) if r_roi.size else 0.0
    if max(l_score, r_score) <= 0.18:
        return None
    if l_score >= r_score:
        col = l_roi.mean(axis=0)
        cx = (lx0 + int(np.argmax(col))) / sw
        roi = l_roi
    else:
        col = r_roi.mean(axis=0)
        cx = (rx0 + int(np.argmax(col))) / sw
        roi = r_roi
    row = roi.mean(axis=1)
    cy = (float(np.argmax(row)) * 0.82) / sh_
    return (max(0.14, min(0.86, cx)), max(0.28, min(0.62, cy)))


def face_track_timeline(video_path, start, end):
    """Shot-Based Median Anchor + Inward Look-Room Smart Crop:
    - Bagi klip menjadi segmen adegan (shot) berdasarkan perubahan histogram (scene cut).
    - Di tiap shot, kumpulkan semua koordinat wajah (MediaPipe/YuNet/Haar Frontal+Profile),
      buang outlier, dan kunci SATU posisi MEDIAN (np.median) untuk seluruh durasi shot (anti-drift).
    - Shot tanpa deteksi mewarisi anchor dari shot valid terdekat (tidak pernah 0.5 / 0.0 / 1.0).
    - Terapkan Inward Look-Room (+0.04 untuk kiri <0.45, -0.04 untuk kanan >0.55) dan zoom 1.25x.
    Return (timeline, duo)."""
    try:
        import cv2
    except ImportError:
        return None, False
    try:
        cascade_cls = getattr(cv2, "CascadeClassifier", None)
        haar_dir = getattr(getattr(cv2, "data", None), "haarcascades", "")
        frontal = cascade_cls(haar_dir + "haarcascade_frontalface_default.xml") if (cascade_cls and haar_dir) else None
        profile = cascade_cls(haar_dir + "haarcascade_profileface.xml") if (cascade_cls and haar_dir) else None
        upper = cascade_cls(haar_dir + "haarcascade_upperbody.xml") if (cascade_cls and haar_dir) else None
        if frontal is not None and frontal.empty():
            frontal = None
        if profile is not None and profile.empty():
            profile = None
        if upper is not None and upper.empty():
            upper = None

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return None, False

        dur = max(1.0, float(end) - float(start))
        n_samples = int(min(28, max(12, round(dur / 1.4))))
        audio_e = _sample_audio_energy(video_path, start, dur, n_samples)
        shots = []  # [{"t0": float, "t1": float, "pts": [(cx, cy), ...], "all_x": [float, ...]}]
        duo_votes, total = 0, 0
        prev_small, prev_hist, prev_edges = None, None, None
        yunet = None
        mp_det = _mediapipe_detector()
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)) if hasattr(cv2, "createCLAHE") else None
        left_energy_sum, right_energy_sum = 0.0, 0.0

        # --- PASS 1: Deteksi Scene Cut (Histogram + Structural/Edge Diff) & kumpulkan wajah per shot ---
        for i in range(n_samples):
            t0_s = dur * i / n_samples
            t1_s = dur * (i + 1) / n_samples
            t_rel = (t0_s + t1_s) * 0.5
            t = float(start) + t_rel
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if not ok:
                continue
            total += 1
            h, w = frame.shape[:2]
            sw = 480
            sh_ = max(90, int(round(h * sw / max(1, w))))
            small_bgr = cv2.resize(frame, (sw, sh_))
            small = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2GRAY)
            small_eq = clahe.apply(small) if clahe is not None else small
            if clahe is not None:
                ycrcb = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2YCrCb)
                ycrcb[:, :, 0] = clahe.apply(ycrcb[:, :, 0])
                det_bgr = cv2.cvtColor(ycrcb, cv2.COLOR_YCrCb2BGR)
            else:
                det_bgr = small_bgr

            hsv = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2HSV)
            hist = cv2.calcHist([hsv], [0, 1], None, [12, 8], [0, 180, 0, 256])
            cv2.normalize(hist, hist)
            edges = cv2.Canny(small, 60, 150) if hasattr(cv2, "Canny") else small
            is_cut = False
            if prev_hist is not None and prev_small is not None and prev_small.shape == small.shape:
                h_diff = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA)
                px_diff = float(cv2.absdiff(prev_small, small).mean())
                ed_diff = float(cv2.absdiff(prev_edges, edges).mean()) if prev_edges is not None else 0.0
                if h_diff > 0.12 or px_diff > 10.0 or ed_diff > 10.0:
                    is_cut = True
            prev_hist = hist
            prev_edges = edges

            if not shots or is_cut:
                shots.append({"t0": t0_s, "t1": t1_s, "pts": [], "fb_pts": [], "all_x": [], "sizes": []})
            else:
                shots[-1]["t1"] = t1_s

            if yunet is None:
                yunet = _yunet_detector(cv2, sw, sh_)

            faces = []
            if mp_det is not None:
                try:
                    rgb = cv2.cvtColor(det_bgr, cv2.COLOR_BGR2RGB)
                    res = mp_det.process(rgb)
                    for det in (getattr(res, "detections", None) or []):
                        bb = det.location_data.relative_bounding_box
                        fx, fy = int(bb.xmin * sw), int(bb.ymin * sh_)
                        fw, fh = int(bb.width * sw), int(bb.height * sh_)
                        if fw >= 18 and fh >= 18:
                            faces.append((max(0, fx), max(0, fy), fw, fh))
                except Exception:
                    pass
            if not faces and yunet is not None:
                try:
                    _, yfaces = yunet.detect(det_bgr)
                    if yfaces is not None:
                        for yf in yfaces:
                            if int(yf[2]) >= 18 and int(yf[3]) >= 18:
                                faces.append((int(yf[0]), int(yf[1]), int(yf[2]), int(yf[3])))
                except Exception:
                    pass
            if not faces:
                min_sz = (max(20, int(sw * 0.045)), max(20, int(sw * 0.045)))
                if frontal is not None:
                    faces.extend(frontal.detectMultiScale(small_eq, 1.12, 3, minSize=min_sz))
                if profile is not None:
                    faces.extend(profile.detectMultiScale(small_eq, 1.12, 3, minSize=min_sz))
                    flipped = cv2.flip(small_eq, 1)
                    for fx, fy, fw, fh in profile.detectMultiScale(flipped, 1.12, 3, minSize=min_sz):
                        faces.append((sw - fx - fw, fy, fw, fh))
                if not faces and upper is not None:
                    for ux, uy, uw, uh in upper.detectMultiScale(small_eq, 1.12, 3, minSize=(40, 40)):
                        faces.append((ux + uw // 4, uy, uw // 2, uh // 2))
                faces = _merge_faces(faces)

            # Saring deteksi palsu di tepi paling bawah meja / tablet
            faces = [f for f in faces if (f[1] + f[3] * 0.36) / sh_ <= 0.72]

            if prev_small is not None and prev_small.shape == small.shape and not is_cut:
                d_lr = cv2.absdiff(prev_small, small)
                y_lim = int(sh_ * 0.80)
                left_energy_sum += float(d_lr[:y_lim, int(sw * 0.05):int(sw * 0.45)].mean())
                right_energy_sum += float(d_lr[:y_lim, int(sw * 0.55):int(sw * 0.95)].mean())

            if len(faces) >= 2:
                big = sorted(faces, key=lambda f: f[2] * f[3], reverse=True)[:2]
                c1 = (big[0][0] + big[0][2] / 2.0) / sw
                c2 = (big[1][0] + big[1][2] / 2.0) / sw
                if abs(c1 - c2) > 0.20:
                    duo_votes += 1
                chosen = big[0]
                if prev_small is not None and prev_small.shape == small.shape and not is_cut:
                    diff = cv2.absdiff(prev_small, small)
                    ae_boost = 1.0 + 0.6 * audio_e[min(i, len(audio_e) - 1)]
                    best_m = -1.0
                    for fx, fy, fw, fh in big:
                        x0, x1 = max(0, fx), min(sw, fx + fw)
                        my0, my1 = max(0, fy + fh // 2), min(sh_, fy + fh)
                        hy0, hy1 = max(0, fy), min(sh_, fy + fh)
                        m_roi = diff[my0:my1, x0:x1]
                        h_roi = diff[hy0:hy1, x0:x1]
                        m_score = float(m_roi.mean()) if m_roi.size else 0.0
                        h_score = float(h_roi.mean()) if h_roi.size else 0.0
                        score = (0.7 * m_score + 0.3 * h_score) * ae_boost
                        if score > best_m:
                            best_m = score
                            chosen = (fx, fy, fw, fh)
                cx = (chosen[0] + chosen[2] / 2.0) / sw
                cy = (chosen[1] + chosen[3] * 0.36) / sh_
                fw_n = chosen[2] / float(sw)
                # Jika posisi/ukuran wajah melompat drastis (wide -> close-up), paksa cut baru
                if shots[-1]["pts"] and (abs(cx - shots[-1]["pts"][-1][0]) >= 0.18 or (
                    shots[-1]["sizes"] and max(fw_n, shots[-1]["sizes"][-1]) / max(1e-4, min(fw_n, shots[-1]["sizes"][-1])) >= 1.6
                )):
                    shots[-1]["t1"] = t0_s
                    shots.append({"t0": t0_s, "t1": t1_s, "pts": [], "all_x": [], "sizes": []})
                shots[-1]["pts"].append((cx, cy))
                shots[-1]["sizes"].append(fw_n)
                shots[-1]["all_x"].extend([c1, c2])
            elif len(faces) == 1:
                fx, fy, fw, fh = faces[0]
                cx = (fx + fw / 2.0) / sw
                cy = (fy + fh * 0.36) / sh_
                fw_n = fw / float(sw)
                if shots[-1]["pts"] and (abs(cx - shots[-1]["pts"][-1][0]) >= 0.18 or (
                    shots[-1]["sizes"] and max(fw_n, shots[-1]["sizes"][-1]) / max(1e-4, min(fw_n, shots[-1]["sizes"][-1])) >= 1.6
                )):
                    shots[-1]["t1"] = t0_s
                    shots.append({"t0": t0_s, "t1": t1_s, "pts": [], "all_x": [], "sizes": []})
                shots[-1]["pts"].append((cx, cy))
                shots[-1]["sizes"].append(fw_n)
                shots[-1]["all_x"].append(cx)
            else:
                fb_pt = _subject_fallback_pt(cv2, small_bgr, small, prev_small, sw, sh_, is_cut)
                if fb_pt is not None:
                    if shots[-1]["fb_pts"] and abs(fb_pt[0] - shots[-1]["fb_pts"][-1][0]) >= 0.18:
                        shots[-1]["t1"] = t0_s
                        shots.append({"t0": t0_s, "t1": t1_s, "pts": [], "fb_pts": [], "all_x": [], "sizes": []})
                    shots[-1]["fb_pts"].append(fb_pt)

            prev_small = small

        cap.release()
        if mp_det is not None:
            try:
                mp_det.close()
            except Exception:
                pass
        if not shots:
            return None, False

        # --- PASS 2: Kunci 1 Median Anchor tetap per shot (tanpa drift) ---
        anchors = []  # [(anchor_x, anchor_y) atau None]
        for sh_item in shots:
            pts = sh_item["pts"] or sh_item.get("fb_pts") or []
            if pts:
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                ax = _median_no_outliers(xs)
                ay = _median_no_outliers(ys)
                # Jika shot ini punya 2 pembicara di kiri & kanan, hindari dead-center (0.42..0.58)
                l_pts = [p for p in pts if p[0] < 0.42]
                r_pts = [p for p in pts if p[0] > 0.58]
                if l_pts and r_pts and 0.42 <= ax <= 0.58:
                    win_pts = l_pts if len(l_pts) >= len(r_pts) else r_pts
                    ax = _median_no_outliers([p[0] for p in win_pts])
                    ay = _median_no_outliers([p[1] for p in win_pts])
                anchors.append((ax, max(0.22, min(0.70, ay))))
            else:
                anchors.append(None)

        # Warisi anchor dari shot valid terdekat untuk shot pendek tanpa wajah
        valid_idxs = [idx for idx, a in enumerate(anchors) if a is not None]
        if valid_idxs:
            for idx, a in enumerate(anchors):
                if a is None:
                    mid = (shots[idx]["t0"] + shots[idx]["t1"]) * 0.5
                    nearest = min(
                        valid_idxs,
                        key=lambda vi: abs(((shots[vi]["t0"] + shots[vi]["t1"]) * 0.5) - mid),
                    )
                    anchors[idx] = anchors[nearest]
        else:
            # Tidak ada wajah di seluruh klip: pakai sisi energi gerak terkuat (JANGAN 0.5 / 0.0 / 1.0)
            fb = (0.28, 0.40) if left_energy_sum >= right_energy_sum else (0.72, 0.40)
            anchors = [fb for _ in shots]

        # Kunci tepat di titik median wajah tiap shot (tanpa offset buatan)
        timeline = []
        for sh_item, (ax, ay) in zip(shots, anchors):
            lx = max(0.0, min(1.0, float(ax)))
            ly = max(0.0, min(1.0, float(ay)))
            lz = _headroom_zoom(ly)
            if timeline and abs(timeline[-1][1] - lx) < 0.03 and abs(timeline[-1][2] - ly) < 0.03:
                timeline[-1] = (sh_item["t1"], timeline[-1][1], timeline[-1][2], timeline[-1][3])
            else:
                timeline.append((sh_item["t1"], lx, ly, lz))

        last = timeline[-1]
        timeline[-1] = (dur, last[1], last[2], last[3])

        all_x_flat = [x for sh_item in shots for x in sh_item["all_x"]]
        duo = (duo_votes >= max(2, total // 3)) or (
            sum(1 for x in all_x_flat if x < 0.42) >= 2 and sum(1 for x in all_x_flat if x > 0.58) >= 2
        )
        return timeline, duo
    except Exception:
        return None, False


def face_track(video_path, start, end):
    """Kompatibilitas: return (x_norm, duo) posisi median wajah dominan."""
    timeline, duo = face_track_timeline(video_path, start, end)
    if not timeline:
        return None, False
    xs = sorted(float(item[1]) for item in timeline)
    return xs[len(xs) // 2], duo


# ---------- Deteksi jeda hening ----------

_SILENCE_NOISE = "-32dB"
_SILENCE_MIN = 1.2  # detik


def detect_silences(video_path, start=0.0, end=None):
    """Return [(start, end)] jeda hening > 1.2 dtk, relatif thd `start`."""
    dur = (end - start) if end else None
    cmd = ["ffmpeg", "-v", "info", "-ss", f"{max(0.0, start):.2f}",
           "-i", str(video_path)]
    if dur:
        cmd += ["-t", f"{dur:.2f}"]
    cmd += ["-af", f"silencedetect=noise={_SILENCE_NOISE}:d={_SILENCE_MIN}",
            "-f", "null", "-"]
    r = sh(cmd)
    out, cur = [], None
    for line in (r.stderr or "").splitlines():
        m = re.search(r"silence_start:\s*([\d.]+)", line)
        if m:
            cur = float(m.group(1))
            continue
        m = re.search(r"silence_end:\s*([\d.]+)", line)
        if m and cur is not None:
            if float(m.group(1)) - cur >= _SILENCE_MIN:
                out.append((round(cur, 2), round(float(m.group(1)), 2)))
            cur = None
    return out


def cut_silences(src, s, e, silences, dst):
    """Potong rentang jeda dari [s,e] — audio & video tetap sinkron.
    Return dst (atau None bila tidak ada yang dipotong)."""
    silences = sorted(silences)
    if not silences:
        return None
    keeps = []
    prev = 0.0
    for ss, se in silences:
        if ss - prev > 0.25:
            keeps.append((s + prev, s + ss))
        prev = se
    if (e - s) - prev > 0.25:
        keeps.append((s + prev, e))
    if not keeps:
        return None
    parts = []
    try:
        for i, (a, b) in enumerate(keeps):
            p = DATA / f"{dst.stem}_p{i}.mp4"
            sh(["ffmpeg", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}",
                "-i", str(src),
                "-vf", "setpts=PTS-STARTPTS", "-af", "asetpts=PTS-STARTPTS",
                "-avoid_negative_ts", "make_zero",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                str(p)])
            parts.append(p)
        lst = DATA / f"{dst.stem}_list.txt"
        lst.write_text("".join(f"file '{_ff_path(p)}'\n" for p in parts),
                       encoding="utf-8")
        sh(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
            "-c", "copy", str(dst)])
    finally:
        for p in parts:
            p.unlink(missing_ok=True)
        (DATA / f"{dst.stem}_list.txt").unlink(missing_ok=True)
    return dst


def shift_for_silences(items, silences):
    """Geser timestamp items (start,end,...) setelah jeda dipotong.
    items: list tuple yang 2 elemen pertamanya (start, end).
    Item yang seluruhnya berada dalam jeda yang dipotong -> dibuang."""
    if not silences:
        return items
    cuts = sorted(silences)

    def shift(t):
        removed = sum((se - ss) for ss, se in cuts if se <= t)
        # bila t di dalam jeda, jepit ke awal jeda
        for ss, se in cuts:
            if ss < t < se:
                removed += t - ss
                break
        return max(0.0, t - removed)

    out = []
    for s, e, *rest in items:
        ns, ne = shift(s), shift(e)
        if ne - ns >= 0.2:  # buang stub yang hancur oleh pemotongan
            out.append((ns, ne) + tuple(rest))
    return out


# ---------- Musik latar (ambient, bebas hak cipta) ----------

def music_pad():
    """Generate (sekali saja) loop pad ambient lembut — bebas hak cipta,
    dibuat lokal via ffmpeg."""
    p = DATA / "music_pad.wav"
    if p.exists() and p.stat().st_size > 10000:
        return p
    sh(["ffmpeg", "-y",
        "-f", "lavfi", "-i", "sine=frequency=110:duration=32",
        "-f", "lavfi", "-i", "sine=frequency=138.59:duration=32",
        "-f", "lavfi", "-i", "sine=frequency=164.81:duration=32",
        "-f", "lavfi", "-i", "sine=frequency=220:duration=32",
        "-filter_complex",
        "[0][1][2][3]amix=inputs=4:normalize=0,lowpass=f=900,"
        "tremolo=f=0.12:d=0.7,volume=0.32",
        "-t", "32", "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2",
        str(p)])
    return p


def _ff_path(p):
    """Escape path filesystem agar aman dipakai di dalam argumen filter ffmpeg.
    Di Windows, backslash dan titik-dua (C:) merusak parsing filter."""
    s = str(p).replace("\\", "/")
    return s.replace(":", "\\:").replace("'", "\\'")


def _ff_text(t):
    """Escape teks untuk filter FFmpeg (drawtext)."""
    return (str(t).replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")
            .replace("[", "\\[").replace("]", "\\]").replace(",", "\\,")
            .replace(";", "\\;"))


# ---------- Layout pro: split-screen gaming & blur background ----------

def _split_filter(side="left"):
    """Split-screen gaming 1080x1920: atas = gameplay (crop tengah),
    bawah = facecam dari sudut kiri/kanan bawah. side: left|right."""
    x = "0" if side == "left" else "(iw-ow)"
    return (
        "split=2[top][bot];"
        "[top]scale=1080:1344:force_original_aspect_ratio=increase,"
        "crop=1080:1344[topv];"
        f"[bot]crop=iw*0.5:ih*0.5:{x}:ih-oh,"
        "scale=1080:576:force_original_aspect_ratio=increase,"
        "crop=1080:576[botv];"
        "[topv][botv]vstack=inputs=2,format=yuv420p"
    )


def _podcast_split_filter(ow=1080, oh=1920):
    """Podcast Split-Screen Atas-Bawah 1080x1920:
    atas = pembicara kiri (zoom + headroom), bawah = pembicara kanan (zoom + headroom)."""
    half_h = oh // 2
    return (
        "split=2[left][right];"
        f"[left]crop=iw*0.48:ih*0.78:0:ih*0.20,"
        f"scale={ow}:{half_h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={ow}:{half_h}[topv];"
        f"[right]crop=iw*0.48:ih*0.78:iw*0.52:ih*0.20,"
        f"scale={ow}:{half_h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={ow}:{half_h}[botv];"
        "[topv][botv]vstack=inputs=2,format=yuv420p"
    )


def _blurbg_filter(ow=1080, oh=1920):
    """Portrait dengan latar blur: video utuh tetap terlihat tajam di tengah,
    sisi kiri-kanan diisi versi blur dari video yang sama."""
    return (
        "split=2[bg][fg];"
        f"[bg]scale={ow}:{oh}:force_original_aspect_ratio=increase,"
        f"crop={ow}:{oh},boxblur=20:5[bgv];"
        f"[fg]scale={ow}:-2[fgv];"
        "[bgv][fgv]overlay=(W-w)/2:(H-h)/2,format=yuv420p"
    )


WM_POSITIONS = ("top-left", "top-right", "bottom-left", "bottom-right")


def _wm_xy(pos, ow, oh, kind="text"):
    """Koordinat watermark. kind=text memakai tw/th, kind=image memakai w/h."""
    m = 28
    a, b = ("tw", "th") if kind == "text" else ("w", "h")
    return {
        "top-left": (f"{m}", f"{m}"),
        "top-right": (f"{ow}-{a}-{m}", f"{m}"),
        "bottom-left": (f"{m}", f"{oh}-{b}-{m}"),
        "bottom-right": (f"{ow}-{a}-{m}", f"{oh}-{b}-{m}"),
    }.get(pos, (f"{ow}-{a}-{m}", f"{m}"))


def _watermark_text_filter(text, pos="top-right", ow=1080, oh=1920):
    """Filter drawtext untuk watermark tulisan."""
    x, y = _wm_xy(pos, ow, oh, "text")
    font = _ff_path(FONTS_DIR / "DejaVuSans-Bold.ttf")
    return (
        f"drawtext=fontfile='{font}':text='{_ff_text(text)}':"
        f"fontsize=34:fontcolor=white@0.85:"
        f"borderw=1:bordercolor=black@0.6:x={x}:y={y}"
    )


def trim_clip_accurate(video_path, start, end, out_path):
    """Potong klip frame-accurate dengan reset PTS ke 0.00 detik agar A/V & subtitle 100% sinkron."""
    s = max(0.0, float(start))
    dur = max(1.0, float(end) - s)
    pre = max(0.0, s - 3.0)
    skip = s - pre
    cmd = ["ffmpeg", "-y"]
    if pre > 0:
        cmd += ["-ss", f"{pre:.3f}"]
    cmd += [
        "-i", str(video_path),
        "-ss", f"{skip:.3f}", "-t", f"{dur:.3f}",
        "-vf", "setpts=PTS-STARTPTS",
        "-af", "asetpts=PTS-STARTPTS",
        "-avoid_negative_ts", "make_zero",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        str(out_path),
    ]
    sh(cmd)
    return out_path


def render_clip(video_path, start, end, out_path, format="9:16",
                crop_position="center", ass_path=None,
                smart_x=None, smart_timeline=None, music=False, split=None, bg_blur=False,
                watermark_text=None, watermark_pos="top-right",
                watermark_image=None):
    """Render clip vertikal/persegi/landscape.
    Jika video_path sudah dipotong akurat (start==0.0), setpts=PTS-STARTPTS menjaga
    subtitle & audio terkunci tepat dari 0.00 detik."""
    if format not in FORMATS:
        format = "9:16"
    ow, oh, ratio = FORMATS[format]
    dur = max(1.0, end - start)
    already_trimmed = abs(float(start)) < 0.01
    pre = 0.0 if already_trimmed else max(0.0, start - 3.0)
    skip = 0.0 if already_trimmed else (start - pre)
    if watermark_pos not in WM_POSITIONS:
        watermark_pos = "top-right"

    # --- filter video dasar ---
    if split == "podcast" and format == "9:16":
        vf = _podcast_split_filter(ow, oh)
    elif split in ("left", "right") and format == "9:16":
        vf = _split_filter(split)
    elif bg_blur and format == "9:16":
        vf = _blurbg_filter(ow, oh)
    else:
        orig_size = _probe_video_size(video_path) if (smart_x is not None or smart_timeline) else None
        crop_f = _crop_filter(ratio, crop_position, smart_x=smart_x,
                              smart_timeline=smart_timeline, t_offset=0.0 if already_trimmed else skip,
                              orig_size=orig_size)
        vf = f"{crop_f},scale={ow}:{oh}:flags=lanczos"
    # Reset PTS ke 0.00 sebelum filter subtitles agar timestamp .ass 100% sinkron dengan audio
    vf = "setpts=PTS-STARTPTS," + vf
    if ass_path:
        vf += f",subtitles='{_ff_path(ass_path)}'"
        if FONTS_DIR.is_dir() and any(FONTS_DIR.iterdir()):
            vf += f":fontsdir='{_ff_path(FONTS_DIR)}'"
    if watermark_text and str(watermark_text).strip():
        vf += "," + _watermark_text_filter(str(watermark_text).strip(),
                                           watermark_pos, ow, oh)

    # --- input ---
    cmd = ["ffmpeg", "-y"]
    if not already_trimmed and pre > 0:
        cmd += ["-ss", f"{pre:.3f}"]
    cmd += ["-i", str(video_path)]
    n_in = 1
    if music:
        pad = music_pad()
        cmd += ["-stream_loop", "-1", "-i", str(pad)]
        n_in += 1
    wm_idx = None
    if watermark_image:
        cmd += ["-i", str(watermark_image)]
        wm_idx = n_in
        n_in += 1
    if not already_trimmed and skip > 0:
        cmd += ["-ss", f"{skip:.3f}"]
    cmd += ["-t", f"{dur:.3f}", "-avoid_negative_ts", "make_zero"]

    vcode = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
             "-pix_fmt", "yuv420p"]
    acode = ["-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]

    if wm_idx is not None or music:
        # filter_complex: video (+watermark overlay) & audio (ducking)
        fc = f"[0:v]{vf}[v0];"
        vmap = "[v0]"
        if wm_idx is not None:
            w = int(ow * 0.22)
            x, y = _wm_xy(watermark_pos, ow, oh, "image")
            fc += (f"[{wm_idx}:v]scale={w}:-1[wm];"
                   f"[v0][wm]overlay={x}:{y}:format=yuv420[vout];")
            vmap = "[vout]"
        if music:
            fc += (f"[1:a]volume=0.12,atrim=0:{dur:.2f}[m];"
                   "[m][0:a]sidechaincompress=threshold=0.04:ratio=5:"
                   "attack=250:release=900[d];"
                   "[0:a][d]amix=inputs=2:duration=first:dropout_transition=0[aout]")
            cmd += ["-filter_complex", fc,
                    "-map", vmap, "-map", "[aout]"] + vcode + acode + [str(out_path)]
        else:
            cmd += ["-filter_complex", fc,
                    "-map", vmap, "-map", "0:a?"] + vcode + acode + [str(out_path)]
    else:
        cmd += ["-vf", vf] + vcode + acode + [str(out_path)]
    sh(cmd)
    return out_path


# ---------- M6: Search Shorts & Kompilasi ----------

_SEARCH_CACHE: dict[tuple[str, int], tuple[float, list[dict]]] = {}
_SEARCH_CACHE_TTL = 600  # 10 menit


def _pick_thumbnail(entry, vid):
    thumbs = entry.get("thumbnails") or []
    if thumbs:
        # pilih resolusi menengah/tinggi yang valid
        for t in reversed(thumbs):
            u = (t or {}).get("url") or ""
            if u.startswith("http"):
                return u
    t = entry.get("thumbnail") or ""
    if t.startswith("http"):
        return t
    return f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"


def _parse_search_entries(entries, seen, out):
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        vid = (e.get("id") or "").strip()
        if not vid or vid in seen:
            continue
        if e.get("is_live") or e.get("live_status") in ("is_live", "is_upcoming"):
            continue
        raw_dur = e.get("duration")
        if raw_dur is None:
            continue
        try:
            dur = float(raw_dur)
        except (TypeError, ValueError):
            continue
        if dur < 5 or dur > 180:
            continue
        seen.add(vid)
        raw_url = (e.get("url") or e.get("webpage_url") or "").strip()
        if not raw_url.startswith("http"):
            raw_url = (
                f"https://www.youtube.com/shorts/{vid}"
                if dur <= 60
                else f"https://www.youtube.com/watch?v={vid}"
            )
        out.append({
            "video_id": vid,
            "title": (e.get("title") or "Tanpa Judul").strip(),
            "channel": (e.get("channel") or e.get("uploader") or "YouTube").strip(),
            "duration": int(round(dur)),
            "view_count": int(e.get("view_count") or 0),
            "thumbnail": _pick_thumbnail(e, vid),
            "url": raw_url,
        })


def _extract_search_target(target, playlistend=25):
    def run(ydl):
        return ydl.extract_info(target, download=False)

    def make_opts(b, s="default"):
        # Gunakan stealth (player_client android) secara default untuk search
        strat = "stealth" if (b is None and s == "default") else s
        return {
            **_base_opts(b, strat),
            "extract_flat": True,
            "skip_download": True,
            "playlistend": playlistend,
        }

    return _with_cookie_fallback(make_opts, run)


def search_shorts(query: str, max_results: int = 12) -> list[dict]:
    """Cari video pendek/Short YouTube via yt-dlp tanpa YouTube Data API.
    Filter 5-180 detik, buang live/tanpa durasi, cache 10 menit per kata kunci."""
    q = (query or "").strip()
    if not q:
        return []
    n = max(1, min(int(max_results or 12), 25))
    ckey = (q.lower(), n)
    now = time.time()
    cached = _SEARCH_CACHE.get(ckey)
    if cached and (now - cached[0]) < _SEARCH_CACHE_TTL:
        return [dict(x) for x in cached[1]]

    seen: set[str] = set()
    items: list[dict] = []

    # 1) ytsearchN standar (player_client android)
    n_fetch = min(max(n * 2, 20), 30)
    try:
        res = _extract_search_target(f"ytsearch{n_fetch}:{q}", playlistend=n_fetch)
        _parse_search_entries((res or {}).get("entries"), seen, items)
    except Exception:
        pass

    # 2) Filter durasi pendek YouTube (<4 menit) bila hasil Short <=60s masih kurang
    short_cnt = sum(1 for x in items if x["duration"] <= 60)
    if short_cnt < min(n, 8) or len(items) < n:
        q_enc = urllib.parse.quote(q)
        for sp in ("EgQQARgB", "EgIYAQ%3D%3D"):
            try:
                url = f"https://www.youtube.com/results?search_query={q_enc}&sp={sp}"
                res = _extract_search_target(url, playlistend=25)
                _parse_search_entries((res or {}).get("entries"), seen, items)
            except Exception:
                pass
            if sum(1 for x in items if x["duration"] <= 60) >= min(n, 8) and len(items) >= n:
                break

    # Prioritaskan Short <= 60 detik di atas klip 61-180 detik
    items.sort(key=lambda x: 0 if x["duration"] <= 60 else 1)
    result = items[:n]
    _SEARCH_CACHE[ckey] = (now, [dict(x) for x in result])
    return result


def normalize_and_concat(clips: list[dict], out_path: Path, progress_cb=None) -> Path:
    """Normalisasi setiap klip ke 1080x1920 30fps yuv420p + AAC 48kHz stereo 128k,
    lalu gabungkan memakai FFmpeg concat demuxer (-c copy). Bersihkan temp files."""
    if not clips:
        raise ValueError("Daftar klip kosong.")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = DATA / f"comp_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    vf = (
        "scale=1080:1920:force_original_aspect_ratio=decrease,"
        "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p"
    )
    norm_files: list[Path] = []
    total = len(clips)
    try:
        for idx, item in enumerate(clips):
            if progress_cb:
                progress_cb(idx, total, f"Menormalisasi klip {idx + 1}/{total}...")
            src = Path(item["path"])
            start = max(0.0, float(item.get("start") or 0))
            end = item.get("end")
            meta = probe_video(src)
            norm = tmp_dir / f"norm_{idx:02d}.mp4"
            cmd = ["ffmpeg", "-y"]
            if start > 0:
                cmd += ["-ss", f"{start:.3f}"]
            cmd += ["-i", str(src)]
            has_audio = bool(meta.get("has_audio"))
            if not has_audio:
                cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000", "-shortest"]
            if end is not None and float(end) > start:
                cmd += ["-t", f"{float(end) - start:.3f}"]
            if not has_audio:
                cmd += ["-map", "0:v:0", "-map", "1:a:0"]
            else:
                cmd += ["-map", "0:v:0", "-map", "0:a:0"]
            cmd += [
                "-vf", vf,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p", "-r", "30",
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart",
                str(norm),
            ]
            sh(cmd)
            norm_files.append(norm)

        if progress_cb:
            progress_cb(total, total, "Menggabungkan semua klip menjadi 1 video...")
        list_file = tmp_dir / "concat.txt"
        lines = []
        for nf in norm_files:
            escaped = nf.resolve().as_posix().replace("'", "'\\''")
            lines.append(f"file '{escaped}'")
        list_file.write_text("\n".join(lines), encoding="utf-8")

        sh([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file), "-c", "copy", "-movflags", "+faststart",
            str(out_path),
        ])
        return out_path
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------- M8b: Render Video Fakta & Headline ----------

def _download_asset(url: str, dst_stem: Path, default_ext: str = ".jpg") -> Path | None:
    u = (url or "").strip()
    if not u.startswith("http"):
        return None
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "ClipKuAI/3.0"})
        with urllib.request.urlopen(req, timeout=18) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            ext = default_ext
            if "mp4" in ctype or ".mp4" in u.lower():
                ext = ".mp4"
            elif "png" in ctype or ".png" in u.lower():
                ext = ".png"
            elif "webp" in ctype or ".webp" in u.lower():
                ext = ".webp"
            elif "jpeg" in ctype or "jpg" in ctype:
                ext = ".jpg"
            out = dst_stem.with_suffix(ext)
            out.write_bytes(r.read())
            if out.stat().st_size > 256:
                return out
            out.unlink(missing_ok=True)
    except Exception:
        pass
    return None


def render_fact_video(segments: list[dict], out_path: Path, title: str = "Video Fakta", progress_cb=None) -> dict:
    """Render video vertikal 9:16 (1080x1920, 30fps) dari beberapa segmen (±5 detik/segmen):
    - Latar belakang footage bebas lisensi (video crop/scale atau gambar zoompan)
    - Kartu Headline Berita (OG Image/Screenshot + Judul + Sumber) atau Kartu Fakta burned-in
    - Atribusi sumber & tanggal wajib di bagian bawah."""
    if not segments:
        raise ValueError("Minimal 1 segmen diperlukan untuk membuat Video Fakta.")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = DATA / f"fact_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    font_cand = FONTS_DIR / "DejaVuSans-Bold.ttf"
    font_reg = FONTS_DIR / "DejaVuSans.ttf"
    f_bold = f"fontfile='{font_cand.resolve().as_posix().replace(':', chr(92) + ':')}':" if font_cand.exists() else ""
    f_norm = f"fontfile='{font_reg.resolve().as_posix().replace(':', chr(92) + ':')}':" if font_reg.exists() else f_bold

    seg_files: list[Path] = []
    n = len(segments)
    try:
        for idx, seg in enumerate(segments):
            if progress_cb:
                progress_cb(12 + int((idx / n) * 76), f"Merender segmen {idx + 1}/{n}...")
            seg_dur = max(3.0, min(10.0, float(seg.get("duration") or 5.0)))
            stype = (seg.get("type") or "fact").strip().lower()
            main_text = (seg.get("text") or title or "").strip()
            source_lbl = (seg.get("source_label") or "Sumber: Media Publik").strip()
            lic_lbl = (seg.get("license_label") or "").strip()
            src_plat = (seg.get("source_platform") or "").strip()

            bg_url = (seg.get("footage_url") or "").strip()
            bg_type = (seg.get("footage_type") or "image").strip().lower()
            bg_path = _download_asset(bg_url, tmp_dir / f"bg_{idx}", ".mp4" if bg_type == "video" else ".jpg") if bg_url else None

            card_img: Path | None = None
            if seg.get("screenshot_path") and Path(seg["screenshot_path"]).exists():
                card_img = Path(seg["screenshot_path"])
            elif seg.get("og_image_url"):
                card_img = _download_asset(seg["og_image_url"], tmp_dir / f"card_{idx}", ".jpg")

            cmd = ["ffmpeg", "-y"]
            if bg_path and bg_path.suffix.lower() in (".mp4", ".mov", ".webm"):
                cmd += ["-stream_loop", "-1", "-i", str(bg_path)]
                bg_vf = (
                    "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
                    "crop=1080:1920,setsar=1,fps=30,eq=brightness=-0.18,format=yuv420p[bg]"
                )
            elif bg_path:
                cmd += ["-loop", "1", "-framerate", "30", "-i", str(bg_path)]
                n_frames = max(90, int(seg_dur * 30))
                bg_vf = (
                    "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
                    "crop=1080:1920,setsar=1,"
                    f"zoompan=z='1+0.07*on/{n_frames}':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
                    "eq=brightness=-0.18,format=yuv420p[bg]"
                )
            else:
                cmd += ["-f", "lavfi", "-i", f"color=c=#0B0F17:s=1080x1920:r=30:d={seg_dur:.2f}"]
                bg_vf = "[0:v]format=yuv420p[bg]"

            fc_parts = [bg_vf]
            cur_v = "[bg]"

            if card_img is not None:
                cmd += ["-loop", "1", "-framerate", "30", "-i", str(card_img)]
                # Kartu backdrop + gambar headline/screenshot
                fc_parts.append(
                    f"{cur_v}drawbox=x=60:y=220:w=960:h=1180:color=0x121826@0.86:t=fill[cbox];"
                    "[1:v]scale=900:540:force_original_aspect_ratio=decrease,setsar=1[cimg];"
                    "[cbox][cimg]overlay=(W-w)/2:260[with_img]"
                )
                cur_v = "[with_img]"
                txt_y = 850
                wrap_w = 28
                fsize = 44
            else:
                fc_parts.append(
                    f"{cur_v}drawbox=x=60:y=460:w=960:h=820:color=0x121826@0.86:t=fill[fbox]"
                )
                cur_v = "[fbox]"
                txt_y = 560
                wrap_w = 27
                fsize = 46

            # Badge tipe segmen (HEADLINE / FAKTA)
            badge_txt = "HEADLINE BERITA" if stype in ("headline", "screenshot") else f"FAKTA #{idx + 1}"
            badge_tf = tmp_dir / f"badge_{idx}.txt"
            badge_tf.write_text(badge_txt, encoding="utf-8")
            badge_esc = badge_tf.resolve().as_posix().replace(":", "\\:")

            wrapped_main = textwrap.fill(main_text, width=wrap_w)
            main_tf = tmp_dir / f"main_{idx}.txt"
            main_tf.write_text(wrapped_main, encoding="utf-8")
            main_esc = main_tf.resolve().as_posix().replace(":", "\\:")

            attr_lines = [textwrap.fill(source_lbl, width=42)]
            if lic_lbl and src_plat:
                attr_lines.append(f"Latar: {src_plat} ({lic_lbl})")
            attr_tf = tmp_dir / f"attr_{idx}.txt"
            attr_tf.write_text("\n".join(attr_lines), encoding="utf-8")
            attr_esc = attr_tf.resolve().as_posix().replace(":", "\\:")

            badge_y = 175 if card_img is not None else 485
            fc_parts.append(
                f"{cur_v}"
                f"drawtext={f_bold}textfile='{badge_esc}':reload=0:fontsize=28:fontcolor=#93C5FD:"
                f"box=1:boxcolor=0x2563EB@0.85:boxborderw=10:x=84:y={badge_y},"
                f"drawtext={f_bold}textfile='{main_esc}':reload=0:fontsize={fsize}:fontcolor=white:"
                f"line_spacing=12:x=(w-text_w)/2:y={txt_y},"
                f"drawtext={f_norm}textfile='{attr_esc}':reload=0:fontsize=26:fontcolor=#E2E8F0:"
                f"box=1:boxcolor=0x090D16@0.80:boxborderw=12:x=(w-text_w)/2:y=h-220[vout]"
            )

            # Audio senyap 48kHz stereo agar MP4 selalu valid untuk pemutar & concat
            cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
            aud_idx = 2 if card_img is not None else 1

            seg_out = tmp_dir / f"seg_{idx:02d}.mp4"
            cmd += [
                "-t", f"{seg_dur:.2f}",
                "-filter_complex", ";".join(fc_parts),
                "-map", "[vout]", "-map", f"{aud_idx}:a:0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p", "-r", "30",
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart",
                str(seg_out),
            ]
            sh(cmd)
            seg_files.append(seg_out)

        if progress_cb:
            progress_cb(90, "Menggabungkan semua segmen Video Fakta...")
        list_file = tmp_dir / "fact_concat.txt"
        lines = [f"file '{sf.resolve().as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for sf in seg_files]
        list_file.write_text("\n".join(lines), encoding="utf-8")
        sh([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file), "-c", "copy", "-movflags", "+faststart",
            str(out_path),
        ])
        meta = probe_video(out_path)
        return {
            "file": out_path.name,
            "duration": round(float(meta.get("duration") or 0), 2),
            "width": int(meta.get("width") or 1080),
            "height": int(meta.get("height") or 1920),
            "n_segments": n,
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------- NLE Multi-Track Compositing (Cut/Merge + Overlay PIP + Custom Text + ASS) ----------

_NLE_FONT_MAP = {
    "montserrat": "Montserrat-Bold.ttf",
    "anton": "Anton-Regular.ttf",
    "bebas neue": "BebasNeue-Regular.ttf",
    "oswald": "Oswald-Bold.ttf",
    "poppins": "Poppins-Bold.ttf",
    "playfair display": "PlayfairDisplay-Bold.ttf",
    "bangers": "Bangers-Regular.ttf",
    "jetbrains mono": "JetBrainsMono-Bold.ttf",
    "cinzel": "Cinzel-Bold.ttf",
    "plus jakarta sans": "PlusJakartaSans-Bold.ttf",
    "inter": "PlusJakartaSans-Bold.ttf",
}


def _resolve_nle_font(font_name: str | None) -> Path:
    key = (font_name or "").strip().lower()
    fname = _NLE_FONT_MAP.get(key)
    if fname:
        p = FONTS_DIR / fname
        if p.exists() and p.stat().st_size > 1000:
            return p
    for cand in (
        FONTS_DIR / "DejaVuSans-Bold.ttf",
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ):
        if cand.exists():
            return cand
    return FONTS_DIR / "DejaVuSans-Bold.ttf"


def _norm_coord(v, default=0.5):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if f > 1.5:
        f = f / 100.0
    return max(0.02, min(0.98, f))


def _norm_opacity(v, default=1.0):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if f > 1.5:
        f = f / 100.0
    return max(0.05, min(1.0, f))


def render_nle_timeline(
    video_path: Path,
    out_path: Path,
    video_segments: list[dict],
    overlays: list[dict] | None = None,
    text_layers: list[dict] | None = None,
    format: str = "9:16",
    crop_position: str = "center",
    ass_path: Path | None = None,
    smart_x=None,
    music: bool = False,
    split: str | None = None,
    bg_blur: bool = False,
    watermark_text: str | None = None,
    watermark_pos: str = "top-right",
    progress_cb=None,
) -> dict:
    """Render NLE Multi-Track secara presisi:
    1) Potong & gabung video_segments + framing -> base_video (1080x1920/rasio terpilih, 30fps, yuv420p, AAC 48kHz).
    2) Komposisi Overlay PIP (image/video, scale, opacity, enable='between(t,s,e)').
    3) Render Custom Text Layers (font .ttf lokal, stroke, bg pill, koordinat) + Auto-Subtitle .ass."""
    if format not in FORMATS:
        format = "9:16"
    ow, oh, ratio = FORMATS[format]
    overlays = list(overlays or [])
    text_layers = list(text_layers or [])
    if not video_segments:
        raise ValueError("Minimal 1 segmen video diperlukan.")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = DATA / f"nle_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    try:
        # --- Tahap 1: Potong & Gabung Segmen Video + Framing ---
        if split == "podcast" and format == "9:16":
            base_vf = _podcast_split_filter(ow, oh)
        elif split in ("left", "right") and format == "9:16":
            base_vf = _split_filter(split)
        elif bg_blur and format == "9:16":
            base_vf = _blurbg_filter(ow, oh)
        else:
            orig_size = _probe_video_size(video_path) if smart_x is not None else None
            crop_f = _crop_filter(ratio, crop_position, smart_x=smart_x, orig_size=orig_size)
            base_vf = f"{crop_f},scale={ow}:{oh}:flags=lanczos"

        seg_clips: list[Path] = []
        n_seg = len(video_segments)
        src_meta = probe_video(video_path)
        src_has_audio = bool(src_meta.get("has_audio"))

        for idx, seg in enumerate(video_segments):
            if progress_cb:
                progress_cb(18 + int((idx / max(1, n_seg)) * 32), f"Memotong segmen {idx + 1}/{n_seg} (presisi frame)...")
            s = max(0.0, float(seg.get("start") or seg.get("sourceStart") or 0))
            e = float(seg.get("end") or seg.get("sourceEnd") or (s + 1.0))
            dur = max(0.2, e - s)
            pre = max(0.0, s - 2.0)
            skip = s - pre
            seg_out = tmp_dir / f"seg_{idx:02d}.mp4"
            vf = f"setpts=PTS-STARTPTS,{base_vf},setsar=1,fps=30,format=yuv420p"

            cmd = ["ffmpeg", "-y"]
            if pre > 0:
                cmd += ["-ss", f"{pre:.3f}"]
            cmd += ["-i", str(video_path)]
            if not src_has_audio:
                cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000", "-shortest"]
            cmd += ["-ss", f"{skip:.3f}", "-t", f"{dur:.3f}", "-vf", vf]
            if src_has_audio:
                cmd += ["-af", "asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo"]
                cmd += ["-map", "0:v:0", "-map", "0:a:0"]
            else:
                cmd += ["-map", "0:v:0", "-map", "1:a:0"]
            cmd += [
                "-avoid_negative_ts", "make_zero",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-pix_fmt", "yuv420p", "-r", "30",
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                str(seg_out),
            ]
            sh(cmd)
            seg_clips.append(seg_out)

        base_vid = tmp_dir / "base_merged.mp4"
        if len(seg_clips) == 1:
            base_vid = seg_clips[0]
        else:
            if progress_cb:
                progress_cb(52, "Menggabungkan segmen video...")
            list_file = tmp_dir / "nle_concat.txt"
            lines = [f"file '{sc.resolve().as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for sc in seg_clips]
            list_file.write_text("\n".join(lines), encoding="utf-8")
            sh(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(base_vid)])

        total_dur = float(probe_video(base_vid).get("duration") or 1.0)

        # --- Tahap 2 & 3: Komposisi Overlay PIP + Auto-Subtitle .ass + Custom Text ---
        if progress_cb:
            progress_cb(65, "Menyusun layer Overlay & Teks Kustom...")

        cmd = ["ffmpeg", "-y", "-i", str(base_vid)]
        n_in = 1
        music_idx = None
        if music:
            pad = music_pad()
            cmd += ["-stream_loop", "-1", "-i", str(pad)]
            music_idx = n_in
            n_in += 1

        valid_overlays: list[tuple[int, dict]] = []
        for ov in overlays:
            fpath = Path(str(ov.get("file_path") or ""))
            if not fpath.exists() or not fpath.is_file():
                continue
            otype = (ov.get("type") or ov.get("media_type") or "image").lower()
            if otype == "video":
                cmd += ["-stream_loop", "-1", "-i", str(fpath)]
            else:
                cmd += ["-loop", "1", "-framerate", "30", "-i", str(fpath)]
            valid_overlays.append((n_in, ov))
            n_in += 1

        fc_parts: list[str] = []
        cur_v = "[0:v]"

        # Overlay chain
        for idx, (in_idx, ov) in enumerate(valid_overlays):
            st = max(0.0, float(ov.get("start") or 0.0))
            en = min(total_dur, float(ov.get("end") or total_dur))
            if en <= st:
                continue
            x_n = _norm_coord(ov.get("x"), 0.5)
            y_n = _norm_coord(ov.get("y"), 0.3)
            sc = max(0.15, min(3.5, float(ov.get("scale") or 1.0)))
            op = _norm_opacity(ov.get("opacity"), 1.0)
            target_w = max(48, int(round(ow * 0.36 * sc)))
            if target_w % 2 == 1:
                target_w += 1
            px = int(round(x_n * ow))
            py = int(round(y_n * oh))
            ov_lbl = f"[ov{idx}]"
            out_lbl = f"[vov{idx}]"
            fc_parts.append(
                f"[{in_idx}:v]scale={target_w}:-2,format=rgba,colorchannelmixer=aa={op:.2f}{ov_lbl};"
                f"{cur_v}{ov_lbl}overlay=x={px}-w/2:y={py}-h/2:enable='between(t,{st:.3f},{en:.3f})'{out_lbl}"
            )
            cur_v = out_lbl

        # Auto-Subtitle (.ass)
        post_filters: list[str] = []
        if ass_path and Path(ass_path).exists():
            sub_f = f"subtitles='{_ff_path(ass_path)}'"
            if FONTS_DIR.is_dir() and any(FONTS_DIR.iterdir()):
                sub_f += f":fontsdir='{_ff_path(FONTS_DIR)}'"
            post_filters.append(sub_f)

        # Custom Text Layers (drawtext dengan font .ttf lokal)
        for idx, tl in enumerate(text_layers):
            txt_val = str(tl.get("text") or "").strip()
            if not txt_val:
                continue
            st = max(0.0, float(tl.get("start") or 0.0))
            en = min(total_dur, float(tl.get("end") or total_dur))
            if en <= st:
                continue
            font_p = _resolve_nle_font(tl.get("font"))
            tf = tmp_dir / f"txt_{idx}.txt"
            tf.write_text(txt_val, encoding="utf-8")
            tf_esc = _ff_path(tf)
            fp_esc = _ff_path(font_p)

            raw_fs = float(tl.get("font_size") or tl.get("size") or 36)
            sc = max(0.25, min(3.5, float(tl.get("scale") or 1.0)))
            # Skala ukuran font proporsional ke kanvas 1920px
            fs = max(24, min(220, int(round(raw_fs * (oh / 720.0) * sc))))
            color = (tl.get("color") or "#FFFFFF").strip()
            op = _norm_opacity(tl.get("opacity"), 1.0)
            sw = max(0.0, float(tl.get("stroke_width") if tl.get("stroke_width") is not None else (tl.get("strokeW") or 2)))
            sc_col = (tl.get("stroke_color") or tl.get("strokeColor") or "#000000").strip()
            bg_col = (tl.get("bg_color") or tl.get("bg") or "").strip()

            x_n = _norm_coord(tl.get("x"), 0.5)
            y_n = _norm_coord(tl.get("y"), 0.7)
            px = int(round(x_n * ow))
            py = int(round(y_n * oh))

            dt = (
                f"drawtext=fontfile='{fp_esc}':textfile='{tf_esc}':reload=0:"
                f"fontsize={fs}:fontcolor={color}@{op:.2f}:"
                f"borderw={sw * 2:.1f}:bordercolor={sc_col}@{op:.2f}:"
                f"x={px}-text_w/2:y={py}-text_h/2:"
                f"enable='between(t,{st:.3f},{en:.3f})'"
            )
            if bg_col and bg_col.lower() != "transparent":
                dt += f":box=1:boxcolor={bg_col}@0.90:boxborderw=14"
            post_filters.append(dt)

        if watermark_text and str(watermark_text).strip():
            post_filters.append(_watermark_text_filter(str(watermark_text).strip(), watermark_pos, ow, oh))

        if post_filters:
            fc_parts.append(f"{cur_v}{','.join(post_filters)},format=yuv420p[vout]")
            vmap = "[vout]"
        elif fc_parts:
            fc_parts.append(f"{cur_v}format=yuv420p[vout]")
            vmap = "[vout]"
        else:
            vmap = None

        if music_idx is not None:
            fc_parts.append(
                f"[{music_idx}:a]volume=0.12,atrim=0:{total_dur:.2f}[m];"
                "[m][0:a]sidechaincompress=threshold=0.04:ratio=5:attack=250:release=900[d];"
                "[0:a][d]amix=inputs=2:duration=first:dropout_transition=0[aout]"
            )
            amap = "[aout]"
        else:
            amap = "0:a"

        if progress_cb:
            progress_cb(82, "Merender video akhir NLE...")

        if fc_parts:
            cmd += ["-filter_complex", ";".join(fc_parts)]
            if vmap:
                cmd += ["-map", vmap]
            else:
                cmd += ["-map", "0:v:0"]
            cmd += ["-map", amap]
        else:
            cmd += ["-map", "0:v:0", "-map", "0:a:0"]

        cmd += [
            "-t", f"{total_dur:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart",
            str(out_path),
        ]
        sh(cmd)
        meta = probe_video(out_path)
        return {
            "file": out_path.name,
            "duration": round(float(meta.get("duration") or total_dur), 2),
            "width": int(meta.get("width") or ow),
            "height": int(meta.get("height") or oh),
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------- M7: Album Mode (Loop Video / Cover + Musik Full Album) ----------

def probe_audio(audio_path) -> dict:
    """Baca metadata file audio via ffprobe -> dict(duration, sample_rate, channels)."""
    r = sh([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", str(audio_path),
    ])
    data = json.loads(r.stdout or "{}")
    fmt = data.get("format") or {}
    streams = data.get("streams") or []
    astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not astream:
        raise ValueError("File tidak memiliki stream audio yang valid.")
    dur = 0.0
    for cand in (fmt.get("duration"), astream.get("duration")):
        try:
            if cand and float(cand) > 0:
                dur = float(cand)
                break
        except (TypeError, ValueError):
            pass
    if dur <= 0:
        raise ValueError("Durasi audio tidak terbaca.")
    return {
        "duration": dur,
        "sample_rate": int(astream.get("sample_rate") or 48000),
        "channels": int(astream.get("channels") or 2),
    }


def _fmt_ts(sec: float, force_hours: bool = False) -> str:
    sec = max(0, int(round(sec)))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    if h > 0 or force_hours:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def render_album(
    visual_path: Path,
    visual_type: str,
    tracks: list[dict],
    out_path: Path,
    album_title: str = "Album Musik",
    fmt: str = "16:9",
    crossfade: float = 2.0,
    show_titles: bool = True,
    progress_cb=None,
) -> dict:
    """Gabungkan banyak lagu menjadi 1 track album (AAC 48kHz stereo 192k,
    opsional crossfade 2 dtk + fade in/out 1 dtk, TANPA auto-ducking),
    loop video pendek atau gambar diam + zoompan halus, overlay drawtext judul lagu,
    dan tulis file *_tracklist.txt."""
    if not tracks:
        raise ValueError("Daftar lagu kosong.")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tracklist_path = out_path.with_name(f"{out_path.stem}_tracklist.txt")
    tmp_dir = DATA / f"album_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    w, h = (1080, 1920) if fmt == "9:16" else (1920, 1080)
    try:
        # 1) Probe durasi eksak tiap lagu memakai ffprobe
        if progress_cb:
            progress_cb(12, "Memeriksa durasi eksak setiap lagu...")
        probed: list[dict] = []
        for t in tracks:
            p = Path(t["path"])
            meta = probe_audio(p)
            probed.append({
                "path": p,
                "title": (t.get("title") or p.stem).strip() or "Lagu",
                "duration": float(meta["duration"]),
            })

        # 2) Hitung waktu mulai kumulatif untuk tracklist & drawtext
        n = len(probed)
        cf_val = max(0.0, float(crossfade or 0.0))
        start_times: list[float] = [0.0]
        actual_cfs: list[float] = []
        for i in range(n - 1):
            if cf_val > 0:
                cf_i = min(cf_val, probed[i]["duration"] * 0.35, probed[i + 1]["duration"] * 0.35)
                cf_i = round(max(0.0, cf_i), 3)
            else:
                cf_i = 0.0
            actual_cfs.append(cf_i)
            start_times.append(start_times[-1] + probed[i]["duration"] - cf_i)
        est_total = start_times[-1] + probed[-1]["duration"]

        # 3) Gabungkan audio (tanpa auto-ducking) -> joined_audio.m4a (AAC 48kHz stereo 192k)
        if progress_cb:
            progress_cb(28, f"Menggabungkan {n} lagu menjadi audio album...")
        joined_audio = tmp_dir / "joined_audio.m4a"
        fade_out_st = max(0.0, est_total - 1.0)

        if n == 1:
            af = (
                "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"afade=t=in:st=0:d=1,afade=t=out:st={fade_out_st:.3f}:d=1"
            )
            sh([
                "ffmpeg", "-y", "-i", str(probed[0]["path"]),
                "-vn", "-af", af,
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(joined_audio),
            ])
        elif cf_val > 0:
            cmd = ["ffmpeg", "-y"]
            fc_parts = []
            for i, tr in enumerate(probed):
                cmd += ["-i", str(tr["path"])]
                fc_parts.append(
                    f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]"
                )
            prev = "[a0]"
            for i in range(1, n):
                cf_i = actual_cfs[i - 1]
                out_lbl = f"[m{i}]" if i < n - 1 else "[ajoin]"
                if cf_i > 0.05:
                    fc_parts.append(f"{prev}[a{i}]acrossfade=d={cf_i:.3f}:c1=tri:c2=tri{out_lbl}")
                else:
                    fc_parts.append(f"{prev}[a{i}]concat=n=2:v=0:a=1{out_lbl}")
                prev = out_lbl
            fc_parts.append(
                f"[ajoin]afade=t=in:st=0:d=1,afade=t=out:st={fade_out_st:.3f}:d=1[aout]"
            )
            cmd += [
                "-filter_complex", ";".join(fc_parts),
                "-map", "[aout]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(joined_audio),
            ]
            sh(cmd)
        else:
            # Tanpa crossfade: normalisasi tiap lagu ke WAV 48kHz stereo lalu concat demuxer
            wav_list = tmp_dir / "audio_concat.txt"
            wav_lines = []
            for i, tr in enumerate(probed):
                wp = tmp_dir / f"aud_{i:02d}.wav"
                sh([
                    "ffmpeg", "-y", "-i", str(tr["path"]),
                    "-vn", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(wp),
                ])
                esc_p = wp.resolve().as_posix().replace("'", "'\\''")
                wav_lines.append(f"file '{esc_p}'")
            wav_list.write_text("\n".join(wav_lines), encoding="utf-8")
            af = f"afade=t=in:st=0:d=1,afade=t=out:st={fade_out_st:.3f}:d=1"
            sh([
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(wav_list),
                "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(joined_audio),
            ])

        total_audio = float(probe_audio(joined_audio)["duration"])

        # 4) Bangun video visual (loop video atau gambar diam + zoompan halus) + drawtext
        if progress_cb:
            progress_cb(52, "Merender video album & menyinkronkan audio...")

        cmd = ["ffmpeg", "-y"]
        if visual_type == "image":
            cmd += ["-loop", "1", "-framerate", "30", "-i", str(visual_path)]
            # Scale+pad ke target resolusi dulu agar zoompan berjalan cepat & tajam
            vf_parts = [
                f"scale={w}:{h}:force_original_aspect_ratio=decrease",
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
                "setsar=1",
                f"zoompan=z='1+0.08*abs(sin(on*0.004))':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={w}x{h}:fps=30",
                "format=yuv420p",
            ]
        else:
            cmd += ["-stream_loop", "-1", "-i", str(visual_path)]
            vf_parts = [
                f"scale={w}:{h}:force_original_aspect_ratio=decrease",
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2",
                "setsar=1",
                "fps=30",
                "format=yuv420p",
            ]

        if show_titles:
            font_cand = FONTS_DIR / "DejaVuSans-Bold.ttf"
            font_opt = ""
            if font_cand.exists():
                fp_esc = font_cand.resolve().as_posix().replace(":", "\\:")
                font_opt = f"fontfile='{fp_esc}':"
            fsize = 38 if w >= 1920 else 30
            for i, tr in enumerate(probed):
                st_t = start_times[i]
                en_t = min(total_audio, st_t + 5.0)
                if en_t <= st_t:
                    continue
                tf = tmp_dir / f"title_{i:02d}.txt"
                tf.write_text(tr["title"], encoding="utf-8")
                tf_esc = tf.resolve().as_posix().replace(":", "\\:")
                vf_parts.append(
                    f"drawtext={font_opt}textfile='{tf_esc}':reload=0:"
                    f"fontsize={fsize}:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=12:"
                    f"x=48:y=h-th-48:enable='between(t,{st_t:.3f},{en_t:.3f})'"
                )

        cmd += [
            "-i", str(joined_audio),
            "-t", f"{total_audio:.3f}",
            "-vf", ",".join(vf_parts),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(out_path),
        ]
        sh(cmd)

        # 5) Tulis file *_tracklist.txt berdasarkan waktu kumulatif ffprobe
        if progress_cb:
            progress_cb(92, "Menulis file tracklist.txt...")
        use_hours = total_audio >= 3600
        tl_lines = [f"{album_title}", ""]
        for i, tr in enumerate(probed):
            tl_lines.append(f"{_fmt_ts(start_times[i], force_hours=use_hours)} {tr['title']}")
        tracklist_path.write_text("\n".join(tl_lines) + "\n", encoding="utf-8")

        vmeta = probe_video(out_path)
        return {
            "file": out_path.name,
            "tracklist_file": tracklist_path.name,
            "duration": float(vmeta.get("duration") or total_audio),
            "width": int(vmeta.get("width") or w),
            "height": int(vmeta.get("height") or h),
            "track_starts": [round(x, 3) for x in start_times],
            "tracks": [{"title": t["title"], "duration": round(t["duration"], 3)} for t in probed],
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------- M8b: Render Video Fakta & Headline ----------

def _download_asset(url: str, dst_stem: Path, default_ext: str = ".jpg") -> Path | None:
    u = (url or "").strip()
    if not u.startswith("http"):
        return None
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "ClipKuAI/3.0"})
        with urllib.request.urlopen(req, timeout=18) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            ext = default_ext
            if "mp4" in ctype or ".mp4" in u.lower():
                ext = ".mp4"
            elif "png" in ctype or ".png" in u.lower():
                ext = ".png"
            elif "webp" in ctype or ".webp" in u.lower():
                ext = ".webp"
            elif "jpeg" in ctype or "jpg" in ctype:
                ext = ".jpg"
            out = dst_stem.with_suffix(ext)
            out.write_bytes(r.read())
            if out.stat().st_size > 256:
                return out
            out.unlink(missing_ok=True)
    except Exception:
        pass
    return None


def render_fact_video(segments: list[dict], out_path: Path, title: str = "Video Fakta", progress_cb=None) -> dict:
    """Render video vertikal 9:16 (1080x1920, 30fps) dari beberapa segmen (±5 detik/segmen):
    - Latar belakang footage bebas lisensi (video crop/scale atau gambar zoompan)
    - Kartu Headline Berita (OG Image/Screenshot + Judul + Sumber) atau Kartu Fakta burned-in
    - Atribusi sumber & tanggal wajib di bagian bawah."""
    if not segments:
        raise ValueError("Minimal 1 segmen diperlukan untuk membuat Video Fakta.")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = DATA / f"fact_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    font_cand = FONTS_DIR / "DejaVuSans-Bold.ttf"
    font_reg = FONTS_DIR / "DejaVuSans.ttf"
    f_bold = f"fontfile='{font_cand.resolve().as_posix().replace(':', chr(92) + ':')}':" if font_cand.exists() else ""
    f_norm = f"fontfile='{font_reg.resolve().as_posix().replace(':', chr(92) + ':')}':" if font_reg.exists() else f_bold

    seg_files: list[Path] = []
    n = len(segments)
    try:
        for idx, seg in enumerate(segments):
            if progress_cb:
                progress_cb(12 + int((idx / n) * 76), f"Merender segmen {idx + 1}/{n}...")
            seg_dur = max(3.0, min(10.0, float(seg.get("duration") or 5.0)))
            stype = (seg.get("type") or "fact").strip().lower()
            main_text = (seg.get("text") or title or "").strip()
            source_lbl = (seg.get("source_label") or "Sumber: Media Publik").strip()
            lic_lbl = (seg.get("license_label") or "").strip()
            src_plat = (seg.get("source_platform") or "").strip()

            bg_url = (seg.get("footage_url") or "").strip()
            bg_type = (seg.get("footage_type") or "image").strip().lower()
            bg_path = _download_asset(bg_url, tmp_dir / f"bg_{idx}", ".mp4" if bg_type == "video" else ".jpg") if bg_url else None

            card_img: Path | None = None
            if seg.get("screenshot_path") and Path(seg["screenshot_path"]).exists():
                card_img = Path(seg["screenshot_path"])
            elif seg.get("og_image_url"):
                card_img = _download_asset(seg["og_image_url"], tmp_dir / f"card_{idx}", ".jpg")

            cmd = ["ffmpeg", "-y"]
            if bg_path and bg_path.suffix.lower() in (".mp4", ".mov", ".webm"):
                cmd += ["-stream_loop", "-1", "-i", str(bg_path)]
                bg_vf = (
                    "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
                    "crop=1080:1920,setsar=1,fps=30,eq=brightness=-0.18,format=yuv420p[bg]"
                )
            elif bg_path:
                cmd += ["-loop", "1", "-framerate", "30", "-i", str(bg_path)]
                n_frames = max(90, int(seg_dur * 30))
                bg_vf = (
                    "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,"
                    "crop=1080:1920,setsar=1,"
                    f"zoompan=z='1+0.07*on/{n_frames}':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,"
                    "eq=brightness=-0.18,format=yuv420p[bg]"
                )
            else:
                cmd += ["-f", "lavfi", "-i", f"color=c=#0B0F17:s=1080x1920:r=30:d={seg_dur:.2f}"]
                bg_vf = "[0:v]format=yuv420p[bg]"

            fc_parts = [bg_vf]
            cur_v = "[bg]"

            if card_img is not None:
                cmd += ["-loop", "1", "-framerate", "30", "-i", str(card_img)]
                # Kartu backdrop + gambar headline/screenshot
                fc_parts.append(
                    f"{cur_v}drawbox=x=60:y=220:w=960:h=1180:color=0x121826@0.86:t=fill[cbox];"
                    "[1:v]scale=900:540:force_original_aspect_ratio=decrease,setsar=1[cimg];"
                    "[cbox][cimg]overlay=(W-w)/2:260[with_img]"
                )
                cur_v = "[with_img]"
                txt_y = 850
                wrap_w = 28
                fsize = 44
            else:
                fc_parts.append(
                    f"{cur_v}drawbox=x=60:y=460:w=960:h=820:color=0x121826@0.86:t=fill[fbox]"
                )
                cur_v = "[fbox]"
                txt_y = 560
                wrap_w = 27
                fsize = 46

            # Badge tipe segmen (HEADLINE / FAKTA)
            badge_txt = "HEADLINE BERITA" if stype in ("headline", "screenshot") else f"FAKTA #{idx + 1}"
            badge_tf = tmp_dir / f"badge_{idx}.txt"
            badge_tf.write_text(badge_txt, encoding="utf-8")
            badge_esc = badge_tf.resolve().as_posix().replace(":", "\\:")

            wrapped_main = textwrap.fill(main_text, width=wrap_w)
            main_tf = tmp_dir / f"main_{idx}.txt"
            main_tf.write_text(wrapped_main, encoding="utf-8")
            main_esc = main_tf.resolve().as_posix().replace(":", "\\:")

            attr_lines = [textwrap.fill(source_lbl, width=42)]
            if lic_lbl and src_plat:
                attr_lines.append(f"Latar: {src_plat} ({lic_lbl})")
            attr_tf = tmp_dir / f"attr_{idx}.txt"
            attr_tf.write_text("\n".join(attr_lines), encoding="utf-8")
            attr_esc = attr_tf.resolve().as_posix().replace(":", "\\:")

            badge_y = 175 if card_img is not None else 485
            fc_parts.append(
                f"{cur_v}"
                f"drawtext={f_bold}textfile='{badge_esc}':reload=0:fontsize=28:fontcolor=#93C5FD:"
                f"box=1:boxcolor=0x2563EB@0.85:boxborderw=10:x=84:y={badge_y},"
                f"drawtext={f_bold}textfile='{main_esc}':reload=0:fontsize={fsize}:fontcolor=white:"
                f"line_spacing=12:x=(w-text_w)/2:y={txt_y},"
                f"drawtext={f_norm}textfile='{attr_esc}':reload=0:fontsize=26:fontcolor=#E2E8F0:"
                f"box=1:boxcolor=0x090D16@0.80:boxborderw=12:x=(w-text_w)/2:y=h-220[vout]"
            )

            # Audio senyap 48kHz stereo agar MP4 selalu valid untuk pemutar & concat
            cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
            aud_idx = 2 if card_img is not None else 1

            seg_out = tmp_dir / f"seg_{idx:02d}.mp4"
            cmd += [
                "-t", f"{seg_dur:.2f}",
                "-filter_complex", ";".join(fc_parts),
                "-map", "[vout]", "-map", f"{aud_idx}:a:0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p", "-r", "30",
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                "-movflags", "+faststart",
                str(seg_out),
            ]
            sh(cmd)
            seg_files.append(seg_out)

        if progress_cb:
            progress_cb(90, "Menggabungkan semua segmen Video Fakta...")
        list_file = tmp_dir / "fact_concat.txt"
        lines = [f"file '{sf.resolve().as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for sf in seg_files]
        list_file.write_text("\n".join(lines), encoding="utf-8")
        sh([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file), "-c", "copy", "-movflags", "+faststart",
            str(out_path),
        ])
        meta = probe_video(out_path)
        return {
            "file": out_path.name,
            "duration": round(float(meta.get("duration") or 0), 2),
            "width": int(meta.get("width") or 1080),
            "height": int(meta.get("height") or 1920),
            "n_segments": n,
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


# ---------- NLE Multi-Track Compositing (Cut/Merge + Overlay PIP + Custom Text + ASS) ----------

_NLE_FONT_MAP = {
    "montserrat": "Montserrat-Bold.ttf",
    "anton": "Anton-Regular.ttf",
    "bebas neue": "BebasNeue-Regular.ttf",
    "oswald": "Oswald-Bold.ttf",
    "poppins": "Poppins-Bold.ttf",
    "playfair display": "PlayfairDisplay-Bold.ttf",
    "bangers": "Bangers-Regular.ttf",
    "jetbrains mono": "JetBrainsMono-Bold.ttf",
    "cinzel": "Cinzel-Bold.ttf",
    "plus jakarta sans": "PlusJakartaSans-Bold.ttf",
    "inter": "PlusJakartaSans-Bold.ttf",
}


def _resolve_nle_font(font_name: str | None) -> Path:
    key = (font_name or "").strip().lower()
    fname = _NLE_FONT_MAP.get(key)
    if fname:
        p = FONTS_DIR / fname
        if p.exists() and p.stat().st_size > 1000:
            return p
    for cand in (
        FONTS_DIR / "DejaVuSans-Bold.ttf",
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ):
        if cand.exists():
            return cand
    return FONTS_DIR / "DejaVuSans-Bold.ttf"


def _norm_coord(v, default=0.5):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if f > 1.5:
        f = f / 100.0
    return max(0.02, min(0.98, f))


def _norm_opacity(v, default=1.0):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if f > 1.5:
        f = f / 100.0
    return max(0.05, min(1.0, f))


def render_nle_timeline(
    video_path: Path,
    out_path: Path,
    video_segments: list[dict],
    overlays: list[dict] | None = None,
    text_layers: list[dict] | None = None,
    format: str = "9:16",
    crop_position: str = "center",
    ass_path: Path | None = None,
    smart_x=None,
    music: bool = False,
    split: str | None = None,
    bg_blur: bool = False,
    watermark_text: str | None = None,
    watermark_pos: str = "top-right",
    progress_cb=None,
) -> dict:
    """Render NLE Multi-Track secara presisi:
    1) Potong & gabung video_segments + framing -> base_video (1080x1920/rasio terpilih, 30fps, yuv420p, AAC 48kHz).
    2) Komposisi Overlay PIP (image/video, scale, opacity, enable='between(t,s,e)').
    3) Render Custom Text Layers (font .ttf lokal, stroke, bg pill, koordinat) + Auto-Subtitle .ass."""
    if format not in FORMATS:
        format = "9:16"
    ow, oh, ratio = FORMATS[format]
    overlays = list(overlays or [])
    text_layers = list(text_layers or [])
    if not video_segments:
        raise ValueError("Minimal 1 segmen video diperlukan.")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dir = DATA / f"nle_tmp_{uuid.uuid4().hex[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    try:
        # --- Tahap 1: Potong & Gabung Segmen Video + Framing ---
        if split == "podcast" and format == "9:16":
            base_vf = _podcast_split_filter(ow, oh)
        elif split in ("left", "right") and format == "9:16":
            base_vf = _split_filter(split)
        elif bg_blur and format == "9:16":
            base_vf = _blurbg_filter(ow, oh)
        else:
            orig_size = _probe_video_size(video_path) if smart_x is not None else None
            crop_f = _crop_filter(ratio, crop_position, smart_x=smart_x, orig_size=orig_size)
            base_vf = f"{crop_f},scale={ow}:{oh}:flags=lanczos"

        seg_clips: list[Path] = []
        n_seg = len(video_segments)
        src_meta = probe_video(video_path)
        src_has_audio = bool(src_meta.get("has_audio"))

        for idx, seg in enumerate(video_segments):
            if progress_cb:
                progress_cb(18 + int((idx / max(1, n_seg)) * 32), f"Memotong segmen {idx + 1}/{n_seg} (presisi frame)...")
            s = max(0.0, float(seg.get("start") or seg.get("sourceStart") or 0))
            e = float(seg.get("end") or seg.get("sourceEnd") or (s + 1.0))
            dur = max(0.2, e - s)
            pre = max(0.0, s - 2.0)
            skip = s - pre
            seg_out = tmp_dir / f"seg_{idx:02d}.mp4"
            vf = f"setpts=PTS-STARTPTS,{base_vf},setsar=1,fps=30,format=yuv420p"

            cmd = ["ffmpeg", "-y"]
            if pre > 0:
                cmd += ["-ss", f"{pre:.3f}"]
            cmd += ["-i", str(video_path)]
            if not src_has_audio:
                cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000", "-shortest"]
            cmd += ["-ss", f"{skip:.3f}", "-t", f"{dur:.3f}", "-vf", vf]
            if src_has_audio:
                cmd += ["-af", "asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo"]
                cmd += ["-map", "0:v:0", "-map", "0:a:0"]
            else:
                cmd += ["-map", "0:v:0", "-map", "1:a:0"]
            cmd += [
                "-avoid_negative_ts", "make_zero",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-pix_fmt", "yuv420p", "-r", "30",
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
                str(seg_out),
            ]
            sh(cmd)
            seg_clips.append(seg_out)

        base_vid = tmp_dir / "base_merged.mp4"
        if len(seg_clips) == 1:
            base_vid = seg_clips[0]
        else:
            if progress_cb:
                progress_cb(52, "Menggabungkan segmen video...")
            list_file = tmp_dir / "nle_concat.txt"
            lines = [f"file '{sc.resolve().as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for sc in seg_clips]
            list_file.write_text("\n".join(lines), encoding="utf-8")
            sh(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file), "-c", "copy", str(base_vid)])

        total_dur = float(probe_video(base_vid).get("duration") or 1.0)

        # --- Tahap 2 & 3: Komposisi Overlay PIP + Auto-Subtitle .ass + Custom Text ---
        if progress_cb:
            progress_cb(65, "Menyusun layer Overlay & Teks Kustom...")

        cmd = ["ffmpeg", "-y", "-i", str(base_vid)]
        n_in = 1
        music_idx = None
        if music:
            pad = music_pad()
            cmd += ["-stream_loop", "-1", "-i", str(pad)]
            music_idx = n_in
            n_in += 1

        valid_overlays: list[tuple[int, dict]] = []
        for ov in overlays:
            fpath = Path(str(ov.get("file_path") or ""))
            if not fpath.exists() or not fpath.is_file():
                continue
            otype = (ov.get("type") or ov.get("media_type") or "image").lower()
            if otype == "video":
                cmd += ["-stream_loop", "-1", "-i", str(fpath)]
            else:
                cmd += ["-loop", "1", "-framerate", "30", "-i", str(fpath)]
            valid_overlays.append((n_in, ov))
            n_in += 1

        fc_parts: list[str] = []
        cur_v = "[0:v]"

        # Overlay chain
        for idx, (in_idx, ov) in enumerate(valid_overlays):
            st = max(0.0, float(ov.get("start") or 0.0))
            en = min(total_dur, float(ov.get("end") or total_dur))
            if en <= st:
                continue
            x_n = _norm_coord(ov.get("x"), 0.5)
            y_n = _norm_coord(ov.get("y"), 0.3)
            sc = max(0.15, min(3.5, float(ov.get("scale") or 1.0)))
            op = _norm_opacity(ov.get("opacity"), 1.0)
            target_w = max(48, int(round(ow * 0.36 * sc)))
            if target_w % 2 == 1:
                target_w += 1
            px = int(round(x_n * ow))
            py = int(round(y_n * oh))
            ov_lbl = f"[ov{idx}]"
            out_lbl = f"[vov{idx}]"
            fc_parts.append(
                f"[{in_idx}:v]scale={target_w}:-2,format=rgba,colorchannelmixer=aa={op:.2f}{ov_lbl};"
                f"{cur_v}{ov_lbl}overlay=x={px}-w/2:y={py}-h/2:enable='between(t,{st:.3f},{en:.3f})'{out_lbl}"
            )
            cur_v = out_lbl

        # Auto-Subtitle (.ass)
        post_filters: list[str] = []
        if ass_path and Path(ass_path).exists():
            sub_f = f"subtitles='{_ff_path(ass_path)}'"
            if FONTS_DIR.is_dir() and any(FONTS_DIR.iterdir()):
                sub_f += f":fontsdir='{_ff_path(FONTS_DIR)}'"
            post_filters.append(sub_f)

        # Custom Text Layers (drawtext dengan font .ttf lokal)
        for idx, tl in enumerate(text_layers):
            txt_val = str(tl.get("text") or "").strip()
            if not txt_val:
                continue
            st = max(0.0, float(tl.get("start") or 0.0))
            en = min(total_dur, float(tl.get("end") or total_dur))
            if en <= st:
                continue
            font_p = _resolve_nle_font(tl.get("font"))
            tf = tmp_dir / f"txt_{idx}.txt"
            tf.write_text(txt_val, encoding="utf-8")
            tf_esc = _ff_path(tf)
            fp_esc = _ff_path(font_p)

            raw_fs = float(tl.get("font_size") or tl.get("size") or 36)
            sc = max(0.25, min(3.5, float(tl.get("scale") or 1.0)))
            # Skala ukuran font proporsional ke kanvas 1920px
            fs = max(24, min(220, int(round(raw_fs * (oh / 720.0) * sc))))
            color = (tl.get("color") or "#FFFFFF").strip()
            op = _norm_opacity(tl.get("opacity"), 1.0)
            sw = max(0.0, float(tl.get("stroke_width") if tl.get("stroke_width") is not None else (tl.get("strokeW") or 2)))
            sc_col = (tl.get("stroke_color") or tl.get("strokeColor") or "#000000").strip()
            bg_col = (tl.get("bg_color") or tl.get("bg") or "").strip()

            x_n = _norm_coord(tl.get("x"), 0.5)
            y_n = _norm_coord(tl.get("y"), 0.7)
            px = int(round(x_n * ow))
            py = int(round(y_n * oh))

            dt = (
                f"drawtext=fontfile='{fp_esc}':textfile='{tf_esc}':reload=0:"
                f"fontsize={fs}:fontcolor={color}@{op:.2f}:"
                f"borderw={sw * 2:.1f}:bordercolor={sc_col}@{op:.2f}:"
                f"x={px}-text_w/2:y={py}-text_h/2:"
                f"enable='between(t,{st:.3f},{en:.3f})'"
            )
            if bg_col and bg_col.lower() != "transparent":
                dt += f":box=1:boxcolor={bg_col}@0.90:boxborderw=14"
            post_filters.append(dt)

        if watermark_text and str(watermark_text).strip():
            post_filters.append(_watermark_text_filter(str(watermark_text).strip(), watermark_pos, ow, oh))

        if post_filters:
            fc_parts.append(f"{cur_v}{','.join(post_filters)},format=yuv420p[vout]")
            vmap = "[vout]"
        elif fc_parts:
            fc_parts.append(f"{cur_v}format=yuv420p[vout]")
            vmap = "[vout]"
        else:
            vmap = None

        if music_idx is not None:
            fc_parts.append(
                f"[{music_idx}:a]volume=0.12,atrim=0:{total_dur:.2f}[m];"
                "[m][0:a]sidechaincompress=threshold=0.04:ratio=5:attack=250:release=900[d];"
                "[0:a][d]amix=inputs=2:duration=first:dropout_transition=0[aout]"
            )
            amap = "[aout]"
        else:
            amap = "0:a"

        if progress_cb:
            progress_cb(82, "Merender video akhir NLE...")

        if fc_parts:
            cmd += ["-filter_complex", ";".join(fc_parts)]
            if vmap:
                cmd += ["-map", vmap]
            else:
                cmd += ["-map", "0:v:0"]
            cmd += ["-map", amap]
        else:
            cmd += ["-map", "0:v:0", "-map", "0:a:0"]

        cmd += [
            "-t", f"{total_dur:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart",
            str(out_path),
        ]
        sh(cmd)
        meta = probe_video(out_path)
        return {
            "file": out_path.name,
            "duration": round(float(meta.get("duration") or total_dur), 2),
            "width": int(meta.get("width") or ow),
            "height": int(meta.get("height") or oh),
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
