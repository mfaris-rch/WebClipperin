"""Milestone 8a: Pengumpul Trending Topik (Google Trends, YouTube, X, Threads) + Generator Ide Konten Instagram."""
import email.utils
import html
from html.parser import HTMLParser
import json
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

from . import ai, config, pipeline

_TREND_CACHE: dict[tuple[str, str], tuple[float, dict]] = {}
_TREND_CACHE_TTL = 3600  # 1 jam per kombinasi country + category

_WIB = timezone(timedelta(hours=7))
_MONTHS_ID = {
    1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "Mei", 6: "Jun",
    7: "Jul", 8: "Agu", 9: "Sep", 10: "Okt", 11: "Nov", 12: "Des",
}

CATEGORIES = ("all", "politics", "finance", "national", "entertainment", "sports", "technology")

_GNEWS_TOPIC = {
    "politics": "NATION",
    "national": "NATION",
    "finance": "BUSINESS",
    "entertainment": "ENTERTAINMENT",
    "sports": "SPORTS",
    "technology": "TECHNOLOGY",
}

_CAT_KEYWORDS = {
    "politics": ("politik", "presiden", "dpr", "menteri", "pemilu", "pilkada", "partai", "kabinet", "kebijakan", "pemerintah", "parlemen", "kpk"),
    "finance": ("ekonomi", "rupiah", "dolar", "ihsg", "saham", "bank", "bi", "inflasi", "pajak", "keuangan", "investasi", "harga", "emas", "bitcoin", "umkm"),
    "national": ("indonesia", "jakarta", "polisi", "gempa", "banjir", "cuaca", "hukum", "kasus", "pemerintah", "daerah", "masyarakat"),
    "entertainment": ("film", "musik", "lagu", "artis", "konser", "drama", "seleb", "sinetron", "viral", "komedi", "podcast"),
    "sports": ("bola", "timnas", "liga", "piala", "pertandingan", "skor", "badminton", "motogp", "f1", "nba", "olahraga"),
    "technology": ("ai", "teknologi", "aplikasi", "hp", "iphone", "android", "game", "kode redeem", "gadget", "siber", "startup", "internet"),
}

_YT_QUERY_MAP = {
    "all": {"ID": "trending indonesia hari ini", "MY": "trending malaysia today", "SG": "trending singapore today", "US": "trending usa today", "JP": "trending japan today"},
    "politics": {"ID": "berita politik indonesia hari ini"},
    "finance": {"ID": "berita ekonomi keuangan rupiah indonesia hari ini"},
    "national": {"ID": "berita nasional indonesia terkini"},
    "entertainment": {"ID": "hiburan viral indonesia hari ini"},
    "sports": {"ID": "berita olahraga timnas indonesia hari ini"},
    "technology": {"ID": "teknologi ai gadget indonesia hari ini"},
}

LICENSE_NOTE = (
    "Ringkasan topik publik. Cantumkan nama media dan tanggal sumber saat mengutip; "
    "dilarang mengunggah ulang video/foto/artikel berhak cipta tanpa izin."
)


def _fmt_date_id(raw_date: str | None) -> str:
    s = (raw_date or "").strip()
    if not s:
        return datetime.now(_WIB).strftime("%d %b %Y, %H:%M WIB")
    try:
        dt = email.utils.parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_wib = dt.astimezone(_WIB)
        mon = _MONTHS_ID.get(dt_wib.month, dt_wib.strftime("%b"))
        return f"{dt_wib.day:02d} {mon} {dt_wib.year}, {dt_wib.strftime('%H:%M')} WIB"
    except Exception:
        return s[:32]


def _guess_category(text: str, default_cat: str = "national") -> str:
    low = (text or "").lower()
    for cat, kws in _CAT_KEYWORDS.items():
        for kw in kws:
            if len(kw) <= 3:
                if re.search(r"\b" + re.escape(kw) + r"\b", low):
                    return cat
            elif kw in low:
                return cat
    return default_cat if default_cat != "all" else "national"


