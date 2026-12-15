"""Download YouTube, transkrip (caption/Whisper), energi audio, render clip."""
import hashlib
import ipaddress
import json
import locale
import logging
import os
import re
import shutil
import socket
import subprocess
import textwrap
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave
from pathlib import Path

import numpy as np
import yt_dlp

from . import config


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
DATA = config.DATA
logger = logging.getLogger("clipku.pipeline")

FONTS_DIR = BASE / "fonts"  # font DejaVu dibundel di zip


# ffmpeg menulis statistik (frame=/time=) ke stderr kira-kira tiap 0,5 dtk selama bekerja.
# Bila proses sama sekali diam selama ini, dianggap macet lalu dihentikan (AUDIT-F08).
FFMPEG_STALL_SEC = 180
_FF_TIME_RE = re.compile(rb"time=\s*(\d+):(\d{2}):(\d{2}(?:\.\d+)?)")


def sh(cmd, progress_cb=None):
    """Jalankan perintah (list argumen, tanpa shell). Proses yang diam lebih dari FFMPEG_STALL_SEC
    dihentikan dengan error yang jelas. progress_cb(detik) dipanggil dari `time=` di output ffmpeg."""
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    bufs = {"out": [], "err": []}
    last = [time.monotonic()]

    def pump(stream, key):
        while True:
            chunk = stream.read1(65536)
            if not chunk:
                break
            bufs[key].append(chunk)
            last[0] = time.monotonic()
            if key == "err" and progress_cb:
                hits = _FF_TIME_RE.findall(chunk)
                if hits:
                    h, m, s = hits[-1]
                    try:
                        progress_cb(int(h) * 3600 + int(m) * 60 + float(s))
                    except Exception:
                        pass

    pumps = [threading.Thread(target=pump, args=(proc.stdout, "out"), daemon=True),
             threading.Thread(target=pump, args=(proc.stderr, "err"), daemon=True)]
    for t in pumps:
        t.start()
    stalled = False
    try:
        while proc.poll() is None:
            if time.monotonic() - last[0] > FFMPEG_STALL_SEC:
                stalled = True
                proc.kill()
                proc.wait()
                break
            time.sleep(0.2)
        for t in pumps:
            t.join(5 if stalled else None)
    finally:
        proc.stdout.close()
        proc.stderr.close()
    if stalled:
        raise RuntimeError(
            f"{Path(str(cmd[0])).name} tidak merespons selama {int(FFMPEG_STALL_SEC)} detik (macet) "
            "sehingga prosesnya dihentikan. Coba ulangi; bila terulang, cek file video sumber "
            "atau koneksi internet.")
    enc = locale.getpreferredencoding(False)
    r = subprocess.CompletedProcess(cmd, proc.returncode,
                                    b"".join(bufs["out"]).decode(enc, "replace"),
                                    b"".join(bufs["err"]).decode(enc, "replace"))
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


_PLATFORM_HOSTS = {
    "youtube": ("youtube.com", "youtu.be"),
    "tiktok": ("tiktok.com",),
    "instagram": ("instagram.com", "instagr.am"),
}


def detect_platform(url: str) -> str | None:
    """Platform dari HOST URL yang sebenarnya (bukan substring di mana saja) — AUDIT-F03.
    Hanya http/https; link tanpa skema (mis. 'youtube.com/shorts/..') dianggap https."""
    s = (url or "").strip()
    if not s:
        return None
    if "://" not in s:
        s = "https://" + s.lstrip("/")
    try:
        parts = urllib.parse.urlsplit(s)
        host = (parts.hostname or "").rstrip(".").lower()
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not host:
        return None
    for plat, domains in _PLATFORM_HOSTS.items():
        if any(host == d or host.endswith("." + d) for d in domains):
            return plat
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


# ---------- Anti-SSRF untuk URL dari pengguna (AUDIT-F02) ----------

def public_url_error(url) -> str | None:
    """None bila URL http(s) dan SEMUA alamat hasil resolve-nya publik; selain itu pesan error.
    Menolak loopback/localhost, IP privat, link-local (169.254.x), CGNAT, multicast, reserved."""
    try:
        parts = urllib.parse.urlsplit((url or "").strip())
        host = parts.hostname
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError:
        return "URL tidak valid."
    if parts.scheme not in ("http", "https") or not host:
        return "Hanya link http/https yang didukung."
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (OSError, UnicodeError):
        return "Alamat situs tidak ditemukan. Periksa kembali link-nya."
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global or ip.is_multicast or ip.is_reserved:
            return "Alamat internal/jaringan lokal tidak diizinkan. Gunakan link artikel publik."
    return None


