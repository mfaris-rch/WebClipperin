"""Konfigurasi ClipKu: .env (stdlib saja), settings.json, status layanan.

API key TIDAK PERNAH dikirim ke frontend. Endpoint /api/settings hanya
mengembalikan status boolean (configured / tidak).
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data"
DATA.mkdir(exist_ok=True)
SETTINGS_PATH = DATA / "settings.json"

DEFAULT_SETTINGS = {
    "ai_mode": "full",            # lite | full (full otomatis fallback ke lite bila key kosong)
    "subtitle_enabled": True,
    "subtitle_style": "bold",     # clean | bold | highlight | minimal
    "subtitle_size": "M",         # S | M | L
    "subtitle_position": "bottom",  # top | center | bottom
    "subtitle_offset_ms": 0,      # kalibrasi -500..+500 ms
    "format": "9:16",             # 9:16 | 1:1 | 16:9
    "video_quality": "1080p",     # 720p | 1080p
    "crop_position": "center",    # left | center | right
    "whisper_karaoke": False,     # karaoke per-kata (butuh faster-whisper)
    "whisper_fallback": False,    # pakai whisper bila caption tak ada
    "max_duration": 36000,        # detik (10 jam), 0 = tanpa batas
    # --- fitur pro ---
    "smart_crop": True,           # auto-reframing ikut wajah / pembicara aktif (butuh opencv)
    "silence_cut": False,         # potong jeda hening > 1.2 dtk
    "music": False,               # musik latar + auto-ducking
    "highlight_color": "yellow",  # yellow|green|cyan|pink|orange|white
    "social_preset": "tiktok",    # tiktok|reels|shorts (zona aman)
}


def load_dotenv():
    """Parser .env minimal tanpa dependency."""
    env_path = BASE / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip("'\"")
        if k and k not in os.environ:
            os.environ[k] = v


load_dotenv()


def get_settings():
    try:
        saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    except Exception:
        saved = {}
    merged = dict(DEFAULT_SETTINGS)
    for k in merged:
        if k in saved:
            merged[k] = saved[k]
    return merged


def save_settings(patch):
    cur = get_settings()
    for k in DEFAULT_SETTINGS:
        if k in patch:
            cur[k] = patch[k]
    SETTINGS_PATH.write_text(json.dumps(cur, indent=2), encoding="utf-8")
    return cur


# ---------- status layanan (tidak membocorkan secret) ----------

def gemini_api_key():
    return os.environ.get("GEMINI_API_KEY", "").strip()


def gemini_model():
    return os.environ.get("GEMINI_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"


def gemini_base_url():
    return os.environ.get(
        "GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta"
    ).strip().rstrip("/")


def ai_provider():
    if gemini_api_key():
        return "gemini"
    if os.environ.get("AI_API_KEY", "").strip():
        return "openai"
    return ""


def ai_configured():
    return bool(gemini_api_key() or os.environ.get("AI_API_KEY", "").strip())


def ai_base_url():
    return os.environ.get("AI_API_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")


def ai_model():
    if gemini_api_key():
        return gemini_model()
    return os.environ.get("AI_MODEL", "openrouter/auto")


def whisper_available():
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def cv2_available():
    try:
        import cv2  # noqa: F401
        return True
    except Exception:
        return False


def ffmpeg_ok():
    return shutil.which("ffmpeg") is not None


def ffmpeg_version():
    try:
        r = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, timeout=10)
        return (r.stdout or "").splitlines()[0][:80] if r.returncode == 0 else ""
    except Exception:
        return ""


def service_status():
    s = get_settings()
    ck = DATA / "cookies.txt"
    return {
        "settings": s,
        "ai_configured": ai_configured(),
        "ai_provider": ai_provider(),
        "ai_mode_effective": "full" if (s["ai_mode"] == "full" and ai_configured()) else "lite",
        "ai_model": ai_model() if ai_configured() else "",
        "whisper_available": whisper_available(),
        "whisper_karaoke_effective": bool(s["whisper_karaoke"] and whisper_available()),
        "cv2_available": cv2_available(),
        "smart_crop_effective": bool(s["smart_crop"] and cv2_available()),
        "ffmpeg_ok": ffmpeg_ok(),
        "ffmpeg_version": ffmpeg_version(),
        # status cookies manual (dipakai duluan bila ada & valid)
        "cookies_txt": bool(ck.exists() and ck.stat().st_size > 100),
    }