def _http_get_text(url: str, timeout: int = 12, headers: dict | None = None) -> str:
    hdrs = {"User-Agent": pipeline._HTTP_UA, "Accept-Language": "id-ID,id;q=0.9,en;q=0.8"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _fetch_google_trends(country: str, category: str) -> list[dict]:
    geo = (country or "ID").upper()
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out: list[dict] = []

    # 1) Google Trends RSS (gratis, tanpa API key)
    try:
        xml_txt = _http_get_text(f"https://trends.google.com/trending/rss?geo={urllib.parse.quote(geo)}")
        root = ET.fromstring(xml_txt)
        for idx, it in enumerate(root.findall("./channel/item")):
            topic = (it.findtext("title") or "").strip()
            if not topic:
                continue
            pub_raw = (it.findtext("pubDate") or "").strip()
            pub_fmt = _fmt_date_id(pub_raw)
            traffic = (it.findtext("ht:approx_traffic", namespaces=ns) or "Trending").strip()
            articles = []
            for ni in it.findall("ht:news_item", namespaces=ns):
                atitle = html.unescape((ni.findtext("ht:news_item_title", namespaces=ns) or "").strip())
                aurl = (ni.findtext("ht:news_item_url", namespaces=ns) or "").strip()
                asrc = (ni.findtext("ht:news_item_source", namespaces=ns) or "Google News").strip()
                if atitle and aurl:
                    articles.append({
                        "title": atitle,
                        "media": asrc,
                        "url": aurl,
                        "date": pub_fmt,
                    })
            combined_txt = topic + " " + " ".join(a["title"] for a in articles)
            guessed = _guess_category(combined_txt)
            if category != "all" and guessed != category:
                continue
            out.append({
                "id": f"gt_{geo}_{idx}_{abs(hash(topic)) % 100000}",
                "topic": topic,
                "category": guessed,
                "source": "Google",
                "traffic_or_views": f"{traffic} pencarian",
                "published_at": pub_fmt,
                "related_articles": articles[:3],
                "license_note": LICENSE_NOTE,
            })
    except Exception:
        pass

    # 2) Google News RSS per kategori (memastikan kategori Politik/Keuangan/dll selalu kaya artikel bertanggal)
    if category != "all" or len(out) < 5:
        gn_topic = _GNEWS_TOPIC.get(category)
        if gn_topic:
            gn_url = f"https://news.google.com/rss/headlines/section/topic/{gn_topic}?hl=id&gl={urllib.parse.quote(geo)}&ceid={urllib.parse.quote(geo)}:id"
        elif category == "all":
            gn_url = f"https://news.google.com/rss?hl=id&gl={urllib.parse.quote(geo)}&ceid={urllib.parse.quote(geo)}:id"
        else:
            gn_url = ""
        if gn_url:
            try:
                xml_txt = _http_get_text(gn_url)
                root = ET.fromstring(xml_txt)
                seen_topics = {x["topic"].lower() for x in out}
                for idx, it in enumerate(root.findall("./channel/item")[:20]):
                    raw_t = html.unescape((it.findtext("title") or "").strip())
                    if not raw_t:
                        continue
                    src_el = it.find("source")
                    media = (src_el.text if src_el is not None else "Google News").strip()
                    clean_t = re.sub(r"\s+-\s+[^-]+$", "", raw_t).strip() or raw_t
                    if clean_t.lower() in seen_topics:
                        continue
                    if category == "politics":
                        if not any(kw in clean_t.lower() for kw in _CAT_KEYWORDS["politics"]):
                            continue
                    pub_fmt = _fmt_date_id(it.findtext("pubDate"))
                    link = (it.findtext("link") or "").strip()
                    cat_val = category if category != "all" else _guess_category(clean_t)
                    seen_topics.add(clean_t.lower())
                    out.append({
                        "id": f"gn_{geo}_{idx}_{abs(hash(clean_t)) % 100000}",
                        "topic": clean_t,
                        "category": cat_val,
                        "source": "Google",
                        "traffic_or_views": "Berita Terkini",
                        "published_at": pub_fmt,
                        "related_articles": [{
                            "title": clean_t,
                            "media": media,
                            "url": link,
                            "date": pub_fmt,
                        }] if link else [],
                        "license_note": LICENSE_NOTE,
                    })
                    if len(out) >= 12:
                        break
            except Exception:
                pass
    return out[:12]


def _fmt_views_id(v: int) -> str:
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f} jt views".replace(".0 ", " ")
    if v >= 1_000:
        return f"{round(v / 1_000)} rb views"
    return f"{v} views" if v > 0 else "Populer"


