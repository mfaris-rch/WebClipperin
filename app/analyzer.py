"""Rekomendasi potongan menarik + konten lite (tanpa API eksternal).

Lite Mode selalu tersedia. Full AI (LLM) bersifat optional via app/ai.py
dan hanya me-rerank / memperkaya hasil heuristic ini.
"""
import re
import statistics
from collections import Counter

HOOK_WORDS = {
    "rahasia", "jangan", "gratis", "terbukti", "fakta", "ternyata", "bayangkan",
    "luar", "biasa", "gila", "mengejutkan", "penting", "waspada", "bahaya",
    "kesempatan", "trik", "tips", "cara", "mudah", "cepat", "viral", "bocoran",
    "eksklusif", "pertama", "terakhir", "wajib", "dilarang", "stop", "berhenti",
    "kesalahan", "mitos", "bukti", "hasil", "menang", "kalah", "sukses", "gagal",
    "kaget", "heran", "aneh", "unik", "langka", "hack", "triknya", "caranya",
    "lewatkan", "awas", "serius", "beneran", "asli",
    "secret", "free", "proven", "fact", "imagine", "amazing", "crazy",
    "shocking", "important", "warning", "danger", "trick", "easy", "fast",
    "exclusive", "first", "last", "mistake", "myth", "true", "false", "proof",
    "win", "lose", "success", "fail", "weird", "unique", "rare", "hack",
}

STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "untuk", "dengan", "ini", "itu",
    "adalah", "ada", "tidak", "nggak", "gak", "juga", "atau", "pada",
    "dalam", "sebagai", "lebih", "sangat", "bisa", "akan", "sudah", "telah",
    "karena", "jika", "kalau", "saat", "ketika", "oleh", "antara", "tentang",
    "seperti", "saya", "kamu", "kita", "mereka", "dia", "nya", "nah", "jadi",
    "tapi", "namun", "agar", "supaya", "pun", "sih", "dong", "deh", "kok",
    "nih", "tuh", "yuk", "ayo", "wah", "oh", "ya", "iya", "oke", "baik",
    "para", "setiap", "semua", "banyak", "sedikit", "satu", "dua", "tiga",
    "the", "and", "for", "with", "this", "that", "have", "from", "they",
    "you", "your", "are", "was", "were", "been", "has", "had", "will",
    "would", "there", "their", "what", "when", "where", "which", "who",
    "how", "not", "but", "all", "can", "just", "like", "out", "about",
    "apakah", "mana", "kapan", "mengapa", "kenapa", "bagaimana", "berapa",
    "masih", "saja", "hanya", "pasti", "tentu", "mungkin", "sekarang",
    "nanti", "kemudian", "lalu", "meskipun", "walaupun", "sebab", "akibat",
    "bagi", "demi", "hingga", "sampai", "sejak", "selama", "sementara",
    "serta", "tanpa", "bukan", "belum", "dapat", "harus", "perlu", "ingin",
    "mau", "coba", "lihat", "dengar", "kata", "bilang", "tahu", "kenal",
    "pikir", "rasa", "yaitu", "yakni", "ialah", "gimana", "dimana",
    "orang", "sesuatu", "hal", "waktu", "kali", "sini", "sana", "begitu",
    "begini", "demikian", "tersebut",
}

CATEGORIES = {
    "Viral": {"emoji": "🔥", "words": {"viral", "trending", "wow", "gila", "mengejutkan", "luar biasa"}},
    "Educational": {"emoji": "💡", "words": {"cara", "tips", "trik", "langkah", "belajar", "fakta", "penjelasan", "artinya", "yaitu"}},
    "Funny": {"emoji": "😂", "words": {"lucu", "ngakak", "kocak", "haha", "funny", "joke", "bercanda"}},
    "Emotional": {"emoji": "❤️", "words": {"sedih", "menangis", "bahagia", "haru", "cinta", "rindu", "kecewa", "marah", "takut", "khawatir"}},
    "Surprising": {"emoji": "😱", "words": {"ternyata", "mengejutkan", "tak terduga", "kaget", "heran", "aneh", "rahasia", "bocoran"}},
    "Story": {"emoji": "📖", "words": {"cerita", "kisah", "dulu", "akhirnya", "kemudian", "suatu hari", "pengalaman"}},
    "Advice": {"emoji": "🎯", "words": {"jangan", "sebaiknya", "saran", "ingat", "penting", "waspada", "hati-hati", "usahakan"}},
}


