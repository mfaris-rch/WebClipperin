"""Subtitle ClipKu — ringan, via ASS + FFmpeg (tanpa library subtitle berat).

Sumber:
- words: [(start, end, text)] word-level dari Whisper -> karaoke per-kata.
- segments: [(start, end, text)] dari caption/transcript -> per-baris.

Style: clean | bold | highlight | minimal
Ukuran: S | M | L   Posisi: top | center | bottom (safe area)
"""
import re
from itertools import combinations

BASE_SIZES = {"S": 44, "M": 54, "L": 66}
ALIGN = {"top": 8, "center": 5, "bottom": 2}
MARGIN_V = {"top": 120, "center": 60, "bottom": 450}

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
Collisions: Normal
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{styles}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

# Name, size_mult, bold, primary, outline_w, shadow, [font, spacing]
STYLE_DEFS = {
    "clean":       dict(size=1.0,  bold=0,  primary="&H00FFFFFF", outline=3,   shadow=2),
    "bold":        dict(size=1.04, bold=-1, primary="&H00FFFFFF", outline=4,   shadow=2),
    "highlight":   dict(size=1.04, bold=-1, primary="&H0000FFFF", outline=4,   shadow=2),
    "pill":        dict(size=1.06, bold=-1, primary="&H00FFFFFF", outline=2,   shadow=3),
    "hormozi":     dict(size=1.08, bold=-1, primary="&H00FFFFFF", outline=6,   shadow=3),
    "mega_impact": dict(size=1.35, bold=-1, primary="&H00FFFFFF", outline=5.0, shadow=3.0, font="DejaVu Sans", spacing=0),
    "minimal":     dict(size=0.84, bold=0,  primary="&H00FFFFFF", outline=2,   shadow=1),
}


# warna highlight karaoke / box aktif (format ASS &HAABBGGRR)
HIGHLIGHT_COLORS = {
    "blue":   "&H00FF6600",
    "yellow": "&H0000FFFF",
    "green":  "&H0000EE00",
    "cyan":   "&H00FFFF00",
    "pink":   "&H00FF80FF",
    "orange": "&H000080FF",
    "red":    "&H004422FF",
    "white":  "&H00FFFFFF",
}

_LIGHT_BG_COLORS = {"yellow", "cyan", "white"}

# preset zona aman platform -> margin vertikal subtitle
SOCIAL_PRESETS = {
    "tiktok": {"label": "TikTok", "format": "9:16"},
    "reels":  {"label": "Instagram Reels", "format": "9:16"},
    "shorts": {"label": "YouTube Shorts", "format": "9:16"},
}


def _style_line(name, style, size, position, highlight_color="yellow", preset="shorts"):
    d = STYLE_DEFS[style]
    fs = int(BASE_SIZES[size] * d["size"])
    # highlight: kata dasar putih, kata terucap -> warna pilihan (efek karaoke {\k})
    primary = HIGHLIGHT_COLORS.get(highlight_color, HIGHLIGHT_COLORS["yellow"]) \
        if style == "highlight" else d["primary"]
    secondary = "&H00FFFFFF" if style == "highlight" else d["primary"]
    margin_v = dict(MARGIN_V)
    # preset zona aman tiap platform (22%–25% dari bawah PlayResY=1920 agar pas di atas tombol UI)
    if position == "bottom":
        margin_v["bottom"] = {"tiktok": 480, "reels": 450, "shorts": 420}.get(preset, 450)
    elif position == "top":
        margin_v["top"] = {"tiktok": 200, "reels": 180, "shorts": 140}.get(preset, 140)
    font = d.get("font", "DejaVu Sans")
    spacing = d.get("spacing", 0)
    base_line = (
        f"Style: {name},{font},{fs},{primary},{secondary},"
        f"&H00000000,&H99000000,{d['bold']},0,0,0,100,100,{spacing},0,1,"
        f"{d['outline']},{d['shadow']},{ALIGN[position]},72,72,{margin_v[position]},1"
    )
    if style == "pill":
        box_col = HIGHLIGHT_COLORS.get(highlight_color, HIGHLIGHT_COLORS["blue"])
        txt_col = "&H00111111" if highlight_color in _LIGHT_BG_COLORS else "&H00FFFFFF"
        active_line = (
            f"Style: {name}_active,DejaVu Sans,{fs},{txt_col},{txt_col},"
            f"{box_col},{box_col},-1,0,0,0,100,100,0,0,3,"
            f"10,0,{ALIGN[position]},72,72,{margin_v[position]},1"
        )
        return base_line + "\n" + active_line
    return base_line