def _fetch_youtube_trending(country: str, category: str) -> list[dict]:
    geo = (country or "ID").upper()
    q_map = _YT_QUERY_MAP.get(category) or _YT_QUERY_MAP["all"]
    query = q_map.get(geo) or q_map.get("ID") or f"trending {geo} {category}"
    out: list[dict] = []
    try:
        res = pipeline._extract_search_target(f"ytsearch8:{query}", playlistend=8)
        now_str = datetime.now(_WIB).strftime("%d %b %Y, %H:%M WIB")
        for idx, e in enumerate((res or {}).get("entries") or []):
            if not isinstance(e, dict):
                continue
            vid = (e.get("id") or "").strip()
            title = (e.get("title") or "").strip()
            if not vid or not title:
                continue
            channel = (e.get("channel") or e.get("uploader") or "YouTube").strip()
            views = int(e.get("view_count") or 0)
            url = (e.get("url") or f"https://www.youtube.com/watch?v={vid}").strip()
            if not url.startswith("http"):
                url = f"https://www.youtube.com/watch?v={vid}"
            cat_val = category if category != "all" else _guess_category(title, "entertainment")
            out.append({
                "id": f"yt_{geo}_{vid}",
                "topic": title,
                "category": cat_val,
                "source": "YouTube",
                "traffic_or_views": _fmt_views_id(views),
                "published_at": now_str,
                "related_articles": [{
                    "title": title,
                    "media": f"YouTube · {channel}",
                    "url": url,
                    "date": now_str,
                }],
                "license_note": LICENSE_NOTE,
            })
            if len(out) >= 6:
                break
    except Exception:
        pass
    return out


def _x_api_key() -> str:
    return (os.environ.get("X_BEARER_TOKEN") or os.environ.get("TWITTER_BEARER_TOKEN") or "").strip()


def _fetch_x_trends(country: str, category: str) -> tuple[list[dict], dict]:
    token = _x_api_key()
    if not token:
        return [], {"status": "need_key", "message": "Butuh API key X"}
    woeid = {"ID": 23424846, "US": 23424977, "MY": 23424901, "SG": 23424948, "JP": 23424856}.get(country.upper(), 1)
    try:
        raw = _http_get_text(
            f"https://api.x.com/2/trends/by/woeid/{woeid}",
            timeout=10,
            headers={"Authorization": f"Bearer {token}"},
        )
        data = json.loads(raw).get("data") or []
        now_str = datetime.now(_WIB).strftime("%d %b %Y, %H:%M WIB")
        items = []
        for idx, tr in enumerate(data[:8]):
            name = (tr.get("trend_name") or "").strip()
            if not name:
                continue
            cat_val = _guess_category(name)
            if category != "all" and cat_val != category:
                continue
            cnt = int(tr.get("tweet_count") or 0)
            items.append({
                "id": f"x_{country}_{idx}",
                "topic": name,
                "category": cat_val,
                "source": "X",
                "traffic_or_views": f"{cnt:,} post" if cnt > 0 else "Trending X",
                "published_at": now_str,
                "related_articles": [{
                    "title": f"Diskusi X: {name}",
                    "media": "X (Twitter)",
                    "url": f"https://x.com/search?q={urllib.parse.quote(name)}",
                    "date": now_str,
                }],
                "license_note": LICENSE_NOTE,
            })
        return items, {"status": "ok", "message": f"{len(items)} topik"}
    except Exception as e:
        return [], {"status": "error", "message": f"Gagal memuat X: {str(e)[:80]}"}


