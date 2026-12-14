"""Milestone 8a: Pengumpul Trending Topik (Google Trends, YouTube, X, Threads) + Generator Ide Konten Instagram."""
import email.utils
import html
from html.parser import HTMLParser
import json
import logging
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

from . import ai, config, pipeline

logger = logging.getLogger("clipku.trending")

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


def _http_get_text(url: str, timeout: int = 12, headers: dict | None = None, public_only: bool = False) -> str:
    hdrs = {"User-Agent": pipeline._HTTP_UA, "Accept-Language": "id-ID,id;q=0.9,en;q=0.8"}
    if headers:
        hdrs.update(headers)
    if public_only:  # URL dari pengguna -> tolak alamat internal (AUDIT-F02)
        with pipeline.open_public_url(url, headers=hdrs, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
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
        return f"{v / 1_000_000:.1f}M views".replace(".0M", "M")
    if v >= 1_000:
        return f"{v / 1_000:.1f}K views".replace(".0K", "K")
    return f"{v} views" if v > 0 else "Populer"


def _fmt_dur_short(sec: float | int) -> str:
    s = max(0, int(round(float(sec or 0))))
    h = s // 3600
    m = (s % 3600) // 60
    r = s % 60
    if h > 0:
        return f"{h}:{m:02d}:{r:02d}"
    return f"{m}:{r:02d}"


def _parse_iso_dur(iso: str) -> int:
    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", str(iso or "").strip())
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


_YT_API_CAT_ID = {
    "politics": "25",
    "finance": "25",
    "national": "25",
    "entertainment": "24",
    "sports": "17",
    "technology": "28",
}


def _fetch_youtube_viral_videos(country: str, category: str) -> tuple[list[dict], str]:
    """Ambil video & Shorts viral via YouTube Data API v3 (jika key tersedia) atau fallback yt-dlp."""
    geo = (country or "ID").upper()
    yt_key = config.youtube_api_key()
    now_str = datetime.now(_WIB).strftime("%d %b %Y, %H:%M WIB")
    videos: list[dict] = []
    seen_ids: set[str] = set()

    if yt_key:
        try:
            params = {
                "part": "snippet,statistics,contentDetails",
                "chart": "mostPopular",
                "regionCode": geo,
                "maxResults": "16",
                "key": yt_key,
            }
            cat_id = _YT_API_CAT_ID.get(category)
            if cat_id:
                params["videoCategoryId"] = cat_id
            api_url = "https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode(params)
            data = json.loads(_http_get_text(api_url, timeout=12))
            for it in (data.get("items") or []):
                vid = (it.get("id") or "").strip()
                sn = it.get("snippet") or {}
                st = it.get("statistics") or {}
                cd = it.get("contentDetails") or {}
                title = (sn.get("title") or "").strip()
                if not vid or not title or vid in seen_ids:
                    continue
                seen_ids.add(vid)
                dur = _parse_iso_dur(cd.get("duration") or "")
                views = int(st.get("viewCount") or 0)
                thumbs = sn.get("thumbnails") or {}
                thumb = (
                    (thumbs.get("high") or {}).get("url")
                    or (thumbs.get("medium") or {}).get("url")
                    or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                )
                plat = "youtube_shorts" if (0 < dur <= 60) else "youtube"
                url = f"https://www.youtube.com/shorts/{vid}" if plat == "youtube_shorts" else f"https://www.youtube.com/watch?v={vid}"
                pub = (sn.get("publishedAt") or "")[:10] or now_str
                videos.append({
                    "id": f"{plat}_{vid}",
                    "video_id": vid,
                    "platform": plat,
                    "title": title,
                    "channel": (sn.get("channelTitle") or "YouTube").strip(),
                    "thumbnail": thumb,
                    "view_count": views,
                    "views_text": _fmt_views_id(views),
                    "duration": dur,
                    "duration_text": _fmt_dur_short(dur) if dur > 0 else "Video",
                    "published_at": pub,
                    "embed_url": f"https://www.youtube.com/embed/{vid}?autoplay=1&rel=0",
                    "url": url,
                    "category": category if category != "all" else _guess_category(title, "entertainment"),
                })
            if videos:
                return videos, "YouTube API v3 (Resmi)"
        except Exception as e:  # AUDIT-F13: jangan diam-diam pindah ke fallback yt-dlp
            logger.warning("YouTube Data API gagal (%s: %s), pakai fallback yt-dlp",
                           type(e).__name__, str(e).replace(yt_key, "***"))  # API key tidak boleh masuk log

    # Fallback otomatis via yt-dlp: gabungkan video reguler + Shorts viral
    q_map = _YT_QUERY_MAP.get(category) or _YT_QUERY_MAP["all"]
    q_main = q_map.get(geo) or q_map.get("ID") or f"trending {geo} {category}"
    q_shorts = f"shorts viral {geo.lower()} hari ini" if category == "all" else f"shorts {q_main}"

    for target, limit in ((f"ytsearch10:{q_main}", 10), (f"ytsearch8:{q_shorts}", 8)):
        try:
            res = pipeline._extract_search_target(target, playlistend=limit)
            for e in (res or {}).get("entries") or []:
                if not isinstance(e, dict):
                    continue
                vid = (e.get("id") or "").strip()
                title = (e.get("title") or "").strip()
                if not vid or not title or vid in seen_ids:
                    continue
                if e.get("is_live") or e.get("live_status") == "is_live":
                    continue
                dur = int(e.get("duration") or 0)
                seen_ids.add(vid)
                channel = (e.get("channel") or e.get("uploader") or "YouTube").strip()
                views = int(e.get("view_count") or 0)
                thumb = pipeline._pick_thumbnail(e, vid) or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                raw_url = (e.get("url") or "").strip()
                is_short = (0 < dur <= 60) or ("/shorts/" in raw_url)
                plat = "youtube_shorts" if is_short else "youtube"
                url = f"https://www.youtube.com/shorts/{vid}" if is_short else f"https://www.youtube.com/watch?v={vid}"
                videos.append({
                    "id": f"{plat}_{vid}",
                    "video_id": vid,
                    "platform": plat,
                    "title": title,
                    "channel": channel,
                    "thumbnail": thumb,
                    "view_count": views,
                    "views_text": _fmt_views_id(views),
                    "duration": dur,
                    "duration_text": _fmt_dur_short(dur) if dur > 0 else "Video",
                    "published_at": now_str,
                    "embed_url": f"https://www.youtube.com/embed/{vid}?autoplay=1&rel=0",
                    "url": url,
                    "category": category if category != "all" else _guess_category(title, "entertainment"),
                })
        except Exception:
            pass

    return videos[:16], "Fallback yt-dlp"


def _fetch_social_short_radar(country: str, category: str, google_topics: list[dict]) -> list[dict]:
    """Tarik video viral bergaya TikTok & IG Reels Indonesia via yt-dlp dengan graceful fallback."""
    geo = (country or "ID").upper()
    now_str = datetime.now(_WIB).strftime("%d %b %Y, %H:%M WIB")
    seed_kw = (google_topics[0]["topic"] if google_topics else "indonesia")[:32]
    out: list[dict] = []
    seen: set[str] = set()

    queries = [
        ("tiktok", f"tiktok viral {geo.lower()} hari ini {seed_kw}".strip()),
        ("instagram_reels", f"reels instagram viral {geo.lower()} hari ini".strip()),
    ]
    for plat, q in queries:
        found = 0
        try:
            res = pipeline._extract_search_target(f"ytsearch5:{q}", playlistend=5)
            for e in (res or {}).get("entries") or []:
                if not isinstance(e, dict):
                    continue
                vid = (e.get("id") or "").strip()
                title = (e.get("title") or "").strip()
                if not vid or not title or vid in seen:
                    continue
                dur = int(e.get("duration") or 0)
                if dur > 180:
                    continue
                seen.add(vid)
                channel = (e.get("channel") or e.get("uploader") or ("TikTok Radar" if plat == "tiktok" else "Reels Radar")).strip()
                views = int(e.get("view_count") or 0)
                thumb = pipeline._pick_thumbnail(e, vid) or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
                url = f"https://www.youtube.com/shorts/{vid}" if (0 < dur <= 60) else f"https://www.youtube.com/watch?v={vid}"
                out.append({
                    "id": f"{plat}_{vid}",
                    "video_id": vid,
                    "platform": plat,
                    "title": title,
                    "channel": channel,
                    "thumbnail": thumb,
                    "view_count": views,
                    "views_text": _fmt_views_id(views),
                    "duration": dur or 30,
                    "duration_text": _fmt_dur_short(dur or 30),
                    "published_at": now_str,
                    "embed_url": f"https://www.youtube.com/embed/{vid}?autoplay=1&rel=0",
                    "url": url,
                    "category": category if category != "all" else _guess_category(title, "entertainment"),
                })
                found += 1
                if found >= 3:
                    break
        except Exception:
            pass

        # Graceful fallback kartu referensi tagar jika platform membatasi akses tanpa login
        if found == 0:
            tag_slug = re.sub(r"[^a-zA-Z0-9]+", "", seed_kw.lower()) or "viralindonesia"
            ref_url = (
                f"https://www.tiktok.com/tag/{tag_slug}"
                if plat == "tiktok"
                else f"https://www.instagram.com/explore/tags/{tag_slug}/"
            )
            out.append({
                "id": f"{plat}_ref_{tag_slug}",
                "video_id": "",
                "platform": plat,
                "title": f"Tagar Ramai #{tag_slug} ({geo})",
                "channel": "TikTok Trending" if plat == "tiktok" else "Instagram Reels",
                "thumbnail": "",
                "view_count": 0,
                "views_text": "Trending Tagar",
                "duration": 0,
                "duration_text": "Referensi",
                "published_at": now_str,
                "embed_url": "",
                "url": ref_url,
                "is_reference": True,
                "category": category if category != "all" else "entertainment",
            })
    return out


def resolve_preview_stream(url: str) -> dict:
    """Kembalikan embed_url atau stream URL yang bisa diputar langsung di inline preview UI."""
    u = (url or "").strip()
    if not u:
        raise ValueError("URL video kosong.")
    vid = pipeline._video_id(u)
    plat = pipeline.detect_platform(u)
    if plat == "youtube" and vid:
        return {
            "kind": "iframe",
            "embed_url": f"https://www.youtube.com/embed/{vid}?autoplay=1&rel=0",
            "url": u,
        }
    if plat == "tiktok":
        m = re.search(r"/video/(\d+)", u)
        if m:
            return {
                "kind": "iframe",
                "embed_url": f"https://www.tiktok.com/embed/v2/{m.group(1)}",
                "url": u,
            }
    if plat == "instagram":
        m = re.search(r"/(?:reel|reels|p)/([A-Za-z0-9_-]+)", u)
        if m:
            return {
                "kind": "iframe",
                "embed_url": f"https://www.instagram.com/reel/{m.group(1)}/embed/",
                "url": u,
            }
    return {"kind": "external", "embed_url": "", "url": u}


def _fetch_youtube_trending(country: str, category: str) -> list[dict]:
    """Wrapper kompatibilitas untuk item topik YouTube."""
    vids, _ = _fetch_youtube_viral_videos(country, category)
    return [
        {
            "id": v["id"],
            "topic": v["title"],
            "category": v["category"],
            "source": "YouTube",
            "traffic_or_views": v["views_text"],
            "published_at": v["published_at"],
            "related_articles": [{
                "title": v["title"],
                "media": f"YouTube · {v['channel']}",
                "url": v["url"],
                "date": v["published_at"],
            }],
            "license_note": LICENSE_NOTE,
        }
        for v in vids[:6]
    ]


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
    """Ambil Visual Viral Video Radar (YouTube, Shorts, TikTok, IG Reels) + Berita Google Trends (cache 1 jam)."""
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
    yt_videos, yt_mode = _fetch_youtube_viral_videos(geo, cat)
    social_videos = _fetch_social_short_radar(geo, cat, google_items)
    x_items, x_status = _fetch_x_trends(geo, cat)

    viral_videos = yt_videos + social_videos
    trending_topics = google_items + x_items
    yt_as_topics = [
        {
            "id": v["id"],
            "topic": v["title"],
            "category": v["category"],
            "source": "YouTube",
            "traffic_or_views": v["views_text"],
            "published_at": v["published_at"],
            "related_articles": [{
                "title": v["title"],
                "media": f"YouTube · {v['channel']}",
                "url": v["url"],
                "date": v["published_at"],
            }],
            "license_note": LICENSE_NOTE,
        }
        for v in yt_videos[:6]
    ]
    combined = google_items + yt_as_topics + x_items

    n_yt = sum(1 for v in viral_videos if v["platform"] == "youtube")
    n_shorts = sum(1 for v in viral_videos if v["platform"] == "youtube_shorts")
    n_tt = sum(1 for v in viral_videos if v["platform"] == "tiktok")
    n_ig = sum(1 for v in viral_videos if v["platform"] == "instagram_reels")

    payload = {
        "country": geo,
        "category": cat,
        "cached": False,
        "fetched_at": datetime.now(_WIB).strftime("%d %b %Y, %H:%M WIB"),
        "youtube_source": yt_mode,
        "sources_status": {
            "google": {"status": "ok" if google_items else "empty", "count": len(google_items)},
            "youtube": {"status": "ok" if yt_videos else "empty", "count": n_yt + n_shorts, "mode": yt_mode},
            "youtube_shorts": {"status": "ok" if n_shorts else "empty", "count": n_shorts},
            "tiktok": {"status": "ok" if n_tt else "empty", "count": n_tt},
            "instagram_reels": {"status": "ok" if n_ig else "empty", "count": n_ig},
            "x": x_status,
        },
        "viral_videos": viral_videos,
        "trending_topics": trending_topics,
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
        summary = (a.get("summary") or a.get("description") or "").strip()
        if title or media or summary:
            out.append({
                "title": title or "Artikel Referensi",
                "media": media or "Sumber Publik",
                "url": url,
                "date": date or datetime.now(_WIB).strftime("%d %b %Y"),
                "summary": summary,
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

    # Fallback terstruktur (Lite Mode) — olah ringkasan/judul tiap artikel menjadi poin & slide yang bervariasi
    s0 = srcs[0] if len(srcs) > 0 else None
    s1 = srcs[1] if len(srcs) > 1 else s0
    s2 = srcs[2] if len(srcs) > 2 else (srcs[1] if len(srcs) > 1 else s0)
    c0, c1, c2 = _cite(s0), _cite(s1), _cite(s2)

    # Kumpulkan kalimat deskripsi/ringkasan yang berbeda dari judul agar poin & slide tidak berulang
    extra_sents: list[tuple[str, str]] = []
    for src in srcs:
        cite = _cite(src)
        for sent in re.split(r"(?<=[.!?])\s+", src.get("summary") or ""):
            sent = sent.strip()
            if len(sent) >= 25 and sent.lower() != (src.get("title") or "").lower():
                if sent not in [x[0] for x in extra_sents]:
                    extra_sents.append((sent, cite))

    sensitive = cat in ("politics", "finance")
    verify_tag = " [Kategori sensitif: kutip langsung laporan resmi]" if sensitive else ""
    lite_note = "Ide disusun dari ringkasan berita mode lokal (Lite Mode, tanpa LLM)."

    p1_detail = (
        f"Topik \"{clean_topic}\" mencuat seiring laporan awal berjudul \"{s0['title']}\" {c0}."
        if s0 else f"Topik \"{clean_topic}\" sedang ramai dibicarakan publik."
    )
    if len(extra_sents) >= 1:
        p2_detail = f"{extra_sents[0][0]} {extra_sents[0][1]}."
    elif s1 and s1 is not s0 and s1["title"] != s0["title"]:
        p2_detail = f"Media lain turut menyoroti detail: \"{s1['title']}\" {c1}."
    else:
        p2_detail = f"Sorotan utama merujuk pada rilis terbaru dari {s1['media']} pada {s1['date']} mengenai {clean_topic} {c1}."

    if len(extra_sents) >= 2:
        p3_detail = f"{extra_sents[1][0]} {extra_sents[1][1]}.{verify_tag}"
    elif s2 and s2 is not s0 and s2["title"] not in (s0["title"], s1["title"] if s1 else ""):
        p3_detail = f"Sudut pandang dampak publik dilaporkan dalam \"{s2['title']}\" {c2}.{verify_tag}"
    else:
        p3_detail = (
            f"Publik mencermati dampak lanjutan topik ini; pastikan memverifikasi pembaruan resmi dari {s2['media']} ({s2['date']}) {c2}.{verify_tag}"
            if s2 else f"Publik mencermati dampak lanjutan topik ini — selalu rujuk sumber resmi sebelum menyebarkan.{verify_tag}"
        )

    hook = f"Sedang ramai dibahas: {clean_topic} — ini konteks dan faktanya berdasarkan laporan {c0}."
    points = [
        f"Konteks Kejadian: {p1_detail}",
        f"Fakta Utama dari Berita: {p2_detail}",
        f"Dampak & Sorotan Publik: {p3_detail}",
    ]
    cta = f"Simpan unggahan ini agar tidak ketinggalan pembaruan resmi. ({lite_note})"

    slide2_body = p1_detail
    slide3_body = (
        f"Detail utama: {extra_sents[0][0]} {extra_sents[0][1]}"
        if len(extra_sents) >= 1 else (
            f"Laporan lanjutan menyoroti: \"{s1['title']}\" {c1}"
            if (s1 and s0 and s1["title"] != s0["title"])
            else f"Fakta inti yang perlu diketahui dari laporan {s1['media']} ({s1['date']}): fokus pada perkembangan {clean_topic} {c1}."
            if s1 else f"Fokus utama pembahasan {clean_topic} {c1}."
        )
    )
    slide4_body = (
        f"Implikasi & sorotan: {extra_sents[1][0]} {extra_sents[1][1]}{verify_tag}"
        if len(extra_sents) >= 2 else (
            f"Perspektif tambahan: \"{s2['title']}\" {c2}{verify_tag}"
            if (s2 and s0 and s2["title"] not in (s0["title"], s1["title"] if s1 else ""))
            else f"Langkah bijak untuk audiens: pantau perkembangan lanjutan & cek tanggal rilis berita {c2}.{verify_tag}"
        )
    )

    carousel = [
        {"slide": 1, "title": clean_topic, "body": f"Rangkuman isu terkini mode lokal berdasarkan laporan {c0}."},
        {"slide": 2, "title": "Konteks Kejadian", "body": slide2_body},
        {"slide": 3, "title": "Fakta Utama Berita", "body": slide3_body},
        {"slide": 4, "title": "Dampak & Sorotan Publik", "body": slide4_body},
        {"slide": 5, "title": "Sumber & Verifikasi", "body": f"{lite_note} Selalu cantumkan sumber media & tanggal saat mengutip."},
    ]

    src_footer = "\n".join(f"- {s['media']} ({s['date']}): {s['title']}" for s in srcs) or "- Verifikasi sumber resmi sebelum publikasi."
    cat_tag = {
        "politics": "#BeritaPolitik", "finance": "#KeuanganIndonesia", "national": "#BeritaNasional",
        "entertainment": "#HiburanIndonesia", "sports": "#OlahragaIndonesia", "technology": "#TeknologiIndonesia",
    }.get(cat, "#TrendingIndonesia")
    hashtags = [cat_tag, "#InfoTerkini", "#FaktaBerita", "#IndonesiaUpdate", "#KontenEdukasi"]
    caption = (
        f"{clean_topic}\n\n"
        f"Konteks: {p1_detail}\n"
        f"Fakta utama: {p2_detail}\n"
        f"Sorotan publik: {p3_detail}\n\n"
        f"Catatan: {lite_note}\n"
        f"Sumber rujukan:\n{src_footer}\n\n"
        + " ".join(hashtags)
    )
    return {
        "topic": clean_topic,
        "category": cat,
        "mode": "lite",
        "note": lite_note,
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
            raw_html = _http_get_text(target, timeout=12, public_only=True)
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
        except Exception as e:  # AUDIT-F13
            logger.warning("Ekstrak fakta artikel gagal untuk %s (%s: %s)", target[:120], type(e).__name__, e)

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