def fmt_time(s):
    s = max(0.0, s)
    h = int(s // 3600)
    m = int(s % 3600 // 60)
    return f"{h}:{m:02d}:{s % 60:05.2f}"


def _clean(w):
    return w.replace("{", "").replace("}", "").replace("\\", "")


def _mega_impact_text(words, base_fs=72):
    """Equal-Width Block Stack ala OpusClip:
    - Semua kata HURUF BESAR, dibagi menjadi 2-3 baris rapi.
    - Tiap baris diskalakan proporsional terhadap panjang karakter ({\\fs...})
      sehingga membentuk blok kotak yang padat, simetris, dan tidak meluber."""
    clean_ws = [_clean(str(w or "").strip()).upper() for w in (words or []) if str(w or "").strip()]
    if not clean_ws:
        return ""
    # Kelompokkan menjadi maks 3 baris: gabungkan 2 kata pendek berurutan bila ada >3 kata
    lines = []
    i = 0
    while i < len(clean_ws):
        if len(clean_ws) - i > 3 - len(lines) and i + 1 < len(clean_ws):
            lines.append([clean_ws[i], clean_ws[i + 1]])
            i += 2
        else:
            lines.append([clean_ws[i]])
            i += 1
        if len(lines) == 3 and i < len(clean_ws):
            lines[-1].extend(clean_ws[i:])
            break

    target_w = 820.0
    min_fs = max(46, int(base_fs * 0.78))
    max_fs = int(base_fs * 2.15)
    out_lines = []
    for ln_ws in lines:
        joined = " ".join(ln_ws)
        ln_fs = int(max(min_fs, min(max_fs, target_w / (max(3, len(joined)) * 0.62))))
        if len(ln_ws) == 2 and len(ln_ws[0]) <= 4 and len(ln_ws[1]) >= 6:
            fs0 = int(min(max_fs, ln_fs * 1.28))
            out_lines.append(f"{{\\fs{fs0}}}{ln_ws[0]} {{\\fs{ln_fs}}}{ln_ws[1]}")
        else:
            out_lines.append(f"{{\\fs{ln_fs}}}{joined}")
    return "\\N".join(out_lines)


def _transform_text(text, style):
    text = _clean(text.strip())
    if style == "bold":
        return text.upper()
    if style == "minimal":
        return re.sub(r"[.,!?;:\s]+$", "", text) + "."
    return text


def _chunk_words(words, max_words=9):
    lines, chunk = [], []
    for w in words:
        if not w[2].strip():
            continue
        chunk.append(w)
        if len(chunk) >= max_words or re.search(r"[.!?…]$", w[2].strip()):
            lines.append(chunk)
            chunk = []
    if chunk:
        lines.append(chunk)
    return lines


def _word_weight(w: str) -> int:
    """Bobot durasi kata berbasis panjang karakter + jumlah huruf vokal/suku kata."""
    s = str(w or "")
    vowels = sum(1 for ch in s.lower() if ch in "aiueo")
    return max(2, len(s) + vowels)


def _enforce_monotonic_events(events, gap=0.02):
    """Paksa semua event subtitle monotonik dan bebas tumpang tindih dengan jeda aman >= gap."""
    ordered = sorted(events, key=lambda x: (float(x[0]), float(x[1])))
    out = []
    for raw_st, raw_en, txt in ordered:
        st = max(0.0, float(raw_st))
        en = max(st + 0.06, float(raw_en))
        if not str(txt or "").strip():
            continue
        if out:
            prev_st, prev_en, prev_txt = out[-1]
            if st < prev_en + gap:
                new_prev_en = max(prev_st + 0.06, st - gap)
                out[-1] = (prev_st, new_prev_en, prev_txt)
                if st < new_prev_en + gap:
                    st = new_prev_en + gap
                en = max(st + 0.06, en)
        out.append((st, en, txt))
    return out


def _distribute_words(segments, max_words=4):
    """Pecah segments menjadi chunk 4-6 kata ala CapCut, dengan waktu
    yang didistribusikan proporsional panjang suku kata/karakter.
    -> [(start, end, [words])] berurutan, tidak tumpang tindih."""
    chunks = []
    for s, e, text in segments:
        text = re.sub(r"\[[^\]]{1,48}\]|\([^)]{1,48}\)", " ", str(text or ""))
        text = re.sub(r"\s+", " ", text).strip()
        words = [w for w in text.split(" ") if w]
        if not words:
            continue
        dur = max(0.25, float(e) - float(s))
        groups, cur = [], []
        for w in words:
            cur.append(w)
            if len(cur) >= max_words or re.search(r"[.!?…]$", w):
                groups.append(cur)
                cur = []
        if cur:
            groups.append(cur)
        g_weights = [sum(_word_weight(w) for w in g) for g in groups]
        total = sum(g_weights) or 1
        t = float(s)
        for g, gw in zip(groups, g_weights):
            gd = dur * gw / total
            chunks.append((t, t + gd, g))
            t += gd
    return chunks


# EVAL-10 R3: subtitle selalu SATU baris per event (kecuali mega_impact yang memang blok 2-3 baris).
# Dulu tiap chunk 4-5 kata dibungkus jadi 2 baris (kelebihannya dibuang diam-diam) sehingga terlihat menumpuk,
# dan tinggi blok loncat-loncat antara 1 dan 2 baris. Sekarang chunk dipecah per lebar layar.
_TEXT_WIDTH_PX = 1080 - 2 * 72          # PlayResX dikurangi MarginL/MarginR
_CHAR_W_EM = {True: 0.74, False: 0.64}  # perkiraan lebar rata-rata huruf DejaVu Sans (tebal/biasa) per em


def _max_chars(style, size):
    """Jumlah karakter maksimal satu baris agar muat di lebar layar 9:16 (zona aman kiri-kanan)."""
    d = STYLE_DEFS.get(style, STYLE_DEFS["bold"])
    fs = BASE_SIZES.get(size, BASE_SIZES["M"]) * d["size"]
    caps = style in ("bold", "pill", "hormozi")  # gaya ini huruf besar semua -> lebih lebar
    em = _CHAR_W_EM[bool(d["bold"])] * (1.12 if caps else 1.0)
    pad = 1.12 if style == "pill" else 1.0  # box kata aktif makan sedikit ruang
    return max(10, int(_TEXT_WIDTH_PX / (fs * em * pad)))


def _split_to_fit(chunk, max_chars, text_of=lambda w: w[2]):
    """Pecah chunk kata [(start, end, text)] jadi beberapa chunk yang masing-masing muat satu baris.
    Jumlah potongan = sesedikit mungkin, lalu panjangnya diratakan (hindari 1 kata yatim di potongan akhir)."""
    lens = [len(_clean(text_of(w).strip())) for w in chunk]
    greedy, cur, cur_len = [], [], 0
    for w, n in zip(chunk, lens):
        if cur and cur_len + 1 + n > max_chars:
            greedy.append(cur)
            cur, cur_len = [], 0
        cur.append(w)
        cur_len = cur_len + 1 + n if cur_len else n
    if cur:
        greedy.append(cur)
    k = len(greedy)
    if k < 2 or len(chunk) > 12:
        return greedy
    best, best_cost = None, None
    for cuts in combinations(range(1, len(chunk)), k - 1):
        bounds = (0,) + cuts + (len(chunk),)
        part_len = [sum(lens[a:b]) + (b - a - 1) for a, b in zip(bounds, bounds[1:])]
        if max(part_len) > max_chars and any(b - a > 1 for a, b in zip(bounds, bounds[1:])):
            continue  # potongan berisi >1 kata yang tidak muat -> tidak sah
        cost = max(part_len)
        if best_cost is None or cost < best_cost:
            best, best_cost = bounds, cost
    if best is None:
        return greedy
    return [chunk[a:b] for a, b in zip(best, best[1:])]


def _fit_tag(n_chars, max_chars):
    """Satu kata yang sendirian pun terlalu panjang: kecilkan SELURUH baris secara seragam (bukan per kata)."""
    if n_chars <= max_chars:
        return ""
    sc = max(55, int(100 * max_chars / n_chars))
    return "{\\fscx%d\\fscy%d}" % (sc, sc)


def _wrap_short(text, max_chars=18):
    """Satu baris (EVAL-10 R3: tidak lagi dibungkus 2 baris). Baris yang tetap kepanjangan dikecilkan seragam."""
    text = " ".join(text.split())
    return _fit_tag(len(text), max_chars) + text


def _karaoke_wrap(words, ks, max_chars=18):
    """Teks karaoke per-kata ({\\k}) dalam satu baris. ks: int atau list durasi per kata (centisecond)."""
    if isinstance(ks, int):
        ks = [ks] * len(words)
    clean_ws = [_clean(w) for w in words]
    n_chars = len(" ".join(clean_ws))
    return _fit_tag(n_chars, max_chars) + " ".join("{\\k%d}%s" % (k, w) for w, k in zip(clean_ws, ks))


def _active_word_events(word_items, style_name, style, highlight_color="blue", max_chars=18):
    """Bangun daftar event (start, end, text) per kata aktif untuk gaya 'pill' (CapCut box)
    atau 'hormozi' (kata aktif berganti warna). word_items: [(start, end, word_str)].
    EVAL-10 R3: satu baris; highlight hanya mengganti warna/box, TIDAK mengubah ukuran huruf, jadi kata lain
    tidak bergeser. Event per kata menyambung tanpa celah (tidak ada frame kosong yang berkedip)."""
    if not word_items:
        return []
    words = [_clean(w[2].strip()).upper() for w in word_items]
    fit = _fit_tag(len(" ".join(words)), max_chars)
    hcol = HIGHLIGHT_COLORS.get(highlight_color, HIGHLIGHT_COLORS["blue"])
    out = []
    for active_idx, (ws, we, _) in enumerate(word_items):
        parts = []
        for idx, w in enumerate(words):
            if idx == active_idx:
                if style == "pill":
                    token = f"{{\\r{style_name}_active}}{fit}{w}{{\\r{style_name}}}{fit}"
                else:
                    token = f"{{\\1c{hcol}&}}{w}{{\\1c&H00FFFFFF&}}"
            else:
                token = w
            parts.append(token)
        st = ws
        en = word_items[active_idx + 1][0] if active_idx + 1 < len(word_items) else we + 0.12
        en = max(st + 0.05, en)
        out.append((st, en, fit + " ".join(parts)))
    return out


def filter_words_in_range(words, clip_start, clip_end=None):
    """Filter ketat level kata: buang kata dengan word.start < clip_start - 0.05
    dan geser timestamp dengan new_time = word.start - clip_start."""
    cs = float(clip_start or 0.0)
    ce = float(clip_end) if clip_end is not None else None
    out = []
    for ws, we, wt in (words or []):
        if not str(wt or "").strip():
            continue
        if float(ws) < cs - 0.05:
            continue
        if ce is not None and float(ws) >= ce:
            continue
        ns = max(0.0, float(ws) - cs)
        ne = max(ns + 0.05, float(we) - cs)
        if ce is not None:
            ne = min(max(ns + 0.05, ce - cs), ne)
        out.append((ns, ne, str(wt).strip()))
    return out


def segments_to_words_in_range(segments, clip_start, clip_end):
    """Konversi segmen kalimat ke timestamp kata proporsional suku kata/karakter,
    memastikan segmen tidak tumpang tindih, buang kata sebelum clip_start - 0.05, dan geser ke 0.00."""
    cs = float(clip_start or 0.0)
    ce = float(clip_end)
    ordered = sorted(segments or [], key=lambda x: (float(x[0]), float(x[1])))
    raw_words = []
    prev_end = 0.0
    for seg in ordered:
        ss = max(prev_end, float(seg[0]))
        se = float(seg[1])
        tx = re.sub(r"\[[^\]]{1,48}\]|\([^)]{1,48}\)", " ", str(seg[2] or ""))
        tx = re.sub(r"\s+", " ", tx).strip()
        if se <= cs or ss >= ce or se <= ss or not tx:
            continue
        ws = tx.split()
        weights = [_word_weight(w) for w in ws]
        tw = sum(weights) or 1
        dur = max(0.1, se - ss)
        t_cur = ss
        for w, wt_len in zip(ws, weights):
            wd = dur * wt_len / tw
            raw_words.append((t_cur, t_cur + wd, w))
            t_cur += wd
        prev_end = se
    return filter_words_in_range(raw_words, cs, ce)


def build(path, style="bold", size="M", position="bottom",
         words=None, segments=None, clip_offset=0.0,
         highlight_color="yellow", preset="shorts", offset_sec=0.0):
    """Bangun file ASS. Salah satu dari words / segments harus diisi.
    clip_offset: kurangi timestamp (saat subtitle dibuat dari audio full).
    offset_sec: kalibrasi manual (detik, mis. -0.5..+0.5).
    highlight_color: blue|yellow|green|cyan|pink|orange|red|white.
    preset: tiktok|reels|shorts (zona aman subtitle)."""
    style = style if style in STYLE_DEFS else "bold"
    size = size if size in BASE_SIZES else "M"
    position = position if position in ALIGN else "bottom"
    if words and float(clip_offset or 0.0) > 0:
        words = filter_words_in_range(words, clip_offset)
        clip_offset = 0.0
    shift = float(offset_sec or 0.0) - float(clip_offset or 0.0)

    style_name = f"ClipKu_{style}"
    events = []

    max_chars = _max_chars(style, size)
    if words:
        chunk_max = 4 if style == "mega_impact" else (4 if style in ("pill", "hormozi") else 5)
        base_fs = int(BASE_SIZES[size] * STYLE_DEFS[style]["size"])
        chunks = _chunk_words(words, max_words=chunk_max)
        if style != "mega_impact":  # EVAL-10 R3: chunk yang tidak muat satu baris dipecah, bukan dibungkus 2 baris
            chunks = [sub for ch in chunks
                      for sub in _split_to_fit(ch, max_chars, lambda w: _transform_text(w[2], style))]
        for ch in chunks:
            if style in ("pill", "hormozi"):
                rel_ch = [(max(0.0, ws + shift), max(0.05, we + shift), wt) for ws, we, wt in ch]
                events.extend(_active_word_events(rel_ch, style_name, style, highlight_color, max_chars))
                continue
            st = max(0.0, ch[0][0] + shift)
            en = max(st + 0.1, ch[-1][1] + shift + 0.08)
            if style == "mega_impact":
                text = _mega_impact_text([wt for _, _, wt in ch], base_fs=base_fs)
            elif style == "highlight":
                # karaoke: highlight kumulatif dari awal baris (timestamp absolut)
                ks, prev_abs = [], ch[0][0]
                for ws, we, wt in ch:
                    ks.append(max(1, int(round((we - prev_abs) * 100))))
                    prev_abs = we
                text = _karaoke_wrap([_transform_text(wt, "clean")
                                      for _, _, wt in ch], ks, max_chars)
            else:
                text = _wrap_short(" ".join(
                    _transform_text(wt, style) for _, _, wt in ch), max_chars)
            events.append((st, en, text))
    elif segments:
        seg_max = 4
        base_fs = int(BASE_SIZES[size] * STYLE_DEFS[style]["size"])
        for st, en, ws in _distribute_words(segments, max_words=seg_max):
            st = max(0.0, st + shift)
            en = max(st + 0.1, en + shift)
            # interpolasi durasi per kata proporsional panjang suku kata/karakter
            weights = [_word_weight(w) for w in ws]
            tw = sum(weights) or 1
            dur = max(0.25, en - st)
            t_cur = st
            w_items = []
            for w, wt_len in zip(ws, weights):
                wd = dur * wt_len / tw
                w_items.append((t_cur, t_cur + wd, w))
                t_cur += wd
            subs = [w_items] if style == "mega_impact" else \
                _split_to_fit(w_items, max_chars, lambda w: _transform_text(w[2], style))
            for sub in subs:
                if style in ("pill", "hormozi"):
                    events.extend(_active_word_events(sub, style_name, style, highlight_color, max_chars))
                    continue
                s_st = st if sub is subs[0] else sub[0][0]
                s_en = en if sub is subs[-1] else sub[-1][1]
                sws = [w for _, _, w in sub]
                if style == "mega_impact":
                    text = _mega_impact_text(sws, base_fs=base_fs)
                elif style == "highlight":
                    # karaoke semu ala CapCut: waktu kata diinterpolasi merata
                    k = max(1, int(round((s_en - s_st) * 100 / (len(sws) or 1))))
                    text = _karaoke_wrap(sws, k, max_chars)
                else:
                    text = _wrap_short(_transform_text(" ".join(sws), style), max_chars)
                events.append((s_st, s_en, text))
    else:
        raise ValueError("words atau segments harus diisi")

    # EVAL-10 R3: gap=0 -> event berikutnya mulai tepat saat event sebelumnya selesai (libass: start <= t < end),
    # jadi tidak pernah ada dua baris sekaligus dan tidak ada frame kosong yang berkedip di antara kata.
    events = _enforce_monotonic_events(events, gap=0.0)
    header = HEADER.format(styles=_style_line(style_name, style, size, position,
                                               highlight_color, preset))
    lines = [header]
    for st, en, text in events:
        if en <= 0:
            continue
        lines.append("Dialogue: 0,%s,%s,%s,,0,0,0,,%s"
                     % (fmt_time(st), fmt_time(en), style_name, text))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path


def _srt_time(s):
    s = max(0.0, s)
    h = int(s // 3600); m = int(s % 3600 // 60); sec = int(s % 60)
    ms = int(round((s - int(s)) * 1000))
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def _plain(text):
    """Bersihkan tag ASS ({\\k..}, \\N) menjadi teks polos."""
    text = re.sub(r"\{[^}]*\}", "", text)
    return text.replace("\\N", "\n").strip()


def build_srt(path, words=None, segments=None, clip_offset=0.0, offset_sec=0.0):
    """Bangun file .srt dari words/segments (teks polos, tanpa karaoke)."""
    if words and float(clip_offset or 0.0) > 0:
        words = filter_words_in_range(words, clip_offset)
        clip_offset = 0.0
    shift = float(offset_sec or 0.0) - float(clip_offset or 0.0)
    events = []
    if words:
        for ch in _chunk_words(words, max_words=4):
            st = max(0.0, ch[0][0] + shift)
            en = max(st + 0.1, ch[-1][1] + shift + 0.15)
            events.append((st, en, " ".join(wt for _, _, wt in ch)))
    elif segments:
        for st, en, ws in _distribute_words(segments, max_words=3):
            events.append((max(0.0, st + shift), max(0.1, en + shift), " ".join(ws)))
    else:
        raise ValueError("words atau segments harus diisi")
    events = _enforce_monotonic_events(events, gap=0.02)
    lines = []
    n = 0
    for st, en, text in events:
        text = _plain(_clean(text))
        if en <= 0 or not text:
            continue
        n += 1
        lines.append(f"{n}\n{_srt_time(st)} --> {_srt_time(en)}\n{text}\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path