def get_trending(country: str = "ID", category: str = "all", refresh: bool = False) -> dict:
    """Ambil gabungan trending Google + YouTube + X (opsional) dengan cache 1 jam."""
    geo = (country or "ID").strip().upper()
    cat = (category or "all").strip().lower()
    if cat not in CATEGORIES:
        cat = "all"
    ckey = (geo, cat)
    now = time.time()
    cached = _TREND_CACHE.get(ckey)
    if not refresh and cached and (now - cached[0]) < _TREND_CACHE_TTL:
        data = dict(cached[1])
        data["cached"] = True
        return data

    google_items = _fetch_google_trends(geo, cat)
    yt_items = _fetch_youtube_trending(geo, cat)
    x_items, x_status = _fetch_x_trends(geo, cat)

    combined = google_items + yt_items + x_items
    payload = {
        "country": geo,
        "category": cat,
        "cached": False,
        "fetched_at": datetime.now(_WIB).strftime("%d %b %Y, %H:%M WIB"),
        "sources_status": {
            "google": {"status": "ok" if google_items else "empty", "count": len(google_items)},
            "youtube": {"status": "ok" if yt_items else "empty", "count": len(yt_items)},
            "x": x_status,
        },
        "items": combined,
    }
    _TREND_CACHE[ckey] = (now, payload)
    return payload


def search_threads_bahan(query: str) -> dict:
    """Cari bahan diskusi publik Threads berdasarkan kata kunci topik (bukan board trending)."""
    q = (query or "").strip()
    if not q:
        return {"query": "", "items": [], "note": "Masukkan kata kunci topik."}
    search_url = f"https://www.threads.net/search?q={urllib.parse.quote(q)}&serp_type=default"
    items: list[dict] = []
    note = ""
    # Ambil referensi publik relevan via Google News RSS untuk kata kunci topik
    try:
        rss_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(q)}&hl=id&gl=ID&ceid=ID:id"
        xml_txt = _http_get_text(rss_url, timeout=10)
        root = ET.fromstring(xml_txt)
        for idx, it in enumerate(root.findall("./channel/item")[:5]):
            t = html.unescape((it.findtext("title") or "").strip())
            u = (it.findtext("link") or "").strip()
            src_el = it.find("source")
            media = (src_el.text if src_el is not None else "Diskusi Publik").strip()
            dt = _fmt_date_id(it.findtext("pubDate"))
            if t and u:
                items.append({
                    "id": f"th_{idx}",
                    "snippet": re.sub(r"\s+-\s+[^-]+$", "", t).strip() or t,
                    "author": media,
                    "date": dt,
                    "url": u,
                })
    except Exception:
        note = "Threads membatasi akses otomatis tanpa login; gunakan tautan pencarian langsung di bawah."
    return {
        "query": q,
        "threads_search_url": search_url,
        "items": items,
        "note": note or f"Menampilkan {len(items)} referensi publik terkait \"{q}\".",
    }


def _normalize_articles(articles: list[dict] | None) -> list[dict]:
    out = []
    for a in articles or []:
        if not isinstance(a, dict):
            continue
        title = (a.get("title") or "").strip()
        media = (a.get("media") or a.get("source") or "").strip()
        url = (a.get("url") or "").strip()
        date = (a.get("date") or "").strip()
        if title or media:
            out.append({
                "title": title or "Artikel Referensi",
                "media": media or "Sumber Publik",
                "url": url,
                "date": date or datetime.now(_WIB).strftime("%d %b %Y"),
            })
    return out


def _cite(art: dict | None) -> str:
    if not art:
        return "(Sumber belum terlampir — verifikasi sebelum posting)"
    return f"({art['media']}, {art['date']})"