class _PublicOnlyRedirect(urllib.request.HTTPRedirectHandler):
    """Redirect hanya diikuti bila tujuannya juga alamat publik."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        err = public_url_error(newurl)
        if err:
            raise urllib.error.URLError(f"Redirect ditolak: {err}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_public_url(url, headers=None, timeout=12):
    """urlopen yang menolak alamat internal (termasuk lewat redirect). Raise ValueError bila ditolak."""
    err = public_url_error(url)
    if err:
        raise ValueError(err)
    opener = urllib.request.build_opener(_PublicOnlyRedirect)
    return opener.open(urllib.request.Request(url, headers=headers or {}), timeout=timeout)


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


def _ready(p):
    return p.exists() and p.stat().st_size > 1000


def _claim_output(tmp, dst):
    """Pindahkan file sementara milik job ini ke nama final. Bila job lain lebih dulu menghasilkan
    dst (video/audio yang sama diproses bersamaan), pakai milik job lain dan buang punya sendiri (AUDIT-F10)."""
    try:
        if _ready(dst):
            tmp.unlink(missing_ok=True)
        else:
            os.replace(tmp, dst)
    except OSError:
        if not _ready(dst):
            raise
        tmp.unlink(missing_ok=True)
    return dst


def download_audio(vid, url):
    wav = DATA / f"{vid}.wav"
    if wav.exists() and wav.stat().st_size > 1000:
        return wav
    # Nama sementara unik per job: dua analisis video yang sama tidak saling menimpa/menghapus (AUDIT-F10)
    tok = uuid.uuid4().hex[:8]
    tmp_tmpl = str(DATA / f"{vid}.audio.{tok}.%(ext)s")
    tmp_wav = DATA / f"{vid}.audio.{tok}.out.wav"

    def run(ydl):
        ydl.download([url])
    try:
        _with_cookie_fallback(
            lambda b, s="default": {**_base_opts(b, s),
                       "format": "bestaudio[abr<=128]/bestaudio/worst[height<=360]/best",
                       "outtmpl": tmp_tmpl}, run)
        src = next((p for p in DATA.glob(f"{vid}.audio.{tok}.*") if p.suffix != ".wav"), None)
        if not src:
            raise RuntimeError("Gagal mengunduh audio.")
        # WAV ditulis ke nama sementara dulu: WAV final tidak pernah setengah jadi
        sh(["ffmpeg", "-y", "-i", str(src), "-ar", "16000", "-ac", "1",
            "-c:a", "pcm_s16le", str(tmp_wav)])
        _claim_output(tmp_wav, wav)
    finally:
        # File perantara unduhan milik job ini (termasuk .part/.ytdl) selalu dibersihkan (AUDIT-F06)
        for p in DATA.glob(f"{vid}.audio.{tok}.*"):
            p.unlink(missing_ok=True)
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
    tok = uuid.uuid4().hex[:8]  # nama sementara unik per job (AUDIT-F10)
    try:
        _with_cookie_fallback(
            lambda b, s="default": {**_base_opts(b, s),
                       "format": _video_format_spec(h),
                       "merge_output_format": "mp4",
                       "progress_hooks": hooks,
                       "outtmpl": str(DATA / f"{vid}_{h}p.video.{tok}.%(ext)s")}, run)
        src = next((p for p in DATA.glob(f"{vid}_{h}p.video.{tok}.*")), None)
        if not src:
            raise RuntimeError("Gagal mengunduh video.")
        if src.suffix != ".mp4":
            remux = DATA / f"{vid}_{h}p.video.{tok}.remux.mp4"
            sh(["ffmpeg", "-y", "-i", str(src), "-c", "copy", str(remux)])
            src = remux
        _claim_output(src, mp4)
    finally:
        for p in DATA.glob(f"{vid}_{h}p.video.{tok}.*"):
            p.unlink(missing_ok=True)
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
    seg_mp4 = DATA / f"{vid}_{h}p_fa_{int(pad_s)}_{int(pad_e)}.mp4"
    if seg_mp4.exists() and seg_mp4.stat().st_size > 1000:
        return seg_mp4, pad_s
    tok = uuid.uuid4().hex[:8]  # nama sementara unik per job (AUDIT-F10)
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
                "force_keyframes_at_cuts": True,
                "progress_hooks": hooks,
                "outtmpl": str(DATA / f"{vid}_{h}p_seg.{tok}.%(ext)s"),
            },
            run,
        )
        src = next((p for p in DATA.glob(f"{vid}_{h}p_seg.{tok}.*")), None)
        if src and src.stat().st_size > 1000:
            if src.suffix != ".mp4":
                remux = DATA / f"{vid}_{h}p_seg.{tok}.remux.mp4"
                sh(["ffmpeg", "-y", "-i", str(src), "-c", "copy", str(remux)])
                src = remux
            _claim_output(src, seg_mp4)
            return seg_mp4, pad_s
    except Exception:
        pass
    finally:
        for p in DATA.glob(f"{vid}_{h}p_seg.{tok}.*"):
            p.unlink(missing_ok=True)
    return download_video(vid, url, max_height=h, progress_cb=progress_cb), 0.0


# ---------- Transkrip ----------

TS_RE = re.compile(
    r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*"
    r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})"
)


def _ts(g):
    h = int(g[0]) if g[0] is not None else 0
    return h * 3600 + int(g[1]) * 60 + int(g[2]) + int(g[3]) / 1000


def _clean_caption_text(t: str) -> str:
    """Bersihkan tag HTML/WebVTT dan tag non-ucapan ([Musik], (Tepuk tangan), dll)."""
    t = re.sub(r"<[^>]+>", " ", str(t or ""))
    t = re.sub(r"^(align|position|line|size):\S+\s*", "", t)
    t = re.sub(r"\[[^\]]{1,48}\]|\([^)]{1,48}\)", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _dedup_and_clamp_cues(segs: list[tuple[float, float, str]]) -> list[tuple[float, float, str]]:
    """Deduplikasi rolling caption YouTube & paksa timestamp monotonik anti-tabrakan."""
    ordered = sorted(segs, key=lambda x: (float(x[0]), float(x[1])))
    dedup: list[tuple[float, float, str]] = []
    for raw_s, raw_e, raw_t in ordered:
        s = max(0.0, float(raw_s))
        e = max(s + 0.08, float(raw_e))
        if e - s < 0.08:
            continue
        t = _clean_caption_text(raw_t)
        if not t:
            continue
        if dedup:
            prev_s, prev_e, prev_t = dedup[-1]
            is_rolling = s <= prev_e + 0.12
            if is_rolling and prev_t.lower() == t.lower():
                dedup[-1] = (prev_s, max(prev_e, e), prev_t)
                continue
            if is_rolling and prev_t:
                prev_low = prev_t.lower()
                t_low = t.lower()
                if t_low.startswith(prev_low + " "):
                    t = t[len(prev_t):].strip(" -.,:")
                else:
                    pw = prev_t.split()
                    cw = t.split()
                    pw_low = [w.lower() for w in pw]
                    cw_low = [w.lower() for w in cw]
                    max_k = min(len(pw), len(cw))
                    overlap = 0
                    for k in range(max_k, 1, -1):
                        if pw_low[-k:] == cw_low[:k]:
                            overlap = k
                            break
                    if overlap:
                        t = " ".join(cw[overlap:]).strip()
                if not t:
                    continue
            # Paksa tidak tumpang tindih dengan jeda aman 20ms
            if s < prev_e + 0.02:
                clamped_prev_e = max(prev_s + 0.12, s - 0.02)
                dedup[-1] = (prev_s, clamped_prev_e, prev_t)
                if s < clamped_prev_e + 0.02:
                    s = clamped_prev_e + 0.02
                e = max(s + 0.15, e)
        dedup.append((s, e, t))
    return dedup


def parse_json3(path):
    """Parse subtitle format JSON3 YouTube menjadi [(start, end, text), ...] bersih & anti-tabrakan."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        return []
    segs = []
    for ev in (data.get("events") or []):
        t0 = ev.get("tStartMs")
        if t0 is None:
            continue
        dur_ms = ev.get("dDurationMs") or 2000
        parts = [s.get("utf8", "") for s in (ev.get("segs") or []) if isinstance(s, dict)]
        txt = _clean_caption_text("".join(parts))
        if not txt or txt == "\n":
            continue
        s = float(t0) / 1000.0
        e = max(s + 0.2, (float(t0) + float(dur_ms)) / 1000.0)
        segs.append((s, e, txt))
    return _dedup_and_clamp_cues(segs)


def parse_subs(path):
    if Path(path).suffix.lower() == ".json3":
        return parse_json3(path)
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
        t = _clean_caption_text(" ".join(lines))
        if t:
            segs.append((s, e, t))
    return _dedup_and_clamp_cues(segs)


