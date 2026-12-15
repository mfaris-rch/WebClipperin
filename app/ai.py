"""AI abstraction ClipKu — Gemini 4 Hydrogen (Google AI Studio) + fallback OpenAI-compatible.

- API key hanya dibaca dari environment / .env di BACKEND (GEMINI_API_KEY / AI_API_KEY).
- Frontend tidak pernah menerima key.
- Jika API tidak tersedia / gagal: kembalikan None -> caller memakai Lite Mode.
- Tidak ada model lokal berat, tidak ada GPU, tidak ada dependency baru (stdlib urllib).
"""
import json
import logging
import re
import time
import urllib.error
import urllib.request

from . import config

logger = logging.getLogger("clipku.ai")

# EVAL-10 #6: error sementara (kuota/server sibuk/timeout/koneksi) dicoba ulang 1x dengan jeda
# sebelum turun ke LITE. Error permanen (400/401/403/404) tidak dicoba ulang.
GEMINI_RETRY_STATUS = {429, 500, 502, 503, 504}
GEMINI_RETRY_DELAY = 2.0

SYSTEM_ID = (
    "Kamu adalah ahli strategi video pendek (Shorts/Reels/TikTok) berbahasa Indonesia. "
    "Utamakan Bahasa Indonesia; gunakan Bahasa Inggris hanya bila transkrip seluruhnya berbahasa Inggris. "
    "Jawabanmu HARUS berupa JSON valid saja, tanpa teks lain."
)