def split_sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def clean_sentence(s, max_len=65):
    s = s.strip()
    s = re.sub(r'["“”‘’«»]', "", s)
    s = re.sub(r"^['\-–—.\s]+", "", s)
    s = re.sub(r"['\-–—.\s]+$", "", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r",?\s*\b(kataku|katanya|ujarku|tanyaku|jawabku)\.?$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^(Ya|Tidak|Oh|Ah|Hmm|Eh)[,.\s]+", "", s, flags=re.IGNORECASE)
    s = s.strip()
    if len(s) > max_len:
        cut = s[:max_len].rsplit(" ", 1)[0]
        s = (cut if len(cut) > 20 else s[:max_len]) + "..."
    return s.strip()


def _clip(a, lo, hi):
    return max(lo, min(hi, a))


def _content_words(text):
    return [w for w in re.findall(r"[a-zA-Z]{5,}", text.lower()) if w not in STOPWORDS]


# kata kunci Indonesia -> keyword pencarian footage (Pexels/Pixabay, Inggris)
BROLL_MAP = [
    ({"uang", "duit", "kaya", "miliar", "juta", "investasi", "bisnis", "modal", "untung", "gaji"}, "money finance business"),
    ({"masak", "makanan", "resep", "dapur", "kuliner"}, "cooking food"),
    ({"olahraga", "lari", "gym", "sehat", "fitness"}, "fitness workout"),
    ({"belajar", "sekolah", "kuliah", "ilmu", "buku", "kelas"}, "studying books"),
    ({"kerja", "kantor", "karier", "meeting", "proyek"}, "office work"),
    ({"cinta", "nikah", "pacar", "keluarga", "anak"}, "family love"),
    ({"sedih", "menangis", "kecewa", "patah hati"}, "sad emotion"),
    ({"bahagia", "senang", "tertawa", "sukses", "menang"}, "happy success"),
    ({"takut", "horor", "hantu", "misteri"}, "dark mystery"),
    ({"alam", "pantai", "gunung", "hutan", "laut"}, "nature landscape"),
    ({"kota", "jalanan", "macet", "gedung"}, "city street"),
    ({"teknologi", "hp", "komputer", "ai", "internet", "aplikasi"}, "technology"),
    ({"mobil", "motor", "kendaraan"}, "car driving"),
    ({"musik", "lagu", "nyanyi", "konser"}, "music concert"),
    ({"hewan", "kucing", "anjing", "peliharaan"}, "pets animals"),
    ({"tips", "cara", "tutorial", "panduan"}, "tutorial how to"),
    ({"motivasi", "semangat", "inspirasi", "mimpi"}, "motivation inspiration"),
]


def suggest_broll(clip, n=3):
    """Saran b-roll: [(timestamp_rel, keyword_en)] untuk momen krusial clip."""
    text = (clip.get("transcript") or clip.get("text") or "").lower()
    start = float(clip.get("start", 0))
    dur = max(1.0, float(clip.get("end", 0)) - start)
    hits = []
    for id_words, kw in BROLL_MAP:
        if any(w in text for w in id_words):
            hits.append(kw)
    if not hits:
        # fallback berdasar kategori
        cat = clip.get("category", "")
        hits = {"Funny": ["funny laugh"], "Emotional": ["emotion"],
                "Educational": ["tutorial how to"], "Advice": ["motivation inspiration"],
                "Surprising": ["surprise shock"], "Viral": ["trending"],
                "Story": ["storytelling"]}.get(cat, ["lifestyle"])
    out = []
    for i, kw in enumerate(hits[:n]):
        out.append({"timestamp": round(start + dur * (i + 1) / (n + 1), 1),
                    "keyword": kw})
    return out