def load_cached_captions(vid, prefer=()):
    """Baca file caption .json3/.vtt/.srt yang sudah terunduh di folder data/ untuk vid.
    `prefer`: bahasa yang didahulukan (mis. bahasa asli video, EVAL-10 #7)."""
    cands = []
    for lang in (*[p for p in prefer if p], "id", "id-ID", "id-orig", "en", "en-US", "en-orig"):
        for ext in ("json3", "vtt", "srt"):
            p = DATA / f"{vid}.cap.{lang}.{ext}"
            if p.exists() and p not in cands:
                cands.append(p)
    for p in sorted(DATA.glob(f"{vid}.cap.*")):
        if p.suffix.lower() in (".json3", ".vtt", ".srt") and p not in cands:
            cands.append(p)
    for p in cands:
        segs = parse_subs(p)
        if len(segs) >= 1:
            return segs
    return None


def _caption_candidates(subs, auto, vid_lang=""):
    """Urutan track caption yang dicoba: [(lang, formats, is_auto)].

    EVAL-10 #7: bahasa asli video (info['language']) didahulukan, manual lalu auto-caption aslinya,
    supaya video Inggris tidak memakai subtitle terjemahan Indonesia (dan sebaliknya).
    Sesudah itu urutan lama (id -> en). Tanpa info bahasa, hasilnya sama dengan urutan lama."""
    vid_lang = (vid_lang or "").strip()
    base = vid_lang.split("-")[0].lower()

    def native(k):
        return bool(base) and (k.lower() == base or k.lower().startswith(base + "-"))

    pref = []
    for l in ("id", "id-ID", "id-orig", "en", "en-US", "en-GB", "en-orig", vid_lang,
              f"{vid_lang}-orig" if vid_lang else ""):
        if l and l not in pref:
            pref.append(l)
    out, seen = [], set()

    def add(lang, pool, is_auto):
        if lang and lang in pool and (lang, is_auto) not in seen:
            seen.add((lang, is_auto))
            out.append((lang, pool[lang], is_auto))

    # 1) bahasa asli: manual, lalu auto-caption (bukan terjemahan, lihat filter tlang= di pemanggil)
    for k in [vid_lang] + sorted(k for k in subs if native(k)):
        add(k, subs, False)
    for k in [vid_lang, f"{vid_lang}-orig" if vid_lang else ""] + sorted(k for k in auto if native(k)):
        add(k, auto, True)
    # 2) urutan lama: manual (pref lalu sisanya), lalu auto-caption (pref lalu *-orig)
    for l in pref + [k for k in subs if k not in pref]:
        add(l, subs, False)
    for l in pref + [k for k in auto if k.endswith("-orig") and k not in pref]:
        add(l, auto, True)
    return out


def fetch_captions(vid, url, reason_out=None):
    """Prioritaskan caption manual -> auto-caption bahasa asli (id/en/orig) tanpa tlang= 429."""
    cached = load_cached_captions(vid)
    if cached:
        return cached

    def _set_reason(msg):
        if isinstance(reason_out, dict):
            reason_out["reason"] = msg

    if detect_platform(url) != "youtube":
        _set_reason("Platform non-YouTube tidak menyediakan caption otomatis (gunakan Whisper/subtitle eksternal).")
        return None

    # 1) Ambil daftar track subtitle via yt-dlp extract_info (manual dulu, lalu auto-caption asli)
    info = None
    last_err = None
    vid_lang = ""
    for strat in ("default", "stealth"):
        try:
            with yt_dlp.YoutubeDL({**_base_opts(None, strat), "skip_download": True}) as ydl:
                info = ydl.extract_info(url, download=False)
            if info:
                break
        except Exception as e:
            last_err = e

    if info:
        subs = info.get("subtitles") or {}
        auto = info.get("automatic_captions") or {}
        vid_lang = (info.get("language") or "").strip()
        # Prioritas: bahasa asli -> manual subtitles -> auto captions tanpa tlang= (hindari 429)
        candidates = _caption_candidates(subs, auto, vid_lang)

        for lang, fmts, skip_tlang in candidates:
            for ext in ("json3", "vtt", "srt"):
                fmt_obj = next(
                    (f for f in (fmts or [])
                     if f.get("ext") == ext and f.get("url")
                     and (not skip_tlang or "tlang=" not in f.get("url", ""))),
                    None,
                )
                if not fmt_obj:
                    continue
                try:
                    req = urllib.request.Request(fmt_obj["url"], headers=_HTTP_HEADERS)
                    raw_txt = urllib.request.urlopen(req, timeout=12).read().decode("utf-8", "replace")
                    dst = DATA / f"{vid}.cap.{lang}.{ext}"
                    dst.write_text(raw_txt, encoding="utf-8")
                    segs = parse_subs(dst)
                    if len(segs) >= 1:
                        return segs
                except Exception as e:
                    last_err = e

    # 2) Fallback ke yt-dlp writesubtitles dengan ignoreerrors agar 429 di 1 bahasa tidak menggugurkan bahasa lain
    def run(ydl):
        ydl.download([url])
    try:
        _with_cookie_fallback(
            lambda b, s="default": {**_base_opts(b, s),
                       "writesubtitles": True,
                       "writeautomaticsub": True,
                       "subtitleslangs": list(dict.fromkeys(
                           [l for l in (vid_lang, f"{vid_lang}-orig" if vid_lang else "") if l]
                           + ["id", "en", "en-orig", "id-orig"])),
                       "ignoreerrors": True,
                       "skip_download": True,
                       "outtmpl": str(DATA / f"{vid}.cap.%(ext)s")}, run)
    except Exception as e:
        last_err = e

    res = load_cached_captions(vid, prefer=(vid_lang, f"{vid_lang}-orig" if vid_lang else ""))
    if not res:
        if last_err and "429" in str(last_err):
            _set_reason("YouTube membatasi request subtitle (HTTP 429); fallback ke audio+heatmap.")
        else:
            _set_reason("Video tidak memiliki caption manual/otomatis yang dapat diambil; fallback ke audio+heatmap.")
    return res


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
        "fps": _nominal_fps(vstream),
    }


def _nominal_fps(vstream):
    """fps nominal sumber: r_frame_rate (rate dasar; VFR dengan frame hilang tetap 25, bukan rata-rata 21),
    kecuali r_frame_rate tak wajar (mis. 90000/1 pada sebagian file VFR) -> pakai avg_frame_rate."""
    r = _rate_to_float(vstream.get("r_frame_rate"))
    avg = _rate_to_float(vstream.get("avg_frame_rate"))
    if r and (avg is None or r <= avg * 1.5):
        return r
    return avg or r


def _rate_to_float(rate):
    """'30000/1001' / '25' -> float; None kalau kosong/0/rusak."""
    try:
        s = str(rate or "").strip()
        if "/" in s:
            n, d = s.split("/", 1)
            v = float(n) / float(d) if float(d) else 0.0
        else:
            v = float(s)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return v if 0.5 < v < 1000 else None


# Frame rate standar (pecahan string untuk FFmpeg, nilai float). EVAL-10 R2.
_STD_RATES = [("24000/1001", 24000 / 1001), ("24", 24.0), ("25", 25.0), ("30000/1001", 30000 / 1001),
              ("30", 30.0), ("48", 48.0), ("50", 50.0), ("60000/1001", 60000 / 1001), ("60", 60.0)]