def generate_ig_content(topic: str, category: str = "national", articles: list[dict] | None = None) -> dict:
    """Buat paket ide konten Instagram (Reel 30 dtk, Carousel 5 slide, Caption+Hashtag).
    WAJIB mencantumkan nama media/sumber + tanggal dari articles pada setiap klaim."""
    clean_topic = (topic or "").strip()
    cat = (category or "national").strip().lower()
    srcs = _normalize_articles(articles)

    # Coba Gemini / AI jika dikonfigurasi
    settings = config.get_settings()
    if settings.get("ai_mode") == "full" and config.ai_configured():
        src_lines = "\n".join(
            f"- [{i+1}] {s['media']} ({s['date']}): {s['title']}"
            for i, s in enumerate(srcs)
        ) or "- (Tidak ada artikel sumber — jangan mengarang klaim fakta baru)"
        sys_prompt = (
            "Kamu adalah content strategist Instagram Indonesia yang taat verifikasi fakta. "
            "Jawab HANYA dalam format JSON valid.\n"
            "ATURAN WAJIB: Setiap klaim fakta di reel_script, carousel, dan caption WAJIB "
            "menyertakan nama media dan tanggal beritanya dari daftar sumber di bawah, misalnya '(Kompas.com, 06 Des 2026)'. "
            "Dilarang keras mengarang angka atau klaim yang tidak ada di sumber."
        )
        usr_prompt = (
            f"Topik: {clean_topic}\nKategori: {cat}\nSumber berita:\n{src_lines}\n\n"
            "Buat JSON dengan struktur persis:\n"
            '{"reel_script":{"hook":"...","points":["...","...","..."],"cta":"..."},'
            '"carousel":[{"slide":1,"title":"...","body":"..."},...5 slide...],'
            '"caption":"...","hashtags":["#tag1","#tag2","#tag3","#tag4","#tag5"]}'
        )
        raw = ai._post_gemini(sys_prompt, usr_prompt, max_tokens=1200) if config.gemini_api_key() else ai._post_openai(sys_prompt, usr_prompt, max_tokens=1100)
        parsed = ai._extract_json(raw)
        if isinstance(parsed, dict) and parsed.get("reel_script") and parsed.get("carousel"):
            return {
                "topic": clean_topic,
                "category": cat,
                "mode": config.ai_provider() or "gemini",
                "reel_script": parsed["reel_script"],
                "carousel": parsed["carousel"][:5],
                "caption": parsed.get("caption") or "",
                "hashtags": parsed.get("hashtags") or [],
                "sources_used": srcs,
            }

    # Fallback terstruktur (Lite Mode) — selalu mencantumkan media + tanggal sumber
    s0 = srcs[0] if len(srcs) > 0 else None
    s1 = srcs[1] if len(srcs) > 1 else s0
    s2 = srcs[2] if len(srcs) > 2 else s0
    c0, c1, c2 = _cite(s0), _cite(s1), _cite(s2)

    sensitive = cat in ("politics", "finance")
    verify_tag = " [Catatan: kategori sensitif — kutip langsung laporan resmi]" if sensitive else ""

    hook = f"Sedang ramai dibahas: {clean_topic} {c0}."
    points = [
        f"Poin 1 — Fakta utama: {s0['title'] if s0 else clean_topic} {c0}.",
        f"Poin 2 — Konteks lanjutan: {s1['title'] if s1 else 'Perkembangan topik masih berlanjut'} {c1}.",
        f"Poin 3 — Dampak & sudut pandang: {s2['title'] if s2 else 'Simak rujukan media terpercaya'} {c2}.{verify_tag}",
    ]
    cta = "Simpan postingan ini untuk referensi dan tulis pendapatmu di kolom komentar dengan tetap sopan."

    carousel = [
        {"slide": 1, "title": clean_topic, "body": f"Rangkuman isu terkini berdasarkan laporan {c0}."},
        {"slide": 2, "title": "Apa yang Terjadi?", "body": f"{s0['title'] if s0 else clean_topic} {c0}."},
        {"slide": 3, "title": "Perkembangan Terbaru", "body": f"{s1['title'] if s1 else 'Pembaruan informasi terkait topik ini'} {c1}."},
        {"slide": 4, "title": "Hal yang Perlu Dicermati", "body": f"{s2['title'] if s2 else 'Pastikan selalu memeriksa tanggal rilis dan sumber resmi'} {c2}.{verify_tag}"},
        {"slide": 5, "title": "Sumber & Diskusi", "body": "Selalu verifikasi berita sebelum membagikan ulang. Bagaimana tanggapanmu?"},
    ]

    src_footer = "\n".join(f"- {s['media']} ({s['date']}): {s['title']}" for s in srcs) or "- Verifikasi sumber resmi sebelum publikasi."
    cat_tag = {
        "politics": "#BeritaPolitik", "finance": "#KeuanganIndonesia", "national": "#BeritaNasional",
        "entertainment": "#HiburanIndonesia", "sports": "#OlahragaIndonesia", "technology": "#TeknologiIndonesia",
    }.get(cat, "#TrendingIndonesia")
    hashtags = [cat_tag, "#InfoTerkini", "#FaktaBerita", "#IndonesiaUpdate", "#KontenEdukasi"]
    caption = (
        f"{clean_topic}\n\n"
        f"Ringkasan berbasis laporan media {c0}:\n"
        f"1. {s0['title'] if s0 else clean_topic} {c0}\n"
        f"2. {s1['title'] if s1 else 'Ikuti perkembangan resminya'} {c1}\n\n"
        f"Sumber rujukan:\n{src_footer}\n\n"
        + " ".join(hashtags)
    )
    return {
        "topic": clean_topic,
        "category": cat,
        "mode": "lite",
        "reel_script": {"hook": hook, "points": points, "cta": cta},
        "carousel": carousel,
        "caption": caption,
        "hashtags": hashtags,
        "sources_used": srcs,
    }