def categorize(text):
    low = text.lower()
    best, best_n = "Story", 0
    for cat, spec in CATEGORIES.items():
        n = sum(1 for w in spec["words"] if w in low)
        if n > best_n:
            best, best_n = cat, n
    return best


def _reasons(feats):
    reasons = []
    if feats["q"]:
        reasons.append("Ada pertanyaan memancing")
    if feats["hook"] >= 2:
        reasons.append("Kata hook yang kuat")
    if feats["excl"]:
        reasons.append("Penekanan kuat")
    if feats["nums"]:
        reasons.append("Ada angka/fakta")
    if feats["ez"] > 0.8:
        reasons.append("Energi suara tinggi")
    if feats["wps_z"] > 0.6:
        reasons.append("Tempo bicara cepat")
    if feats.get("heat", 0) >= 0.6:
        reasons.append("Paling sering diputar ulang")
    elif feats.get("heat", 0) >= 0.35:
        reasons.append("Sering diputar ulang")
    if feats["pos"]:
        reasons.append("Momen pembuka")
    if feats["standalone"]:
        reasons.append("Konteks mandiri")
    return reasons or ["Alur pembicaraan padat"]


def _fmt_mmss(sec):
    sec = max(0, int(round(float(sec or 0))))
    return f"{sec // 60:02d}:{sec % 60:02d}"


def _viral_reason_lite(feats, s=None, e=None):
    """Alasan 1 kalimat berbahasa Indonesia yang unik untuk mode Lite (tanpa LLM)."""
    parts = []
    if feats.get("heat", 0) >= 0.6:
        parts.append(f"paling sering diputar ulang ({int(round(feats['heat'] * 100))}% heatmap)")
    elif feats.get("heat", 0) >= 0.35:
        parts.append(f"engagement penonton tinggi ({int(round(feats['heat'] * 100))}% heatmap)")
    if feats.get("hook", 0) >= 2 or feats.get("q", 0):
        parts.append("kalimat pembukanya langsung memancing rasa ingin tahu")
    elif feats.get("excl", 0) or feats.get("nums", 0):
        parts.append("mengandung fakta angka atau penekanan yang kuat")
    if feats.get("ez", 0) > 0.6:
        parts.append("energi vokal terdengar antusias")
    ts_tag = f" pada {_fmt_mmss(s)}–{_fmt_mmss(e)}" if (s is not None and e is not None) else ""
    if not parts:
        return f"Alur pembicaraan padat dengan hook pembuka yang jelas{ts_tag}."
    joined = " dan ".join(parts[:2])
    return joined[0].upper() + joined[1:] + f"{ts_tag}."


def hook_first_sentence_score(text):
    """Nilai kekuatan hook pada kalimat pertama (0-100) + teks kalimat pertama."""
    sents = split_sentences(text)
    raw_first = sents[0] if sents else (text or "")[:140]
    first = clean_sentence(raw_first, 140)
    if not first:
        return 0.0, ""
    low = first.lower()
    pts = 20.0 if 12 <= len(first) <= 130 else 10.0
    kw_hits = sum(1 for kw in HOOK_WORDS if kw in low)
    pts += min(kw_hits, 2) * 25.0
    if "?" in first:
        pts += 22.0
    if "!" in first:
        pts += 12.0
    if re.search(r"\d+", first):
        pts += 12.0
    return round(_clip(pts, 0.0, 100.0), 1), first