def pick_output_fps(src_fps):
    """Frame rate keluaran CFR yang mengikuti sumber (EVAL-10 R2): tidak pernah dinaikkan di atas sumber
    (menaikkan fps = frame digandakan = gerak patah-patah), dibulatkan ke rate standar, maksimal 60.
    None/rusak -> None (pemanggil memakai perilaku lama)."""
    try:
        f = float(src_fps)
    except (TypeError, ValueError):
        return None
    if not 0.5 < f < 1000:
        return None
    if f >= 60.0:
        return "60"
    # rate standar terdekat bila selisihnya kecil (< 3%): sumber 29.97/25.0 VFR ringan tetap di rate aslinya
    name, val = min(_STD_RATES, key=lambda r: abs(r[1] - f))
    if abs(val - f) / f < 0.03:
        return name
    lower = [r for r in _STD_RATES if r[1] <= f]
    if lower:
        return lower[-1][0]
    return f"{f:.3f}".rstrip("0").rstrip(".")  # sumber < 23.976 fps (mis. rekaman layar 15 fps): pakai apa adanya


def _output_fps_for(video_path):
    try:
        return pick_output_fps(probe_video(video_path).get("fps"))
    except Exception as e:  # noqa: BLE001  probe gagal -> perilaku lama, render jangan ikut gagal
        logger.warning("[fps] gagal membaca frame rate sumber %s: %s", Path(str(video_path)).name, e)
        return None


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

        _, lx, ly, _ = _unpack(segs[-1])
        ex = f"{min(0.95, max(0.05, lx)):.4f}"
        ey = f"{min(0.85, max(0.15, ly)):.4f}"
        # w/h pada filter crop FFmpeg harus konstan (tidak boleh mengandung variabel t). Pakai zoom TERKECIL
        # antar-segmen: zoom satu shot tidak boleh memotong kepala di shot lain (EVAL-10 R1).
        lz = min(_unpack(item)[3] for item in segs)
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


# Model YuNet dibundel di repo (app/models, ikut git & Docker) supaya clone bersih langsung punya deteksi wajah.
# data/models/ tetap dicari sesudahnya sebagai override lama. Lihat app/models/README.md (sumber, SHA-256, MIT).
YUNET_MODEL_NAME = "face_detection_yunet_2023mar.onnx"
YUNET_SCORE_MIN = 0.6
_YUNET_WARNED: set = set()


def _yunet_model_paths():
    return [Path(__file__).resolve().parent / "models" / YUNET_MODEL_NAME, DATA / "models" / YUNET_MODEL_NAME]


def _yunet_detector(cv2, sw, sh_):
    """Muat detektor wajah YuNet (cv2.FaceDetectorYN). Model hilang, rusak, atau OpenCV tanpa FaceDetectorYN
    -> None, dan Smart Crop jatuh ke rantai cadangan (badan -> gerak -> saliency -> tengah) tanpa error."""
    if not hasattr(cv2, "FaceDetectorYN"):
        _warn_once("nofdyn", "[SmartCrop] OpenCV ini tidak punya FaceDetectorYN -> YuNet dilewati")
        return None
    found = False
    for model in _yunet_model_paths():
        if not model.is_file():
            continue
        found = True
        try:
            return cv2.FaceDetectorYN.create(str(model), "", (int(sw), int(sh_)), YUNET_SCORE_MIN, 0.3, 5000)
        except Exception as e:  # noqa: BLE001  model rusak/tidak cocok: coba kandidat berikutnya
            _warn_once(f"bad:{model}", f"[SmartCrop] model YuNet gagal dimuat ({model.name}: "
                                       f"{str(e).strip()[:120]}) -> rantai cadangan")
    if not found:
        _warn_once("missing", f"[SmartCrop] model YuNet tidak ditemukan ({YUNET_MODEL_NAME}) -> rantai cadangan")
    return None


def _warn_once(key, msg):
    if key not in _YUNET_WARNED:
        _YUNET_WARNED.add(key)
        logger.warning(msg)
        print(msg, flush=True)


def _headroom_zoom(cy_norm):
    """Zoom vertikal (1.0..1.32): aktif hanya bila pembicara duduk rendah (cy > 0.44)
    agar ruang dinding kosong di atas kepala terpotong dan wajah lebih dekat."""
    cy = float(cy_norm)
    if cy <= 0.42:
        return 1.0
    return round(min(1.32, 1.12 + (cy - 0.42) * 0.85), 2)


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


# EVAL-10 R1: Smart Crop dianalisis per frame (bukan 12-28 titik acak) supaya batas shot jatuh tepat di cut kamera,
# lalu tiap shot memakai bukti terkuat: wajah > badan > gerak > saliency > tengah. Tidak ada lagi titik buta 0,28.
_SC_FPS = 25.0            # frame analisis per detik (CFR, jadi waktu = indeks / _SC_FPS)
_SC_WIDTH = 480           # lebar frame analisis (deteksi wajah/badan)
_SC_SAMPLE_SEC = 0.5      # deteksi wajah/badan/saliency tiap 0,5 dtk
_SC_MIN_SHOT_SEC = 0.4    # shot lebih pendek dari ini digabung ke shot sebelumnya (kilatan)
_SC_MAX_SEGMENTS = 16     # batas segmen ekspresi crop FFmpeg (if() bersarang)
_SC_DEFAULT_Y = 0.40      # tinggi titik crop bila tidak ada wajah (crop setinggi frame, tanpa zoom)


def _smartcrop_detectors(cv2):
    """Detektor yang BENAR-BENAR ada di OpenCV terpasang. OpenCV 5 tidak lagi membawa Haar (CascadeClassifier)
    maupun HOG, jadi jangan diasumsikan ada. Return dict detektor (None = tidak tersedia)."""
    det = {"mediapipe": _mediapipe_detector(), "frontal": None, "profile": None, "upper": None, "hog": None}
    cls = getattr(cv2, "CascadeClassifier", None)
    haar_dir = getattr(getattr(cv2, "data", None), "haarcascades", "")
    if cls is not None and haar_dir:
        for key, fn in (("frontal", "haarcascade_frontalface_default.xml"),
                        ("profile", "haarcascade_profileface.xml"),
                        ("upper", "haarcascade_upperbody.xml")):
            try:
                c = cls(haar_dir + fn)
                det[key] = None if c.empty() else c
            except Exception:
                det[key] = None
    if hasattr(cv2, "HOGDescriptor"):
        try:
            hog = cv2.HOGDescriptor()
            hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
            det["hog"] = hog
        except Exception:
            det["hog"] = None
    return det


