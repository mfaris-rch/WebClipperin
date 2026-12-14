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
# Satu-satunya sumber path folder data (dipakai juga oleh db & pipeline).
# CLIPKU_DATA_DIR hanya untuk mengisolasi test suite dari data/ asli (AUDIT-F05).
DATA = Path(os.environ.get("CLIPKU_DATA_DIR") or (BASE / "data")).resolve()
DATA.mkdir(parents=True, exist_ok=True)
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
    "youtube_api_key": "",        # opsional: YouTube Data API v3 key untuk trending resmi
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


_SETTINGS_ENUMS = {
    "ai_mode": {"lite", "full"},
    "subtitle_style": {"clean", "bold", "highlight", "minimal", "pill", "hormozi", "mega_impact"},
    "subtitle_size": {"S", "M", "L"},
    "subtitle_position": {"top", "center", "bottom"},
    "format": {"9:16", "1:1", "16:9"},
    "video_quality": {"720p", "1080p"},
    "crop_position": {"left", "center", "right"},
    "highlight_color": {"yellow", "green", "cyan", "pink", "orange", "white", "blue", "red"},
    "social_preset": {"tiktok", "reels", "shorts"},
}

_SETTINGS_BOOLS = {
    "subtitle_enabled", "whisper_karaoke", "whisper_fallback",
    "smart_crop", "silence_cut", "music",
}


def validate_settings_patch(patch) -> dict:
    """Validasi seluruh field patch sebelum disimpan; tolak bila ada key tak dikenal atau nilai salah."""
    if not isinstance(patch, dict):
        raise ValueError("Payload patch pengaturan harus berupa objek JSON.")
    validated = {}
    for k, v in patch.items():
        if k not in DEFAULT_SETTINGS:
            raise ValueError(f"Key pengaturan tidak dikenal: '{k}'.")
        if k in _SETTINGS_ENUMS:
            if not isinstance(v, str) or v not in _SETTINGS_ENUMS[k]:
                opts = ", ".join(sorted(_SETTINGS_ENUMS[k]))
                raise ValueError(f"Nilai '{k}' tidak valid (harus salah satu dari: {opts}).")
            validated[k] = v
        elif k in _SETTINGS_BOOLS:
            if not isinstance(v, bool):
                raise ValueError(f"Nilai '{k}' harus berupa boolean (true/false).")
            validated[k] = v
        elif k == "max_duration":
            if isinstance(v, bool) or not isinstance(v, int):
                raise ValueError("Nilai 'max_duration' harus berupa bilangan bulat (integer).")
            if v != 0 and not (60 <= v <= 36000):
                raise ValueError("Nilai 'max_duration' harus 0 (tanpa batas) atau antara 60 hingga 36000 detik.")
            validated[k] = v
        elif k == "subtitle_offset_ms":
            if isinstance(v, bool) or not isinstance(v, int):
                raise ValueError("Nilai 'subtitle_offset_ms' harus berupa bilangan bulat (integer).")
            if not (-2000 <= v <= 2000):
                raise ValueError("Nilai 'subtitle_offset_ms' harus antara -2000 hingga 2000 ms.")
            validated[k] = v
        elif k == "youtube_api_key":
            if not isinstance(v, str):
                raise ValueError("Nilai 'youtube_api_key' harus berupa teks (string).")
            if len(v.strip()) > 200:
                raise ValueError("Nilai 'youtube_api_key' terlalu panjang (maks 200 karakter).")
            validated[k] = v.strip()
    return validated


def save_settings(patch):
    validated = validate_settings_patch(patch)
    cur = get_settings()
    cur.update(validated)
    SETTINGS_PATH.write_text(json.dumps(cur, indent=2), encoding="utf-8")
    return cur


# ---------- status layanan (tidak membocorkan secret) ----------

def gemini_api_key():
    return os.environ.get("GEMINI_API_KEY", "").strip()


def youtube_api_key():
    env_k = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if env_k:
        return env_k
    return str(get_settings().get("youtube_api_key") or "").strip()


def youtube_api_configured():
    return bool(youtube_api_key())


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


_GEMINI_STATUS = {"ok": None, "status": ""}


def set_gemini_status(ok: bool, status: str):
    _GEMINI_STATUS["ok"] = bool(ok)
    _GEMINI_STATUS["status"] = (status or "").strip()


def get_gemini_status() -> tuple[bool, str]:
    if not gemini_api_key():
        return False, "Belum dikonfigurasi (Lite Mode)"
    if _GEMINI_STATUS["ok"] is None:
        return True, f"Dikonfigurasi ({gemini_model()})"
    return bool(_GEMINI_STATUS["ok"]), _GEMINI_STATUS["status"]


def service_status():
    s = dict(get_settings())
    yt_cfg = youtube_api_configured()
    # Jangan pernah bocorkan raw API key ke frontend
    s["youtube_api_key"] = ""
    ck = DATA / "cookies.txt"
    gem_ok, gem_msg = get_gemini_status()
    return {
        "settings": s,
        "ai_configured": ai_configured(),
        "ai_provider": ai_provider(),
        "ai_mode_effective": "full" if (s["ai_mode"] == "full" and ai_configured()) else "lite",
        "ai_model": ai_model() if ai_configured() else "",
        "gemini_ok": gem_ok,
        "gemini_status": gem_msg,
        "youtube_api_configured": yt_cfg,
        "youtube_trend_source": "YouTube API v3 (Resmi)" if yt_cfg else "Fallback yt-dlp",
        "whisper_available": whisper_available(),
        "whisper_karaoke_effective": bool(s["whisper_karaoke"] and whisper_available()),
        "cv2_available": cv2_available(),
        "smart_crop_effective": bool(s["smart_crop"] and cv2_available()),
        "ffmpeg_ok": ffmpeg_ok(),
        "ffmpeg_version": ffmpeg_version(),
        # status cookies manual (dipakai duluan bila ada & valid)
        "cookies_txt": bool(ck.exists() and ck.stat().st_size > 100),
    }