def compute_viral_score(clip, llm_score=None, mode=None):
    """Hitung skor viral gabungan 4 faktor yang bisa dijelaskan:
    viral_score = 0.40*LLM + 0.25*heatmap + 0.20*audio_energy + 0.15*hook_kalimat_pertama
    """
    bd = clip.get("score_breakdown") or {}
    heatmap_pts = float(bd.get("heatmap", round(float(clip.get("heat", 0.0)) * 100.0, 1)))
    energy_pts = float(bd.get("audio_energy", 50.0))
    hook_pts = float(bd.get("hook_first_sentence", 50.0))
    if llm_score is not None:
        llm_pts = _clip(float(llm_score), 0.0, 100.0)
        eff_mode = mode or "gemini"
    else:
        llm_pts = _clip(float(bd.get("llm", 60.0)), 0.0, 100.0)
        eff_mode = mode or "lite"

    viral = (
        0.40 * llm_pts
        + 0.25 * heatmap_pts
        + 0.20 * energy_pts
        + 0.15 * hook_pts
    )
    clip["score"] = int(_clip(round(viral), 0, 100))
    clip["score_breakdown"] = {
        "llm": round(llm_pts, 1),
        "heatmap": round(heatmap_pts, 1),
        "audio_energy": round(energy_pts, 1),
        "hook_first_sentence": round(hook_pts, 1),
        "weights": {
            "llm": 0.40,
            "heatmap": 0.25,
            "audio_energy": 0.20,
            "hook_first_sentence": 0.15,
        },
        "mode": eff_mode,
    }
    return clip


def heatmap_score(heatmap, s, e):
    """Rata-rata intensitas Most Replayed (0-1) pada rentang [s, e].
    heatmap: [{'start_time','end_time','value'}] dari yt-dlp."""
    if not heatmap:
        return 0.0
    vals = [h.get("value") for h in heatmap
            if h.get("end_time", 0) > s and h.get("start_time", 0) < e
            and h.get("value")]
    if not vals:
        return 0.0
    return max(0.0, min(1.0, sum(vals) / len(vals)))


def _split_atomic_segments(segments):
    """Pecah segmen transkrip di tanda akhir kalimat (.!?…) secara proporsional
    agar batas awal/akhir clip tidak memotong tengah kalimat."""
    out = []
    for s, e, text in segments:
        text = re.sub(r"\s+", " ", str(text or "")).strip()
        if not text:
            continue
        dur = max(0.05, float(e) - float(s))
        parts = [p.strip() for p in re.split(r"(?<=[.!?…])\s+", text) if p.strip()]
        if len(parts) <= 1:
            out.append((float(s), float(e), text))
            continue
        total_ch = sum(len(p) for p in parts) or 1
        t_cur = float(s)
        for p in parts:
            pd = dur * len(p) / total_ch
            out.append((t_cur, t_cur + pd, p))
            t_cur += pd
    return out


def _nearest_quiet_time(energy, target_t, window=4.0):
    """Cari detik dengan energi suara terendah (jeda napas) di sekitar target_t."""
    if not energy:
        return target_t
    cands = [(t, v) for t, v in energy if abs(t - target_t) <= window]
    if not cands:
        return target_t
    return min(cands, key=lambda x: x[1])[0]