def _detect_faces(cv2, det, yunet, bgr, gray_eq, sw, sh_):
    """Wajah dalam piksel frame analisis: MediaPipe -> YuNet -> Haar frontal/profile.
    Return (faces [(x, y, w, h)], sumber) dengan sumber 'mediapipe' | 'YuNet' | 'Haar' | ''."""
    faces, src = [], ""
    if det.get("mediapipe") is not None:
        try:
            res = det["mediapipe"].process(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
            for d in (getattr(res, "detections", None) or []):
                bb = d.location_data.relative_bounding_box
                fx, fy, fw, fh = int(bb.xmin * sw), int(bb.ymin * sh_), int(bb.width * sw), int(bb.height * sh_)
                if fw >= 18 and fh >= 18:
                    faces.append((max(0, fx), max(0, fy), fw, fh))
            src = "mediapipe" if faces else ""
        except Exception:
            pass
    if not faces and yunet is not None:
        try:
            _, yf = yunet.detect(bgr)
            # wajah < 4,5% lebar frame (penonton/kerumunan) bukan subjek; rasio sama dengan minSize Haar di bawah
            min_w = max(14, int(sw * 0.045))
            for f in (yf if yf is not None else []):
                if int(f[2]) >= min_w and int(f[3]) >= min_w and float(f[-1]) >= YUNET_SCORE_MIN:
                    faces.append((max(0, int(f[0])), max(0, int(f[1])), int(f[2]), int(f[3])))
            src = "YuNet" if faces else ""
        except Exception:
            pass
    if not faces:
        min_sz = (max(20, int(sw * 0.045)),) * 2
        if det.get("frontal") is not None:
            faces.extend(det["frontal"].detectMultiScale(gray_eq, 1.12, 3, minSize=min_sz))
        if det.get("profile") is not None:
            faces.extend(det["profile"].detectMultiScale(gray_eq, 1.12, 3, minSize=min_sz))
            for fx, fy, fw, fh in det["profile"].detectMultiScale(cv2.flip(gray_eq, 1), 1.12, 3, minSize=min_sz):
                faces.append((sw - fx - fw, fy, fw, fh))
        faces = _merge_faces(faces)
        src = "Haar" if faces else ""
    # deteksi palsu di tepi bawah (meja/tablet) dibuang
    faces = [f for f in faces if (f[1] + f[3] * 0.36) / sh_ <= 0.72]
    return faces, (src if faces else "")


def _detect_bodies(cv2, det, bgr, gray_eq, sw, sh_):
    """Cadangan bila wajah tidak ketemu: badan/tubuh atas [(x, y, w, h)] lewat Haar upperbody lalu HOG orang."""
    bodies = []
    if det.get("upper") is not None:
        try:
            bodies.extend(det["upper"].detectMultiScale(gray_eq, 1.12, 3, minSize=(40, 40)))
        except Exception:
            pass
    if not bodies and det.get("hog") is not None:
        try:
            rects, weights = det["hog"].detectMultiScale(bgr, winStride=(8, 8), padding=(8, 8), scale=1.06)
            for r, wgt in zip(rects, np.ravel(weights) if len(rects) else []):
                if float(wgt) >= 0.4:
                    bodies.append(tuple(int(v) for v in r))
        except Exception:
            pass
    return [tuple(int(v) for v in b) for b in bodies]


def _saliency_columns(cv2, gray, n_cols=64):
    """Saliency spectral residual (hanya numpy/OpenCV dasar) -> profil kolom 0..1 sepanjang lebar frame.
    Baris paling bawah (meja) diberi bobot kecil supaya benda di meja tidak menang dari orang."""
    h, w = gray.shape[:2]
    rows = max(8, int(round(n_cols * h / max(1, w))))
    g = cv2.resize(gray, (n_cols, rows), interpolation=cv2.INTER_AREA).astype(np.float32)
    f = np.fft.fft2(g)
    log_amp = np.log(np.abs(f) + 1e-6)
    resid = log_amp - cv2.blur(log_amp, (3, 3))
    sal = np.abs(np.fft.ifft2(np.exp(resid + 1j * np.angle(f)))) ** 2
    sal = cv2.GaussianBlur(sal.astype(np.float32), (0, 0), 2.0)
    wy = np.ones(rows, dtype=np.float32)
    wy[int(rows * 0.78):] = 0.25
    col = (sal * wy[:, None]).sum(axis=0)
    mx = float(col.max())
    return col / mx if mx > 1e-9 else np.zeros(n_cols, dtype=np.float32)


def _window_peak(profile, win):
    """Pusat massa `profile` di dalam jendela selebar `win` (0..1 dari lebar frame) yang paling banyak menampungnya.
    Return (x, rasio_konsentrasi). Rasio = isi jendela terbaik / isi jendela rata-rata (1.0 = rata).
    Pusat massa (bukan tepi kiri jendela) supaya tidak bias ke kiri saat beberapa jendela sama-sama memuat semuanya."""
    p = np.asarray(profile, dtype=np.float64)
    n = p.size
    if n == 0 or float(p.sum()) <= 0:
        return 0.5, 1.0
    k = int(min(n, max(1, round(float(win) * n))))
    sums = np.convolve(p, np.ones(k), mode="valid")
    best = float(sums.max())
    near = np.flatnonzero(sums >= best * 0.98)
    i = int(near[len(near) // 2])  # jendela "tengah" di antara kandidat yang setara
    seg = p[i:i + k]
    pos = (np.arange(i, i + k) + 0.5) / n
    x = float((seg * pos).sum() / seg.sum()) if float(seg.sum()) > 0 else (i + k / 2.0) / n
    mean_win = float(p.sum()) * k / n
    return x, best / max(1e-9, mean_win)


def _pick_face_cluster(obs, head_mot, n_samples):
    """obs: semua wajah satu shot [(cx, cy, x0, x1)]. Kelompokkan per posisi x (jarak > 0,12 = orang lain),
    lalu pilih orang yang paling 'hidup' (gerak kepala/mulut per kolom) di antara yang cukup sering terdeteksi.
    Pendengar yang wajahnya lebih mudah terdeteksi tidak otomatis menang dari pembicara. Return [(cx, cy)]."""
    if not obs:
        return []
    obs = sorted(obs, key=lambda o: o[0])
    clusters, cur = [], [obs[0]]
    for o in obs[1:]:
        if o[0] - cur[-1][0] > 0.12:
            clusters.append(cur)
            cur = [o]
        else:
            cur.append(o)
    clusters.append(cur)
    if len(clusters) == 1:
        return [(o[0], o[1]) for o in clusters[0]]
    min_hits = max(2, int(0.2 * max(1, n_samples)))
    cands = [c for c in clusters if len(c) >= min_hits] or [max(clusters, key=len)]
    if head_mot is None or float(np.sum(head_mot)) <= 0:
        best = max(cands, key=len)
    else:
        hm = np.asarray(head_mot, dtype=np.float64)
        nc = hm.size

        def _density(c):
            x0 = float(np.median([o[2] for o in c]))
            x1 = float(np.median([o[3] for o in c]))
            a, b = int(max(0.0, x0) * nc), int(min(1.0, x1) * nc) + 1
            return float(hm[a:b].mean()) if b > a else 0.0
        best = max(cands, key=_density)
    return [(o[0], o[1]) for o in best]


def _face_vs_motion(faces_pts, head_mot, face_w, ratio_min=2.0, dist_min=1.0):
    """Wajah terdeteksi belum tentu pembicara (EVAL-10 R4): pada klip berita, YuNet hanya menemukan wajah
    pendengar, sedangkan wajah pembicara (berkacamata, mikrofon di depan mulut, menoleh) tidak terdeteksi.
    Bandingkan kepadatan gerak kepala di kolom wajah terpilih dengan puncak gerak selebar wajah yang sama.
    Wajah dilewati bila puncak itu >= ratio_min x lebih padat DAN berjarak >= dist_min x lebar wajah (kepala lain).
    Ambang disetel dari 3 klip uji (berita 2,49x / 1,10; bidikan lain <= 2,09x dengan jarak < 1).
    Return (pakai_wajah: bool, catatan: str)."""
    if not faces_pts or head_mot is None or float(np.sum(head_mot)) <= 0 or not face_w or face_w <= 0:
        return True, ""
    prof = np.asarray(head_mot, dtype=np.float64)
    n = prof.size

    def dens(x):
        a = int(max(0.0, x - face_w / 2.0) * n)
        b = int(min(1.0, x + face_w / 2.0) * n) + 1
        return float(prof[a:b].mean()) if b > a else 0.0
    x_face = float(np.median([p[0] for p in faces_pts]))
    x_mot, _ = _window_peak(prof, face_w)
    ratio = dens(x_mot) / max(1e-9, dens(x_face))
    if ratio < ratio_min or abs(x_mot - x_face) < dist_min * face_w:
        return True, ""
    return False, f"wajah di x={x_face:.2f} dilewati: gerak kepala {ratio:.1f}x lebih padat di x={x_mot:.2f}"


def _shot_anchor(faces, bodies, mot_col, sal_col, win, face_src=""):
    """Pilih titik crop (x, y, alasan) satu shot dari bukti terkuat yang ada.
    faces/bodies: [(cx, cy)] ternormalisasi; mot_col/sal_col: profil kolom (boleh None).
    face_src: nama detektor wajah (mis. 'YuNet') supaya log [SmartCrop] mencatat siapa yang menentukan posisi."""
    if faces:
        xs = [p[0] for p in faces]
        ys = [p[1] for p in faces]
        ax, ay = _median_no_outliers(xs), _median_no_outliers(ys)
        # 2 pembicara kiri & kanan: jangan crop dinding kosong di tengah-tengah keduanya
        l_pts = [p for p in faces if p[0] < 0.42]
        r_pts = [p for p in faces if p[0] > 0.58]
        if l_pts and r_pts and 0.42 <= ax <= 0.58:
            win_pts = l_pts if len(l_pts) >= len(r_pts) else r_pts
            ax = _median_no_outliers([p[0] for p in win_pts])
            ay = _median_no_outliers([p[1] for p in win_pts])
        label = f"wajah {face_src}" if face_src else "wajah"
        return ax, max(0.22, min(0.70, ay)), f"{label} ({len(faces)} deteksi)"
    if bodies:
        return (_median_no_outliers([p[0] for p in bodies]),
                max(0.22, min(0.70, _median_no_outliers([p[1] for p in bodies]))),
                f"badan ({len(bodies)} deteksi)")
    # mot_col: profil gerak 1 baris, atau 2 baris [pita atas/kepala, pita penuh]; pita atas dicoba dulu
    # supaya crop mengikuti kepala, bukan tangan yang bergerak di dekat meja.
    mot_rows = [] if mot_col is None else list(np.atleast_2d(np.asarray(mot_col, dtype=np.float64)))
    for label, row in zip(("gerak kepala", "gerak"), mot_rows if len(mot_rows) > 1 else [None] + mot_rows):
        if row is None or float(np.sum(row)) <= 0:
            continue
        x, conc = _window_peak(row, win)
        if conc >= 1.25:
            return x, _SC_DEFAULT_Y, f"{label} (konsentrasi {conc:.2f}x)"
    if sal_col is not None and float(np.sum(sal_col)) > 0:
        n = len(sal_col)
        # prior tengah ringan: benda kecil di tepi (gelas, botol) tidak boleh menarik crop ke pinggir
        prior = 1.0 - 0.5 * np.abs((np.arange(n) + 0.5) / n - 0.5)
        x, conc = _window_peak(np.asarray(sal_col) * prior, win)
        if conc >= 1.10:
            return x, _SC_DEFAULT_Y, f"saliency (konsentrasi {conc:.2f}x)"
    return 0.5, _SC_DEFAULT_Y, "tengah (tidak ada bukti wajah/badan/gerak/saliency)"


def _limit_segments(segs, max_n=_SC_MAX_SEGMENTS):
    """segs: [[t0, t1, x, y, z, alasan]]. Gabungkan segmen terpendek ke tetangga yang posisinya paling dekat
    sampai jumlahnya <= max_n (sebelumnya kelebihan segmen dipotong diam-diam)."""
    segs = [list(s) for s in segs]
    while len(segs) > max_n:
        i = min(range(len(segs)), key=lambda k: segs[k][1] - segs[k][0])
        if i == 0:
            j = 1
        elif i == len(segs) - 1:
            j = i - 1
        else:
            j = i - 1 if abs(segs[i - 1][2] - segs[i][2]) <= abs(segs[i + 1][2] - segs[i][2]) else i + 1
        lo, hi = min(i, j), max(i, j)
        keep = segs[j]
        merged = [segs[lo][0], segs[hi][1]] + keep[2:]
        segs[lo:hi + 1] = [merged]
    return segs


def _iter_analysis_frames(video_path, start, dur):
    """Frame BGR kecil (lebar _SC_WIDTH) pada _SC_FPS konstan lewat pipa FFmpeg (jauh lebih cepat dari
    seek OpenCV per titik). Yield (indeks, frame)."""
    ow, oh = _probe_video_size(video_path)
    if not ow or not oh:
        return
    w = _SC_WIDTH
    h = max(2, int(round(oh * w / ow / 2.0)) * 2)
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, float(start)):.3f}", "-i", str(video_path),
           "-t", f"{max(0.1, float(dur)):.3f}", "-an", "-sn",
           "-vf", f"fps={_SC_FPS:g},scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    size = w * h * 3
    max_frames = int(float(dur) * _SC_FPS) + 50
    try:
        for idx in range(max_frames):
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            yield idx, np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3)
    finally:
        try:
            proc.stdout.close()
        except Exception:
            pass
        proc.kill()
        proc.wait()