# ---------- M8b: Pencari Footage Bebas Lisensi & Ekstraksi Fakta ----------

def search_footage(query: str, orientation: str = "portrait") -> dict:
    """Cari footage/foto latar HANYA dari API resmi berlisensi jelas:
    Openverse (CC, tanpa key), Pexels & Pixabay (jika key ada), Google CSE CC (opsional).
    DILARANG scraping Google Images/Video atau mengambil siaran TV/berbayar."""
    q = (query or "").strip()
    if not q:
        return {"results": [], "sources_status": {}}
    ori = "landscape" if (orientation or "").lower() == "landscape" else "portrait"
    results: list[dict] = []
    status: dict[str, dict] = {}

    # 1) Openverse API (Creative Commons, tanpa API key)
    try:
        ar = "tall" if ori == "portrait" else "wide"
        ov_url = (
            "https://api.openverse.org/v1/images/?q="
            + urllib.parse.quote(q)
            + f"&page_size=10&license_type=commercial,modification&aspect_ratio={ar}"
        )
        raw = _http_get_text(ov_url, timeout=12, headers={"User-Agent": "ClipKuAI/3.0"})
        data = json.loads(raw)
        ov_cnt = 0
        for r in (data.get("results") or []):
            dl = (r.get("url") or "").strip()
            pv = (r.get("thumbnail") or dl).strip()
            if not dl.startswith("http"):
                continue
            lic = (r.get("license") or "by").upper()
            ver = (r.get("license_version") or "4.0").strip()
            lic_lbl = f"CC0 {ver}" if lic == "CC0" else f"CC-{lic} {ver}"
            results.append({
                "id": f"ov_{r.get('id') or ov_cnt}",
                "title": (r.get("title") or q).strip(),
                "preview_url": pv,
                "download_url": dl,
                "media_type": "image",
                "source_platform": "Openverse",
                "license_label": lic_lbl,
                "creator": (r.get("creator") or "").strip(),
            })
            ov_cnt += 1
        status["openverse"] = {"status": "ok", "count": ov_cnt}
    except Exception as e:
        status["openverse"] = {"status": "error", "message": str(e)[:80]}

    # 2) Pexels API (opsional jika PEXELS_API_KEY ada)
    px_key = os.environ.get("PEXELS_API_KEY", "").strip()
    if px_key:
        try:
            px_url = f"https://api.pexels.com/videos/search?query={urllib.parse.quote(q)}&orientation={ori}&per_page=6"
            raw = _http_get_text(px_url, timeout=12, headers={"Authorization": px_key})
            vids = json.loads(raw).get("videos") or []
            px_cnt = 0
            for v in vids:
                files = sorted((v.get("video_files") or []), key=lambda x: x.get("height") or 0, reverse=True)
                best = next((f for f in files if (f.get("file_type") or "").startswith("video/")), None)
                if not best:
                    continue
                results.append({
                    "id": f"px_{v.get('id')}",
                    "title": f"Pexels Video #{v.get('id')}",
                    "preview_url": v.get("image") or "",
                    "download_url": best.get("link") or "",
                    "media_type": "video",
                    "source_platform": "Pexels",
                    "license_label": "Pexels Free License",
                    "creator": ((v.get("user") or {}).get("name") or "").strip(),
                })
                px_cnt += 1
            status["pexels"] = {"status": "ok", "count": px_cnt}
        except Exception as e:
            status["pexels"] = {"status": "error", "message": str(e)[:80]}
    else:
        status["pexels"] = {"status": "need_key", "message": "Opsional: set PEXELS_API_KEY"}

    # 3) Pixabay API (opsional jika PIXABAY_API_KEY ada)
    pb_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if pb_key:
        try:
            pb_url = f"https://pixabay.com/api/videos/?key={urllib.parse.quote(pb_key)}&q={urllib.parse.quote(q)}&per_page=6"
            hits = json.loads(_http_get_text(pb_url, timeout=12)).get("hits") or []
            pb_cnt = 0
            for h in hits:
                vdict = h.get("videos") or {}
                cand = vdict.get("medium") or vdict.get("small") or vdict.get("large") or {}
                dl = cand.get("url") or ""
                if not dl:
                    continue
                results.append({
                    "id": f"pb_{h.get('id')}",
                    "title": (h.get("tags") or q).strip(),
                    "preview_url": f"https://i.vimeocdn.com/video/{h.get('picture_id')}_640x360.jpg" if h.get("picture_id") else "",
                    "download_url": dl,
                    "media_type": "video",
                    "source_platform": "Pixabay",
                    "license_label": "Pixabay License",
                    "creator": (h.get("user") or "").strip(),
                })
                pb_cnt += 1
            status["pixabay"] = {"status": "ok", "count": pb_cnt}
        except Exception as e:
            status["pixabay"] = {"status": "error", "message": str(e)[:80]}
    else:
        status["pixabay"] = {"status": "need_key", "message": "Opsional: set PIXABAY_API_KEY"}

    # 4) Google Custom Search CC (opsional jika GOOGLE_CSE_KEY & GOOGLE_CSE_CX ada)
    cse_key = os.environ.get("GOOGLE_CSE_KEY", "").strip()
    cse_cx = os.environ.get("GOOGLE_CSE_CX", "").strip()
    if cse_key and cse_cx:
        try:
            cse_url = (
                "https://www.googleapis.com/customsearch/v1?searchType=image"
                "&rights=cc_publicdomain|cc_attribute"
                f"&key={urllib.parse.quote(cse_key)}&cx={urllib.parse.quote(cse_cx)}"
                f"&q={urllib.parse.quote(q)}&num=5"
            )
            items = json.loads(_http_get_text(cse_url, timeout=12)).get("items") or []
            for idx, it in enumerate(items):
                results.append({
                    "id": f"cse_{idx}",
                    "title": (it.get("title") or q).strip(),
                    "preview_url": ((it.get("image") or {}).get("thumbnailLink") or it.get("link") or ""),
                    "download_url": it.get("link") or "",
                    "media_type": "image",
                    "source_platform": "Google CC",
                    "license_label": "Creative Commons (CSE)",
                    "creator": "",
                })
            status["google_cse"] = {"status": "ok", "count": len(items)}
        except Exception as e:
            status["google_cse"] = {"status": "error", "message": str(e)[:80]}

    return {"query": q, "orientation": ori, "results": results, "sources_status": status}