def find_clips(segments, energy, duration, max_clips=6, target=40.0, step=6.0,
               heatmap=None):
    """segments: [(start, end, text)]. energy: [(t_center, rms)]."""
    atomic = _split_atomic_segments(segments) if segments else []
    total_words = sum(len(s[2].split()) for s in atomic)
    total_dur = sum(max(0.1, s[1] - s[0]) for s in atomic) or 1.0
    gwps = total_words / total_dur

    er = [e for _, e in energy]
    emean = statistics.mean(er) if er else 0.0
    esd = statistics.pstdev(er) if len(er) > 1 else 1.0
    esd = esd or 1.0

    # Kumpulkan batas awal & akhir kalimat yang bersih (tanda baca atau jeda >= 0.45 dtk)
    start_bounds = []
    end_bounds = []
    for i, (ss, se, tx) in enumerate(atomic):
        prev_ended = (i == 0) or bool(re.search(r"[.!?…]$", atomic[i - 1][2]))
        prev_pause = (i > 0) and ((ss - atomic[i - 1][1]) >= 0.45)
        if prev_ended or prev_pause:
            start_bounds.append(ss)
        is_end_punct = bool(re.search(r"[.!?…]$", tx))
        next_pause = (i + 1 < len(atomic)) and ((atomic[i + 1][0] - se) >= 0.45)
        if is_end_punct or next_pause or i == len(atomic) - 1:
            end_bounds.append(se)

    def energy_z(s, e):
        vals = [v for t, v in energy if s <= t <= e]
        if not vals:
            return 0.0
        return _clip((statistics.mean(vals) - emean) / esd, -2.0, 2.0)

    def snap(t0, t1):
        s, e = t0, t1
        if atomic:
            # 1) Cari awal kalimat bersih terdekat di sekitar t0
            c_starts = [b for b in start_bounds if t0 - 8.0 <= b <= t0 + 10.0]
            if c_starts:
                s = min(c_starts, key=lambda b: abs(b - t0))
            else:
                cs = [sg[0] for sg in atomic if t0 - 3.0 <= sg[0] <= t0 + 6.0]
                if cs:
                    s = min(cs, key=lambda b: abs(b - t0))

            # 2) Cari akhir kalimat bersih agar pembicaraan selesai utuh (22–65 dtk)
            min_e = s + 20.0
            max_e = min(duration, s + 65.0)
            c_ends = [b for b in end_bounds if min_e <= b <= max_e]
            if c_ends:
                e = min(c_ends, key=lambda b: abs(b - (s + target)))
            else:
                ce = [sg[1] for sg in atomic if min_e <= sg[1] <= max_e]
                if ce:
                    e = min(ce, key=lambda b: abs(b - (s + target)))
                else:
                    e = min(duration, max(s + 15.0, t1))

            # Beri ruang napas tipis agar suku kata awal/akhir tidak terpotong mendadak
            s = max(0.0, s - 0.15)
            e = min(duration, e + 0.25)
        else:
            # Mode tanpa transkrip: snap ke jeda napas / titik energi audio terendah
            s = max(0.0, _nearest_quiet_time(energy, t0, window=3.5))
            e = min(duration, _nearest_quiet_time(energy, t1, window=4.5))
            if e - s < 15.0:
                e = min(duration, s + target)
        return s, e

    candidates = []
    seen_ranges = set()
    t = 0.0
    while t + 12.0 <= duration:
        t1 = min(t + target, duration)
        s, e = snap(t, t1)
        rng_key = (round(s, 1), round(e, 1))
        if e - s >= 12.0 and rng_key not in seen_ranges:
            seen_ranges.add(rng_key)
            text = " ".join(sg[2] for sg in atomic if sg[1] > s + 0.2 and sg[0] < e - 0.2)
            words = text.split()
            low = text.lower()
            hook = sum(1 for kw in HOOK_WORDS if kw in low)
            q = text.count("?")
            excl = text.count("!")
            nums = len(re.findall(r"\d+", text))
            wps = len(words) / max(1.0, e - s)
            wps_z = _clip((wps - gwps) / max(0.5, gwps), -2.0, 2.0)
            ez = energy_z(s, e)
            pos = 2.0 if s < 45.0 else (1.5 if s > 0.85 * duration else 0.0)
            # heatmap YouTube (Most Replayed): data engagement asli penonton
            heat = heatmap_score(heatmap, s, e)
            # standalone context: mulai di awal kalimat & selesai di akhir kalimat utuh
            sents = split_sentences(text)
            clean_start = bool(text.strip()[:1].isupper())
            clean_end = bool(re.search(r"[.!?…]$", text.strip()))
            standalone = bool(sents and len(sents[0]) > 8 and clean_start and clean_end)
            hook_pts, first_sent = hook_first_sentence_score(text)
            energy_pts = round(_clip((ez + 2.0) / 4.0, 0.0, 1.0) * 100.0, 1)
            heatmap_pts = round(heat * 100.0, 1)
            # skor konten teks lokal (0-100) sebagai proxy LLM pada Lite Mode
            completeness = 3.0 if standalone else (-2.0 if (text.strip() and not clean_end) else 0.0)
            if text.strip():
                text_raw = (
                    3.0 * min(hook, 4)
                    + 4.0 * min(q, 2)
                    + 2.0 * min(excl, 3)
                    + 1.5 * min(nums, 3)
                    + 1.5 * wps_z
                    + pos
                    + completeness
                )
                lite_llm_pts = round(_clip(42.0 + text_raw * 2.1, 20.0, 96.0), 1)
            else:
                # mode tanpa transkrip (live/gaming): nilai dari energi audio & heatmap
                lite_llm_pts = round(_clip(40.0 + 14.0 * ez + 35.0 * heat, 20.0, 92.0), 1)
                hook_pts = round(_clip(35.0 + 12.0 * ez + 25.0 * heat, 20.0, 85.0), 1)

            raw = (
                3.0 * min(hook, 4)
                + 4.0 * min(q, 2)
                + 2.0 * min(excl, 3)
                + 1.5 * min(nums, 3)
                + 2.0 * ez
                + 1.5 * wps_z
                + pos
                + completeness
                + 6.0 * heat  # sinyal terkuat: perilaku penonton sungguhan
            )
            feats = {"q": q, "hook": hook, "excl": excl, "nums": nums,
                     "ez": ez, "wps_z": wps_z, "pos": s < 45.0, "standalone": standalone,
                     "heat": round(heat, 2)}

            ranked = sorted(
                sents,
                key=lambda x: (sum(1 for kw in HOOK_WORDS if kw in x.lower())
                               + 2 * x.count("?") + x.count("!")
                               - (0 if 12 <= len(x) <= 110 else 5)),
                reverse=True,
            )
            if text.strip():
                hook_sent = first_sent or (
                    clean_sentence(ranked[0], 120) if ranked else clean_sentence(text[:120], 120)
                )
                viral_reason = _viral_reason_lite(feats, s=s, e=e)
                reasons = _reasons(feats)
            else:
                mm_s, mm_e = _fmt_mmss(s), _fmt_mmss(e)
                pos_lbl = "awal video" if s < 0.2 * duration else ("klimaks akhir" if e > 0.8 * duration else "bagian tengah")
                if heat >= 0.45:
                    hook_sent = f"Puncak replay penonton di {mm_s}–{mm_e} ({pos_lbl})"
                elif ez >= 0.65:
                    hook_sent = f"Lonjakan energi vokal pada {mm_s}–{mm_e} ({pos_lbl})"
                else:
                    hook_sent = f"Sorotan audio dinamis di {pos_lbl} ({mm_s}–{mm_e})"
                if heat > 0:
                    viral_reason = (
                        f"Lonjakan heatmap {int(round(heat * 100))}% dan energi audio "
                        f"{int(round(energy_pts))}/100 pada {mm_s}–{mm_e}."
                    )
                else:
                    viral_reason = (
                        f"Puncak energi audio {int(round(energy_pts))}/100 di {pos_lbl} "
                        f"({mm_s}–{mm_e}) tanpa transkrip."
                    )
                reasons = [r for r in _reasons(feats) if r != "Alur pembicaraan padat"] + ["Mode audio + heatmap"]

            cand = {
                "start": round(s, 1), "end": round(e, 1),
                "duration": round(e - s, 1),
                "raw_score": round(raw, 2),
                "heat": round(heat, 2),
                "reasons": reasons,
                "viral_reason": viral_reason,
                "category": categorize(text) if text.strip() else ("Viral" if heat >= 0.45 else "Story"),
                "hook": hook_sent,
                "first_sentence": first_sent or hook_sent,
                "text": text[:1200],
                "score_breakdown": {
                    "llm": lite_llm_pts,
                    "heatmap": heatmap_pts,
                    "audio_energy": energy_pts,
                    "hook_first_sentence": hook_pts,
                },
            }
            compute_viral_score(cand, llm_score=None, mode="lite")
            candidates.append(cand)
        t += step

    # NMS: hindari tumpang tindih
    candidates.sort(key=lambda c: (c["raw_score"], c["score"]), reverse=True)
    picked = []
    for c in candidates:
        if all(min(c["end"], p["end"]) - max(c["start"], p["start"]) < 8.0 for p in picked):
            picked.append(c)
        if len(picked) >= max_clips:
            break
    for c in picked:
        c.pop("raw_score", None)
    picked.sort(key=lambda c: (-c["score"], c["start"]))
    return picked


