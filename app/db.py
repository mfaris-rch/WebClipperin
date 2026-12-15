"""Project history ClipKu — SQLite (stdlib, tanpa dependency baru)."""
import json
import sqlite3
import time
import uuid

from .config import DATA

DB_PATH = DATA / "clipku.db"


def _conn():
    c = sqlite3.connect(str(DB_PATH))
    c.row_factory = sqlite3.Row
    return c


def init_db():
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS projects(
            id TEXT PRIMARY KEY, video_id TEXT, url TEXT, title TEXT,
            uploader TEXT, duration REAL, thumbnail TEXT, status TEXT,
            n_clips INTEGER, clips_json TEXT, segments_json TEXT,
            transcript_source TEXT, created_at REAL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS renders(
            id TEXT PRIMARY KEY, project_id TEXT, clip_index INTEGER,
            start REAL, end REAL, format TEXT, title TEXT, file TEXT,
            status TEXT, created_at REAL)""")
        # migrasi: simpan info_json (termasuk heatmap) untuk project baru
        cols = [r[1] for r in c.execute("PRAGMA table_info(projects)")]
        if "info_json" not in cols:
            c.execute("ALTER TABLE projects ADD COLUMN info_json TEXT")
        if "project_type" not in cols:
            c.execute("ALTER TABLE projects ADD COLUMN project_type TEXT DEFAULT 'analysis'")


def new_id():
    return uuid.uuid4().hex[:12]


def save_project(video_id, url, info, clips, segments, transcript_source, status="ready", project_type="analysis"):
    pid = new_id()
    now = time.time()
    with _conn() as c:
        c.execute(
            "INSERT INTO projects(id, video_id, url, title, uploader, duration, thumbnail,"
            " status, n_clips, clips_json, segments_json, transcript_source, created_at,"
            " info_json, project_type) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (pid, video_id, url, info.get("title", ""), info.get("uploader", ""),
             info.get("duration", 0), info.get("thumbnail", ""), status,
             len(clips), json.dumps(clips, ensure_ascii=False),
             json.dumps(segments, ensure_ascii=False), transcript_source, now,
             json.dumps({"id": info.get("id"), "webpage_url": info.get("webpage_url"),
                         "heatmap": info.get("heatmap") or [],
                         "transcript_note": info.get("transcript_note", ""),
                         "ai_note": info.get("ai_note", "")}, ensure_ascii=False),
             project_type),
        )
    return pid


def list_projects(limit=12):
    with _conn() as c:
        rows = c.execute(
            "SELECT id, video_id, url, title, uploader, duration, thumbnail,"
            " status, n_clips, transcript_source, created_at,"
            " COALESCE(project_type, 'analysis') AS project_type"
            " FROM projects ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_project(pid):
    with _conn() as c:
        r = c.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    if not r:
        return None
    d = dict(r)
    d["clips"] = json.loads(d.pop("clips_json") or "[]")
    d["segments"] = json.loads(d.pop("segments_json") or "[]")
    try:
        extra = json.loads(d.pop("info_json") or "{}")
    except Exception:
        extra = {}
    d["info"] = {
        "id": d.get("video_id"), "title": d.get("title"),
        "uploader": d.get("uploader"), "duration": d.get("duration"),
        "thumbnail": d.get("thumbnail"), "url": d.get("url"),
        "webpage_url": extra.get("webpage_url") or d.get("url"),
        "heatmap": extra.get("heatmap") or [],
        "transcript_note": extra.get("transcript_note", ""),
        "ai_note": extra.get("ai_note", ""),  # EVAL-10 #6: alasan turun ke LITE
    }
    return d


def update_project_status(pid, status):
    with _conn() as c:
        c.execute("UPDATE projects SET status=? WHERE id=?", (status, pid))


def list_active_refs():
    """Kembalikan (active_video_ids, active_render_files, active_thumbs) dari SQLite."""
    with _conn() as c:
        prows = c.execute("SELECT video_id, thumbnail FROM projects").fetchall()
        rrows = c.execute("SELECT file FROM renders").fetchall()
    vids = {r[0] for r in prows if r[0]}
    thumbs = {r[1] for r in prows if r[1]}
    rfiles = {r[0] for r in rrows if r[0]}
    return vids, rfiles, thumbs


def delete_project(pid):
    """Ambil referensi file milik project sebelum menghapus baris SQLite.
    Return dict(video_id, thumbnail, render_files, vid_still_used) atau None bila tidak ada."""
    with _conn() as c:
        prow = c.execute("SELECT video_id, thumbnail FROM projects WHERE id=?", (pid,)).fetchone()
        if not prow:
            return None
        vid, thumb = prow[0], prow[1]
        rrows = c.execute("SELECT file FROM renders WHERE project_id=?", (pid,)).fetchall()
        render_files = [r[0] for r in rrows if r[0]]
        c.execute("DELETE FROM renders WHERE project_id=?", (pid,))
        c.execute("DELETE FROM projects WHERE id=?", (pid,))
        other = 0
        if vid:
            other = c.execute("SELECT COUNT(*) FROM projects WHERE video_id=?", (vid,)).fetchone()[0]
    return {
        "video_id": vid,
        "thumbnail": thumb,
        "render_files": render_files,
        "vid_still_used": other > 0,
    }


def save_render(project_id, clip_index, start, end, format_, title, file, status="completed"):
    rid = new_id()
    with _conn() as c:
        c.execute(
            "INSERT INTO renders VALUES (?,?,?,?,?,?,?,?,?,?)",
            (rid, project_id, clip_index, start, end, format_, title, file, status, time.time()),
        )
    return rid


def list_renders(project_id):
    with _conn() as c:
        rows = c.execute(
            "SELECT * FROM renders WHERE project_id=? ORDER BY created_at DESC",
            (project_id,)).fetchall()
    return [dict(r) for r in rows]


def get_render(rid):
    with _conn() as c:
        r = c.execute("SELECT * FROM renders WHERE id=?", (rid,)).fetchone()
    return dict(r) if r else None


def delete_render(rid):
    with _conn() as c:
        c.execute("DELETE FROM renders WHERE id=?", (rid,))


init_db()