class _ArticleParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta: dict[str, str] = {}
        self.title_text = ""
        self._in_title = False
        self._in_p = False
        self._cur_p: list[str] = []
        self.paragraphs: list[str] = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        ad = dict(attrs)
        if t == "meta":
            key = (ad.get("property") or ad.get("name") or "").lower().strip()
            val = (ad.get("content") or "").strip()
            if key and val and key not in self.meta:
                self.meta[key] = val
        elif t == "title":
            self._in_title = True
        elif t == "p":
            self._in_p = True
            self._cur_p = []

    def handle_endtag(self, tag):
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t == "p" and self._in_p:
            self._in_p = False
            txt = re.sub(r"\s+", " ", "".join(self._cur_p)).strip()
            if len(txt) >= 45:
                self.paragraphs.append(txt)

    def handle_data(self, data):
        if self._in_title:
            self.title_text += data
        elif self._in_p:
            self._cur_p.append(data)


def extract_article_facts(
    url: str,
    fallback_title: str = "",
    fallback_media: str = "",
    fallback_date: str = "",
) -> dict:
    """Ambil metadata OG resmi + ekstrak 2-3 fakta HANYA dari artikel yang berhasil dibuka.
    Jika terkunci/gagal/paywall -> JANGAN mengarang fakta, tandai 'Belum terverifikasi'."""
    target = (url or "").strip()
    media_name = (fallback_media or "").strip()
    if not media_name and target.startswith("http"):
        media_name = urllib.parse.urlparse(target).netloc.replace("www.", "")
    date_str = (fallback_date or "").strip() or datetime.now(_WIB).strftime("%d %b %Y")
    title_str = (fallback_title or "").strip()

    og_image = ""
    summary = ""
    facts: list[str] = []
    verified = False
    status_label = "Belum terverifikasi / artikel tidak dapat diakses"

    if target.startswith("http"):
        try:
            raw_html = _http_get_text(target, timeout=12)
            p = _ArticleParser()
            p.feed(raw_html)
            og_title = html.unescape(p.meta.get("og:title") or p.title_text or "").strip()
            if og_title and not title_str:
                title_str = og_title
            elif og_title and len(og_title) > 12:
                title_str = og_title
            og_image = (p.meta.get("og:image") or "").strip()
            summary = html.unescape(p.meta.get("og:description") or p.meta.get("description") or "").strip()
            pub_raw = p.meta.get("article:published_time") or p.meta.get("pubdate") or ""
            if pub_raw and not fallback_date:
                date_str = _fmt_date_id(pub_raw)
            if p.meta.get("og:site_name") and not fallback_media:
                media_name = p.meta["og:site_name"].strip()

            body_text = "\n".join(p.paragraphs[:12])
            low_body = body_text.lower()
            is_paywall = any(w in low_body for w in ("subscribe to read", "langganan untuk membaca", "khusus pelanggan"))
            if not is_paywall and len(p.paragraphs) >= 2:
                # Ekstrak 2-3 poin fakta langsung dari paragraf yang terbaca
                for para in p.paragraphs[:4]:
                    sents = re.split(r"(?<=[.!?])\s+", para)
                    for s in sents:
                        s = s.strip()
                        if 35 <= len(s) <= 200 and s not in facts:
                            facts.append(s)
                            if len(facts) >= 3:
                                break
                    if len(facts) >= 3:
                        break
                if facts:
                    verified = True
                    status_label = f"Terverifikasi dari {media_name or 'artikel sumber'}"
            elif summary and len(summary) >= 40 and not is_paywall:
                facts = [summary[:200]]
                verified = True
                status_label = f"Ringkasan metadata dari {media_name or 'artikel sumber'}"
        except Exception:
            pass

    src_label = f"Sumber: {media_name or 'Media Publik'}, {date_str}"
    return {
        "headline": {
            "title": title_str or "Headline Berita",
            "og_image": og_image,
            "media": media_name or "Media Publik",
            "date": date_str,
            "url": target,
            "summary": summary[:220],
        },
        "verified": verified,
        "status_label": status_label,
        "facts": facts,
        "source_label": src_label,
    }