# ---------- konten lite (tanpa API) ----------

def keywords(text, n=3):
    freq = Counter(_content_words(text))
    return [w for w, _ in freq.most_common(n)]


def _ranked_sentences(text):
    sents = [clean_sentence(s, 120) for s in split_sentences(text)]
    sents = [s for s in sents if 10 <= len(s) <= 120]
    return sorted(
        sents,
        key=lambda x: (sum(1 for kw in HOOK_WORDS if kw in x.lower())
                       + 2 * x.count("?") + x.count("!")),
        reverse=True,
    )


def clean_title(s, max_len=60):
    """Judul rapi: potong di akhir kalimat bila bisa, tanpa '...' menggantung."""
    s = clean_sentence(s, 9999)
    s = s.rstrip(".")
    if len(s) <= max_len:
        return s
    for ender in ("?", "!"):
        idx = s.rfind(ender, 0, max_len)
        if idx > 20:
            return s[:idx + 1].strip()
    idx = s.rfind(".", 0, max_len)
    if idx > 20:
        return s[:idx + 1].strip()
    cut = s[:max_len].rsplit(" ", 1)[0]
    return cut if len(cut) > 20 else s[:max_len]


def suggest_titles(clip):
    ranked = _ranked_sentences(clip["text"])
    titles = []
    # prioritaskan kalimat yang muat utuh
    for s in ranked:
        if len(s) <= 60:
            t = clean_title(s)
            if t and t.lower() not in {x.lower() for x in titles}:
                titles.append(t)
        if len(titles) == 2:
            break
    for s in ranked:
        t = clean_title(s)
        if t and t.lower() not in {x.lower() for x in titles}:
            titles.append(t)
        if len(titles) == 3:
            break
    while len(titles) < 3:
        titles.append("Momen Tak Terduga Ini")
    seen, out = set(), []
    for t in titles:
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out[:3]