def _post_gemini(system, user, max_tokens=1100, timeout=60):
    key = config.gemini_api_key()
    if not key:
        return None
    model = config.gemini_model()
    url = f"{config.gemini_base_url()}/models/{model}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-goog-api-key": key,
        },
    )
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = json.loads(r.read().decode("utf-8"))
            parts = (((body.get("candidates") or [{}])[0]).get("content") or {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
            if text:
                config.set_gemini_status(True, f"Terhubung ({model})")
                return text
            config.set_gemini_status(False, f"Respon Gemini kosong ({model})")
            logger.warning("Gemini API returned empty response for model=%s", model)
            return None
        except urllib.error.HTTPError as e:
            code = getattr(e, "code", 0)
            reason_map = {
                400: "Request tidak valid",
                401: "API key salah / tidak sah",
                403: "Akses ditolak / API key tidak diizinkan",
                404: f"Model '{model}' tidak ditemukan",
                429: "Kuota / rate limit habis",
            }
            msg = f"HTTP {code}: {reason_map.get(code, str(getattr(e, 'reason', 'error')))}"
            retry = code in GEMINI_RETRY_STATUS
        except OSError as e:  # TimeoutError, URLError (DNS/koneksi), socket error
            msg = ("Timeout menghubungi Gemini API" if isinstance(e, TimeoutError)
                   else f"Koneksi Gemini gagal: {type(e).__name__}")
            retry = True
        except Exception as e:
            msg = f"Koneksi Gemini gagal: {type(e).__name__}"
            retry = False
        if retry and attempt == 1:
            logger.warning("Gemini API error (%s) model=%s, coba ulang 1x dalam %.0f dtk",
                           msg, model, GEMINI_RETRY_DELAY)
            time.sleep(GEMINI_RETRY_DELAY)
            continue
        config.set_gemini_status(False, msg)
        logger.warning("Gemini API error (%s) model=%s", msg, model)
        return None


def _post_openai(system, user, max_tokens=900, timeout=60):
    cfg_key = config.os.environ.get("AI_API_KEY", "").strip()
    if not cfg_key:
        return None
    url = config.ai_base_url() + "/chat/completions"
    payload = {
        "model": config.os.environ.get("AI_MODEL", "openrouter/auto"),
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "max_tokens": max_tokens,
        "temperature": 0.6,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + cfg_key,
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "ClipKu",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = json.loads(r.read().decode("utf-8"))
        return body["choices"][0]["message"]["content"]
    except Exception:
        return None


def _extract_json(text):
    if not text:
        return None
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    try:
        return json.loads(cleaned)
    except Exception:
        pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(cleaned[start:end + 1])
        except Exception:
            return None
    return None


def _chat_json(system, user, max_tokens=1100):
    if not config.ai_configured():
        return None
    text = None
    if config.gemini_api_key():
        text = _post_gemini(system, user, max_tokens=max_tokens)
    if text is None and config.os.environ.get("AI_API_KEY", "").strip():
        text = _post_openai(system, user, max_tokens=max_tokens)
    return _extract_json(text)


# ---------- Full AI: Gemini viral scoring ----------

RERANK_PROMPT = """Nilai kandidat clip video pendek berikut (skor LLM 0-100) berdasarkan kekuatan momen viral:
hook pembuka, emosi, kejutan, pertanyaan memancing, kejelasan konteks mandiri, dan nilai bagi penonton.
JANGAN menjanjikan viral.
Kembalikan JSON persis seperti format:
{{"clips":[{{"index":0,"score":84,"category":"Educational","reason":"1 kalimat alasan kenapa momen ini menarik/viral (hook kuat/emosi/kejutan/pertanyaan)."}}]}}
Aturan:
- Kategori valid: Viral, Educational, Funny, Emotional, Surprising, Story, Advice.
- reason: WAJIB 1 kalimat singkat & jelas (maks 22 kata). Bahasa Indonesia dulu; jika transkrip seluruhnya Inggris boleh Bahasa Indonesia natural atau Inggris.
- Kandidat yang isinya iklan, sponsor, atau promosi kanal/aplikasi/media yang BUKAN isi utama video
  (mis. "download aplikasi kami", "cara install aplikasi kanal ini", "subscribe", "link di deskripsi"): skor maks 20.
- Nilai setiap index kandidat yang diberikan.

Kandidat:
{candidates}
"""


def rerank_clips(clips):
    """-> {index: {score, category, reason}} atau None bila AI tak tersedia/gagal."""
    if not clips:
        return None
    cands = []
    for i, c in enumerate(clips):
        first = c.get("first_sentence") or c.get("hook") or ""
        bd = c.get("score_breakdown") or {}
        cands.append(
            f"[{i}] {c['start']:.0f}-{c['end']:.0f}s | kalimat_pertama: {first[:140]} "
            f"| heatmap:{bd.get('heatmap', 0)} audio:{bd.get('audio_energy', 50)} "
            f"| teks: {c.get('text','')[:260]}"
        )
    data = _chat_json(SYSTEM_ID, RERANK_PROMPT.format(candidates="\n".join(cands)))
    if not data or not isinstance(data.get("clips"), list):
        return None
    out = {}
    valid_cats = {"Viral", "Educational", "Funny", "Emotional", "Surprising", "Story", "Advice"}
    for item in data["clips"]:
        try:
            idx = int(item["index"])
            score = max(0, min(100, int(round(float(item["score"])))))
            cat = str(item.get("category", "Story")).strip().capitalize()
            if cat not in valid_cats:
                cat = "Story"
            reason = re.sub(r"\s+", " ", str(item.get("reason", "")).strip())[:180]
            out[idx] = {"score": score, "category": cat, "reason": reason}
        except Exception:
            continue
    return out or None


# ---------- Full AI: title / hook / caption / hashtags ----------

CONTENT_PROMPT = """Buatkan konten upload video pendek (Shorts/Reels/TikTok) dari clip berikut.
Utamakan Bahasa Indonesia; gunakan Bahasa Inggris hanya bila transkrip seluruhnya berbahasa Inggris.
JANGAN clickbait yang tidak sesuai isi. Kembalikan JSON:
{{"titles":["...","...","..."],"recommended":0,"hook":"...","caption":"...","hashtags":["..."]}}
- titles: 3 judul singkat (maks 60 karakter), recommended = index judul terbaik (0-2)
- hook: 1 kalimat pembuka caption yang memancing (maks 100 karakter)
- caption: 2-3 kalimat deskripsi santai (maks 250 karakter)
- hashtags: 3-5 hashtag TANPA tanda # (contoh: ["shorts","bisnis"])

Video: {video_title}
Clip {start:.0f}-{end:.0f} detik. Transkrip clip:
{transcript}
"""


def generate_content(clip, video_title):
    """-> dict(titles, recommended, hook, caption, hashtags) atau None."""
    data = _chat_json(
        SYSTEM_ID,
        CONTENT_PROMPT.format(
            video_title=video_title[:120],
            start=clip["start"], end=clip["end"],
            transcript=clip.get("text", "")[:600],
        ),
    )
    if not data:
        return None
    titles = [str(t)[:70] for t in (data.get("titles") or [])][:3]
    if not titles:
        return None
    try:
        rec = int(data.get("recommended", 0))
    except Exception:
        rec = 0
    rec = max(0, min(len(titles) - 1, rec))
    hashtags = [str(h).lstrip("#")[:30] for h in (data.get("hashtags") or [])][:6]
    return {
        "titles": titles,
        "recommended": rec,
        "hook": str(data.get("hook", ""))[:140],
        "caption": str(data.get("caption", ""))[:300],
        "hashtags": hashtags or ["shorts"],
    }