def face_track_timeline(video_path, start, end, target_ratio=9 / 16):
    """Smart Crop berbasis shot.
    1) Analisis setiap frame (25 fps, 480 px): cut kamera dideteksi dari beda frame berurutan, jadi pergantian
       posisi crop jatuh tepat di cut, bukan di tengah shot.
    2) Tiap 0,5 dtk: deteksi wajah (MediaPipe/YuNet/Haar bila ada), badan (Haar upperbody/HOG bila ada),
       saliency; gerak dikumpulkan dari setiap frame.
    3) Per shot pakai bukti terkuat: median wajah > median badan > pusat gerak > saliency > tengah frame.
       Alasan tiap shot dicetak ke log [SmartCrop].
    Return (timeline [(t_akhir, x, y, zoom)], duo) atau (None, False) bila OpenCV/video tidak tersedia."""
    try:
        import cv2
    except ImportError:
        return None, False
    try:
        dur = max(1.0, float(end) - float(start))
        det = _smartcrop_detectors(cv2)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)) if hasattr(cv2, "createCLAHE") else None
        step = max(1, int(round(_SC_SAMPLE_SEC * _SC_FPS)))
        yunet = None
        mafd, motcols, samples = [], [], {}
        prev_small, sw, sh_ = None, 0, 0
        for idx, frame in _iter_analysis_frames(video_path, start, dur):
            sh_, sw = frame.shape[:2]
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            small = cv2.resize(gray, (160, max(2, int(160 * sh_ / sw))), interpolation=cv2.INTER_AREA)
            if prev_small is None:
                mafd.append(0.0)
                motcols.append(np.zeros((2, small.shape[1]), dtype=np.float32))
            else:
                d = cv2.absdiff(prev_small, small)
                mafd.append(float(d.mean()))
                d = d.astype(np.float32)
                d[d < 8.0] = 0.0
                hh = d.shape[0]
                # [0] = pita atas (kepala), [1] = pita penuh. Gerak tangan biasanya di bawah, kepala di atas.
                motcols.append(np.stack([d[int(hh * 0.06):int(hh * 0.50)].mean(axis=0),
                                         d[int(hh * 0.06):int(hh * 0.80)].mean(axis=0)]))
            prev_small = small
            if idx % step:
                continue
            if yunet is None:
                yunet = _yunet_detector(cv2, sw, sh_) or False
            gray_eq = clahe.apply(gray) if clahe is not None else gray
            faces, face_src = _detect_faces(cv2, det, yunet or None, frame, gray_eq, sw, sh_)
            bodies = [] if faces else _detect_bodies(cv2, det, frame, gray_eq, sw, sh_)
            samples[idx] = {
                "face_src": face_src,
                "faces": [((x + w / 2.0) / sw, (y + h * 0.36) / sh_, x / sw, (x + w) / sw) for x, y, w, h in faces],
                "bodies": [((x + w / 2.0) / sw, (y + h * 0.18) / sh_) for x, y, w, h in bodies],
                "sal": _saliency_columns(cv2, gray),
            }
        n = len(mafd)
        if n == 0:
            return None, False

        # --- cut kamera: beda frame berurutan jauh di atas gerak normal ---
        med = float(np.median(mafd[1:])) if n > 1 else 0.0
        thr = max(20.0, 6.0 * med)
        cut_idx = [i for i in range(1, n) if mafd[i] > thr]
        bounds = [0] + cut_idx + [n]
        shots = []
        for a, b in zip(bounds, bounds[1:]):
            if b <= a:
                continue
            if shots and (b - a) / _SC_FPS < _SC_MIN_SHOT_SEC:
                shots[-1][1] = b  # kilatan pendek: ikut shot sebelumnya
                continue
            shots.append([a, b])

        win = min(1.0, float(target_ratio) * sh_ / max(1, sw)) if sw else 0.3164
        segs, duo_votes, total = [], 0, 0
        for a, b in shots:
            face_obs, body_pts, srcs = [], [], {}
            mot = np.sum(motcols[a + 1:b], axis=0) if b - a > 1 else None
            sal_sum, n_smp = None, 0
            for i in range(a, b):
                smp = samples.get(i)
                if not smp:
                    continue
                total += 1
                n_smp += 1
                fl = smp["faces"]
                if len(fl) >= 2:
                    pair = sorted(fl, key=lambda f: f[3] - f[2], reverse=True)[:2]
                    if abs(pair[0][0] - pair[1][0]) > 0.20:
                        duo_votes += 1
                face_obs.extend(fl)
                if fl and smp.get("face_src"):
                    srcs[smp["face_src"]] = srcs.get(smp["face_src"], 0) + len(fl)
                body_pts.extend(smp["bodies"])
                sal_sum = smp["sal"] if sal_sum is None else sal_sum + smp["sal"]
            # pembicara aktif = orang (kelompok wajah) dengan gerak kepala terbanyak sepanjang shot
            faces_pts = _pick_face_cluster(face_obs, None if mot is None else mot[0], n_smp)
            face_src = max(srcs, key=srcs.get) if srcs else ""
            chosen_x = {p[0] for p in faces_pts}
            widths = [o[3] - o[2] for o in face_obs if o[0] in chosen_x]
            face_w = float(np.median(widths)) if widths else 0.0
            use_face, note = _face_vs_motion(faces_pts, None if mot is None else mot[0], face_w)
            if not use_face:
                faces_pts = []
            ax, ay, why = _shot_anchor(faces_pts, body_pts, mot, sal_sum, win, face_src)
            if note:
                why = f"{why}; {face_src or 'wajah'} {note}"
            ax = max(0.0, min(1.0, float(ax)))
            ay = max(0.0, min(1.0, float(ay)))
            zoom = _headroom_zoom(ay) if why.startswith(("wajah", "badan")) else 1.0
            t0 = max(0.0, (a - 0.5) / _SC_FPS) if a else 0.0
            t1 = (b - 0.5) / _SC_FPS if b < n else dur
            segs.append([t0, t1, ax, ay, zoom, why])

        # gabung shot bersebelahan yang posisinya praktis sama, lalu batasi jumlah segmen ekspresi FFmpeg
        merged = []
        for sg in segs:
            if merged and abs(merged[-1][2] - sg[2]) < 0.03 and abs(merged[-1][3] - sg[3]) < 0.03:
                merged[-1][1] = sg[1]
            else:
                merged.append(list(sg))
        merged = _limit_segments(merged)
        merged[-1][1] = dur

        det_names = [k for k in ("mediapipe", "frontal", "profile", "upper", "hog") if det.get(k) is not None]
        if yunet:
            det_names.insert(0, "yunet")
        print(f"[SmartCrop] OpenCV {getattr(cv2, '__version__', '?')} detektor={det_names or 'tidak ada'} "
              f"frame={n} cut={len(cut_idx)} shot={len(shots)} segmen={len(merged)}", flush=True)
        if not det_names:
            print("[SmartCrop] tidak ada detektor wajah/badan (OpenCV 5 tanpa Haar/HOG dan model YuNet tidak "
                  "termuat) -> posisi dari gerak/saliency", flush=True)
        n_yunet = sum(1 for sg in merged if sg[5].startswith("wajah YuNet"))
        if yunet:
            print(f"[SmartCrop] YuNet menentukan posisi di {n_yunet}/{len(merged)} segmen", flush=True)
        for sg in merged:
            print(f"[SmartCrop]   {sg[0]:6.2f}-{sg[1]:6.2f}s x={sg[2]:.3f} y={sg[3]:.3f} zoom={sg[4]:.2f} "
                  f"alasan={sg[5]}", flush=True)

        timeline = [(sg[1], sg[2], sg[3], sg[4]) for sg in merged]
        # duo hanya dari frame yang benar-benar berisi 2 wajah berjauhan (EVAL-10 R4). Aturan lama "kapan saja ada
        # wajah di kiri & kanan" ikut terpicu foto di slide TED begitu YuNet aktif, padahal pembicaranya satu.
        duo = duo_votes >= max(2, total // 3)
        print(f"[SmartCrop] duo={duo} (sampel 2 wajah berjauhan {duo_votes}/{total})", flush=True)
        return timeline, duo
    except Exception:
        logger.warning("Smart crop gagal, video di-crop ke tengah", exc_info=True)
        return None, False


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
        # Daftar concat butuh path biasa (bukan escaping filtergraph _ff_path), seperti di render_nle_timeline (AUDIT-F25)
        lst.write_text("".join("file '{}'\n".format(p.resolve().as_posix().replace("'", "'\\''"))
                               for p in parts), encoding="utf-8")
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
                watermark_image=None, progress_cb=None):
    """Render clip vertikal/persegi/landscape. progress_cb(persen 0-99) opsional.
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
    # Reset PTS ke 0.00 sebelum filter subtitles agar timestamp .ass 100% sinkron dengan audio.
    # EVAL-10 R2: keluaran CFR dengan fps = sumber (tidak pernah dinaikkan); sumber VFR jadi CFR yang rata.
    out_fps = _output_fps_for(video_path)
    vf = "setpts=PTS-STARTPTS," + (f"fps={out_fps}," if out_fps else "") + vf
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
    best = [0]

    def _on_time(t):  # `time=` ffmpeg kadang mundur sedikit; progress hanya boleh naik
        p = min(99, int(100 * t / dur))
        if p > best[0]:
            best[0] = p
            progress_cb(p)
    sh(cmd, progress_cb=_on_time if progress_cb else None)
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
    except Exception as e:  # AUDIT-F13
        logger.warning("Pencarian Shorts (ytsearch) gagal untuk %r: %s: %s", q, type(e).__name__, e)

    # 2) Filter durasi pendek YouTube (<4 menit) bila hasil Short <=60s masih kurang
    short_cnt = sum(1 for x in items if x["duration"] <= 60)
    if short_cnt < min(n, 8) or len(items) < n:
        q_enc = urllib.parse.quote(q)
        for sp in ("EgQQARgB", "EgIYAQ%3D%3D"):
            try:
                url = f"https://www.youtube.com/results?search_query={q_enc}&sp={sp}"
                res = _extract_search_target(url, playlistend=25)
                _parse_search_entries((res or {}).get("entries"), seen, items)
            except Exception as e:  # AUDIT-F13
                logger.warning("Pencarian Shorts (filter %s) gagal untuk %r: %s: %s", sp, q, type(e).__name__, e)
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
        for idx, t in enumerate(tracks, 1):
            p = Path(t["path"])
            meta = probe_audio(p)
            t_title = (t.get("title") or "").strip()
            if not t_title or t_title.startswith("aud_"):
                sidecar = p.with_suffix(".json")
                if sidecar.exists():
                    try:
                        sc = json.loads(sidecar.read_text(encoding="utf-8"))
                        t_title = (sc.get("title") or Path(sc.get("filename") or "").stem).strip()
                    except Exception:
                        pass
            if not t_title or t_title.startswith("aud_"):
                t_title = p.stem if not p.stem.startswith("aud_") else f"Lagu {idx}"
            probed.append({
                "path": p,
                "title": t_title,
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
        with open_public_url(u, headers={"User-Agent": "ClipKuAI/3.0"}, timeout=18) as r:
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


_NLE_COLOR_RE = re.compile(r"^(?:#|0x)?(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$|^[A-Za-z]{3,30}$")


def _nle_color(v, default):
    """AUDIT-F20: warna dari klien masuk ke filtergraph, jadi hanya hex (#RRGGBB/#RRGGBBAA, format
    yang dipahami ffmpeg) atau nama warna polos yang diterima. Selain itu (mis. ada ':' atau ',') pakai default."""
    s = str(v or "").strip()
    return s if s and _NLE_COLOR_RE.match(s) else default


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
    1) Potong & gabung video_segments + framing -> base_video (1080x1920/rasio terpilih, fps = sumber, yuv420p, AAC 48kHz).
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
        # EVAL-10 R2: dulu dipaksa 30 fps -> sumber 25 fps dapat 1 frame ganda tiap 5 frame (gerak patah-patah).
        # Sekarang CFR = fps sumber (tidak pernah dinaikkan); 30 hanya bila fps sumber tak terbaca.
        out_fps = pick_output_fps(src_meta.get("fps")) or "30"

        for idx, seg in enumerate(video_segments):
            if progress_cb:
                progress_cb(18 + int((idx / max(1, n_seg)) * 32), f"Memotong segmen {idx + 1}/{n_seg} (presisi frame)...")
            s = max(0.0, float(seg.get("start") or seg.get("sourceStart") or 0))
            e = float(seg.get("end") or seg.get("sourceEnd") or (s + 1.0))
            dur = max(0.2, e - s)
            pre = max(0.0, s - 2.0)
            skip = s - pre
            seg_out = tmp_dir / f"seg_{idx:02d}.mp4"
            vf = f"setpts=PTS-STARTPTS,{base_vf},setsar=1,fps={out_fps},format=yuv420p"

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
                "-pix_fmt", "yuv420p", "-r", out_fps,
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
                cmd += ["-loop", "1", "-framerate", out_fps, "-i", str(fpath)]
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
            color = _nle_color(tl.get("color"), "#FFFFFF")
            op = _norm_opacity(tl.get("opacity"), 1.0)
            sw = max(0.0, float(tl.get("stroke_width") if tl.get("stroke_width") is not None else (tl.get("strokeW") or 2)))
            sc_col = _nle_color(tl.get("stroke_color") or tl.get("strokeColor"), "#000000")
            bg_col = _nle_color(tl.get("bg_color") or tl.get("bg"), "")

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
            "-pix_fmt", "yuv420p", "-r", out_fps,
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