def lite_content(clip, video_title=""):
    """Konten upload versi lite: judul + hook + caption + hashtag."""
    text = (clip.get("text") or "").strip()
    if not text:
        base_title = (video_title or "Video").strip()[:36]
        mm_s = _fmt_mmss(clip.get("start") or 0)
        return {
            "titles": [
                f"Momen {mm_s} — {base_title}"[:60],
                f"Sorotan {mm_s}! {base_title}"[:60],
                f"Bagian Puncak {mm_s} — {base_title}"[:60],
            ],
            "recommended": 0,
            "hook": clip.get("hook") or f"Sorotan menarik di {mm_s} — tonton sampai habis!",
            "caption": f"Potongan momen {mm_s} dari {video_title[:80]}." if video_title else f"Potongan momen terbaik pada {mm_s}.",
            "hashtags": ["shorts", "clips", "highlight"],
            "mode": "lite",
        }
    titles = suggest_titles(clip)
    ranked = _ranked_sentences(clip["text"])
    hook = ""
    for s in ranked:
        if "?" in s or "!" in s:
            hook = clean_sentence(s, 100)
            break
    hook = hook or (clean_sentence(ranked[0], 100) if ranked else "")
    kws = keywords(clip["text"], 5)
    caption = hook
    if video_title:
        caption += f" Potongan dari video {video_title[:60]}."
    hashtags = ["shorts", "clips"] + kws[:3]
    return {
        "titles": titles,
        "recommended": 0,
        "hook": hook,
        "caption": caption[:280],
        "hashtags": hashtags[:6],
        "mode": "lite",
    }


def make_description(title, clip, info, hashtags=None):
    tags = " ".join(f"#{h}" for h in (hashtags or keywords(clip["text"], 3))[:4])
    return (
        f"{title}\n\n"
        f"Potongan terbaik dari: {info.get('title', '')}\n"
        f"Tonton video lengkapnya: {info.get('webpage_url', '')}\n\n"
        f"{tags}".strip()
    )
