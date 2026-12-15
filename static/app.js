/* ClipKu AI v3 frontend — vanilla JS, no framework */
const $ = id => document.getElementById(id);

/* ---------- Crisp inline Lucide-style SVG icons (zero emojis) ---------- */
const SVG_PATHS = {
  scissors: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><line x1="20" y1="4" x2="8.12" y2="15.88"/><line x1="14.47" y1="14.48" x2="20" y2="20"/><line x1="8.12" y1="8.12" x2="12" y2="12"/>',
  play: '<polygon points="5 3 19 12 5 21 5 3"/>',
  pause: '<rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/>',
  eye: '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>',
  trash: '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>',
  star: '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
  flame: '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
  lightbulb: '<path d="M9 18h6"/><path d="M10 22h4"/><path d="M12 2a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z"/>',
  smile: '<circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><line x1="9" y1="9" x2="9.01" y2="9"/><line x1="15" y1="9" x2="15.01" y2="9"/>',
  heart: '<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>',
  zap: '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
  book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
  target: '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
  music: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
  barChart: '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>',
  film: '<rect x="2" y="2" width="20" height="20" rx="2.18"/><line x1="7" y1="2" x2="7" y2="22"/><line x1="17" y1="2" x2="17" y2="22"/><line x1="2" y1="12" x2="22" y2="12"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  alert: '<circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>',
  info: '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>',
  fileText: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>',
  zoomIn: '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/>',
  zoomOut: '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="8" y1="11" x2="14" y2="11"/>',
  extLink: '<path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/>',
  chevronUp: '<polyline points="18 15 12 9 6 15"/>',
  chevronDown: '<polyline points="6 9 12 15 18 9"/>',
  plus: '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
};

function ico(name, cls = "ico") {
  const p = SVG_PATHS[name] || SVG_PATHS.info;
  return '<svg class="' + cls + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">' + p + "</svg>";
}

function stripEmoji(str) {
  return String(str == null ? "" : str)
    .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\uFE0F]/gu, "")
    .replace(/\s+/g, " ")
    .trim();
}

const CAT_ICON = {
  Viral: "flame",
  Educational: "lightbulb",
  Funny: "smile",
  Emotional: "heart",
  Surprising: "zap",
  Story: "book",
  Advice: "target",
};

const state = {
  projectId: null, lastJobId: null, info: null, clips: [], renders: [],
  clipIndex: 0, manualClip: null, content: null, catFilter: "all",
  trim: {
    start: 0, end: 40, dur: 0, viewMin: 0, viewMax: 0,
    zoomed: false, loop: false, previewPlaying: false,
    isLocal: false, ytId: "", data: null,
  },
  opts: {
    format: "9:16", quality: "1080p", crop: "center", style: "pill", size: "M", pos: "bottom",
    preset: "tiktok", hcolor: "blue", layout: "", bg: "", wmpos: "top-right",
  },
  ed: {
    viewMin: 0, viewMax: 120, half: 90, showSafeZone: false,
    clipText: "", playing: false, playheadSec: 0, loop: false,
    draggingPlayhead: false, playFromInside: false,
  },
  wmImageData: null,
};

/* ---------- YouTube IFrame Player API singleton loader ---------- */
let _ytApiPromise = null;
let _projYtPlayer = null;
let _projYtReady = false;
let _projYtVideoId = "";
let _edYtPlayer = null;
let _edYtReady = false;
let _edYtVideoId = "";
let _playheadTimer = null;
let _edTimer = null;

function ensureYouTubeAPI() {
  if (window.YT && window.YT.Player) return Promise.resolve(true);
  if (_ytApiPromise) return _ytApiPromise;
  _ytApiPromise = new Promise(resolve => {
    const prev = window.onYouTubeIframeAPIReady;
    let done = false;
    const finish = ok => { if (!done) { done = true; resolve(ok); } };
    window.onYouTubeIframeAPIReady = () => {
      if (typeof prev === "function") { try { prev(); } catch {} }
      finish(true);
    };
    const tag = document.createElement("script");
    tag.src = "https://www.youtube.com/iframe_api";
    tag.async = true;
    tag.onerror = () => finish(false);
    document.head.appendChild(tag);
    setTimeout(() => finish(Boolean(window.YT && window.YT.Player)), 6000);
  });
  return _ytApiPromise;
}

function parseTime(str) {
  const s = String(str || "").trim();
  if (!s) return NaN;
  if (/^\d+(\.\d+)?$/.test(s)) return parseFloat(s);
  const parts = s.split(":").map(x => x.trim());
  if (parts.length === 2 && parts.every(x => /^\d+(\.\d+)?$/.test(x))) {
    return parseFloat(parts[0]) * 60 + parseFloat(parts[1]);
  }
  if (parts.length === 3 && parts.every(x => /^\d+(\.\d+)?$/.test(x))) {
    return parseFloat(parts[0]) * 3600 + parseFloat(parts[1]) * 60 + parseFloat(parts[2]);
  }
  return NaN;
}

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g,
    m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
}

// AUDIT-F21: URL dari feed luar hanya boleh http(s); "javascript:" dll. jadi "#".
function safeUrl(u) {
  const s = String(u == null ? "" : u).trim();
  return /^https?:\/\//i.test(s) ? s : "#";
}

function fmt(s) {
  s = Math.max(0, Number(s) || 0);
  const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), sec = Math.floor(s % 60);
  const mm = h > 0 ? String(m).padStart(2, "0") : m;
  return (h > 0 ? h + ":" : "") + mm + ":" + String(sec).padStart(2, "0");
}

function fmtDur(sec) {
  sec = Math.max(0, Math.round(Number(sec) || 0));
  if (sec < 60) return sec + " dtk";
  const h = Math.floor(sec / 3600);
  const m = Math.floor((sec % 3600) / 60);
  const s = sec % 60;
  if (h > 0) return h + " jam " + m + " mnt " + s + " dtk";
  return m + " mnt " + s + " dtk";
}

// Pesan error API yang bisa dibaca manusia untuk semua bentuk respons (AUDIT-F11)
const HTTP_STATUS_MSG = {
  400: "Permintaan tidak valid.",
  404: "Data tidak ditemukan (mungkin sudah dihapus atau server baru di-restart).",
  405: "Aksi ini tidak didukung server.",
  413: "File terlalu besar.",
  422: "Data yang dikirim tidak valid.",
  429: "Terlalu banyak permintaan. Tunggu sebentar lalu coba lagi.",
  500: "Terjadi kesalahan di server ClipKu. Coba lagi; bila terulang, lihat pesan di jendela server (run.bat).",
  502: "Server ClipKu tidak bisa dihubungi lewat proxy. Coba lagi sebentar lagi.",
  503: "Server ClipKu sedang sibuk atau belum siap. Coba lagi sebentar lagi.",
};
const PYDANTIC_MSG = {
  missing: "wajib diisi",
  int_parsing: "harus berupa angka bulat", int_type: "harus berupa angka bulat",
  float_parsing: "harus berupa angka", float_type: "harus berupa angka",
  bool_parsing: "harus berupa ya/tidak", bool_type: "harus berupa ya/tidak",
  string_type: "harus berupa teks", string_too_long: "terlalu panjang", string_too_short: "terlalu pendek",
  json_invalid: "format datanya tidak valid", literal_error: "pilihannya tidak dikenal", enum: "pilihannya tidak dikenal",
  less_than_equal: "terlalu besar", greater_than_equal: "terlalu kecil",
  list_type: "harus berupa daftar", dict_type: "harus berupa objek", model_attributes_type: "harus berupa objek",
};
// Frasa bawaan server (bahasa Inggris) diganti pesan berdasarkan status HTTP.
const HTTP_GENERIC_DETAIL = ["Not Found", "Method Not Allowed", "Internal Server Error", "Bad Request", "Unprocessable Entity"];

function apiErrorMessage(j, status) {
  const d = j && j.detail;
  if (typeof d === "string" && d.trim() && !HTTP_GENERIC_DETAIL.includes(d.trim())) return d;
  if (Array.isArray(d) && d.length) {  // error validasi FastAPI (422): list objek {loc, msg, type}
    const parts = d.slice(0, 3).map(x => {
      const loc = (x && Array.isArray(x.loc) ? x.loc : [])
        .filter(p => typeof p === "string" && !["body", "query", "path"].includes(p));
      return (loc.length ? loc.join(".") + " " : "") + (PYDANTIC_MSG[x && x.type] || "nilainya tidak valid");
    });
    return "Data yang dikirim tidak valid: " + parts.join("; ") + (d.length > 3 ? "; dan lainnya" : "") + ".";
  }
  if (d && typeof d === "object" && typeof (d.message || d.msg) === "string" && (d.message || d.msg).trim()) {
    return d.message || d.msg;
  }
  return (HTTP_STATUS_MSG[status] || (status >= 500 ? HTTP_STATUS_MSG[500] : "Permintaan gagal.")) + " (HTTP " + status + ")";
}

async function api(method, path, body) {
  let r;
  try {
    r = await fetch(path, {
      method, headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Tidak bisa terhubung ke server ClipKu. Pastikan server (jendela run.bat) masih berjalan, lalu coba lagi.");
  }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(apiErrorMessage(j, r.status));
  return j;
}

function applyJobUI(j, barEl, msgEl, opts = {}) {
  const pct = Math.max(0, Math.min(100, Number(j.progress) || 0));
  if (barEl) barEl.style.width = pct + "%";
  if (msgEl) msgEl.textContent = stripEmoji(j.message || "");
  if (opts.stageEl) {
    const st = j.stage || j.status || "queued";
    opts.stageEl.textContent = st;
    opts.stageEl.className = "stage-badge stage-" + st;
  }
  if (opts.pctEl) opts.pctEl.textContent = pct + "%";
  if (typeof opts.onUpdate === "function") opts.onUpdate(j);
}

// Tanpa batas waktu tetap: job panjang (video berjam-jam) tetap dipantau selama server melaporkannya
// berjalan. Job yang macet diakhiri server dengan status error (AUDIT-F14, lihat F08).
async function pollJobFallback(jid, barEl, msgEl, opts = {}) {
  while (true) {
    const j = await api("GET", "/api/jobs/" + jid);
    applyJobUI(j, barEl, msgEl, opts);
    if (j.status === "done") return j.result;
    if (j.status === "error") throw new Error(j.error || "Terjadi kesalahan.");
    await new Promise(r => setTimeout(r, 1200));
  }
}

function pollJob(jid, barEl, msgEl, opts = {}) {
  if (typeof EventSource === "undefined") {
    return pollJobFallback(jid, barEl, msgEl, opts);
  }
  return new Promise((resolve, reject) => {
    let settled = false;
    const es = new EventSource("/api/jobs/" + jid + "/events");
    es.onmessage = e => {
      try {
        const j = JSON.parse(e.data);
        applyJobUI(j, barEl, msgEl, opts);
        if (j.status === "done") {
          settled = true;
          es.close();
          resolve(j.result);
        } else if (j.status === "error") {
          settled = true;
          es.close();
          reject(new Error(j.error || "Terjadi kesalahan."));
        }
      } catch { /* abaikan parse error */ }
    };
    es.onerror = () => {
      if (settled) return;
      es.close();
      pollJobFallback(jid, barEl, msgEl, opts).then(resolve, reject);
    };
  });
}

function closeSidebar() {
  const sb = $("app-sidebar");
  const bd = $("sb-backdrop");
  if (sb) sb.classList.remove("open");
  if (bd) bd.classList.add("hidden");
}

function setActiveSidebar(activeId) {
  document.querySelectorAll(".sb-item").forEach(b => b.classList.toggle("active", b.id === activeId));
}

function showView(name) {
  if (name !== "project") stopPreviewPlayer();
  if (name !== "editor") stopEditorPreview();
  document.body.classList.toggle("mode-project", name === "project");
  document.body.classList.toggle("mode-editor", name === "editor");
  document.querySelectorAll(".view").forEach(v => v.classList.add("hidden"));
  $("view-" + name).classList.remove("hidden");
  if (name === "settings") setActiveSidebar("nav-settings");
  else if (name === "editor") setActiveSidebar("nav-editor");
  else if (name === "project") setActiveSidebar("nav-projects");
  else if (name === "home") setActiveSidebar("nav-dashboard");
  closeSidebar();
  window.scrollTo(0, 0);
}

function openModal(title, bodyHtml) {
  $("modal-title").textContent = title;
  $("modal-body").innerHTML = bodyHtml;
  $("modal").classList.remove("hidden");
}
$("modal-close").onclick = () => $("modal").classList.add("hidden");
$("modal").onclick = e => { if (e.target.id === "modal") $("modal").classList.add("hidden"); };

if ($("btn-sidebar-toggle")) {
  $("btn-sidebar-toggle").onclick = () => {
    const sb = $("app-sidebar"), bd = $("sb-backdrop");
    if (sb) sb.classList.toggle("open");
    if (bd) bd.classList.toggle("hidden", !sb || !sb.classList.contains("open"));
  };
}
if ($("btn-sidebar-close")) $("btn-sidebar-close").onclick = closeSidebar;
if ($("sb-backdrop")) $("sb-backdrop").onclick = closeSidebar;

$("nav-home").onclick = () => { goHome(); switchSourceTab("youtube"); };
$("nav-dashboard").onclick = () => { goHome(); switchSourceTab("youtube"); };
if ($("btn-sb-new")) {
  $("btn-sb-new").onclick = () => {
    goHome();
    switchSourceTab("youtube");
    setTimeout(() => { if ($("url")) $("url").focus(); }, 100);
  };
}
if ($("nav-projects")) {
  $("nav-projects").onclick = () => {
    goHome();
    setActiveSidebar("nav-projects");
    setTimeout(() => {
      const el = $("projects");
      if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 80);
  };
}
if ($("nav-editor")) {
  $("nav-editor").onclick = () => {
    if (state.projectId && state.clips && state.clips.length) {
      openEditor(state.clipIndex >= 0 ? state.clipIndex : 0);
    } else {
      goHome();
      setActiveSidebar("nav-projects");
      const el = $("projects");
      if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };
}
if ($("nav-compilation")) {
  $("nav-compilation").onclick = () => { goHome(); switchSourceTab("compilation"); setActiveSidebar("nav-compilation"); };
}
if ($("nav-album")) {
  $("nav-album").onclick = () => { goHome(); switchSourceTab("album"); setActiveSidebar("nav-album"); };
}
if ($("nav-trending")) {
  $("nav-trending").onclick = () => { goHome(); switchSourceTab("trending"); setActiveSidebar("nav-trending"); };
}
$("nav-settings").onclick = () => { showView("settings"); loadSettings(); };

async function goHome() {
  showView("home");
  loadProjects();
  try {
    const s = await api("GET", "/api/settings");
    const isFull = s.ai_mode_effective === "full";
    const mode = isFull ? "Full AI (" + (s.ai_provider || "gemini") + ")" : "Lite";
    $("ai-mode-note").textContent = "Mode: " + mode +
      (s.ai_configured ? " — AI API terhubung" : " — tanpa API key, tetap bisa dipakai.");
    if ($("sb-engine-mode")) $("sb-engine-mode").textContent = isFull ? "Gemini AI" : "Lite Mode";
    if (s.version && $("app-ver")) $("app-ver").textContent = "v" + s.version;
  } catch { /* abaikan */ }
  try {
    const ev = await api("GET", "/api/eval");
    const pill = $("eval-pill");
    if (ev && ev.available && ev.summary) {
      pill.innerHTML = ico("barChart", "ico ico-sm") +
        " Eval: Top-3 Hit " + esc(ev.summary.top3_hit_rate_pct) + "% (" +
        esc(ev.summary.top3_hits) + "/" + esc(ev.summary.total_queries) + " momen · " +
        esc(ev.summary.total_videos) + " video)";
      pill.classList.remove("hidden");
      if ($("sb-eval-stat")) $("sb-eval-stat").textContent = "Top-3 Hit " + ev.summary.top3_hit_rate_pct + "%";
    }
  } catch { /* abaikan */ }
}

$("btn-demo").onclick = async () => {
  hide($("analyze-error"));
  $("btn-demo").disabled = true;
  $("analyze-progress").classList.remove("hidden");
  try {
    const { job_id } = await api("POST", "/api/demo");
    state.lastJobId = job_id;
    const res = await pollJob(job_id, $("analyze-bar"), $("analyze-msg"), {
      stageEl: $("analyze-stage"), pctEl: $("analyze-pct"),
    });
    openProject(res.project_id, res);
  } catch (e) {
    showErr($("analyze-error"), e.message);
  } finally {
    $("btn-demo").disabled = false;
  }
};

function thumbUrl(obj) {
  if (!obj) return "";
  if (obj.thumbnail && (obj.thumbnail.startsWith("/") || obj.thumbnail.startsWith("http"))) {
    return obj.thumbnail;
  }
  const vid = obj.video_id || obj.id || "";
  if (vid && !/^(up_|tt_|ig_|comp_|alb_|fact_)/.test(vid)) {
    return "https://i.ytimg.com/vi/" + vid + "/hqdefault.jpg";
  }
  return "";
}

function isSupportedVideoUrl(u) {
  const low = String(u || "").toLowerCase();
  return (
    low.includes("youtube.com") || low.includes("youtu.be") ||
    low.includes("tiktok.com") || low.includes("instagram.com") || low.includes("instagr.am")
  );
}

/* ---------- home: source tabs (youtube | upload | compilation) ---------- */
let selectedUploadFile = null;
function switchSourceTab(v) {
  document.querySelectorAll("#source-tabs .pill").forEach(x => x.classList.toggle("selected", x.dataset.v === v));
  $("panel-youtube").classList.toggle("hidden", v !== "youtube");
  $("panel-upload").classList.toggle("hidden", v !== "upload");
  $("panel-compilation").classList.toggle("hidden", v !== "compilation");
  $("panel-album").classList.toggle("hidden", v !== "album");
  $("panel-trending").classList.toggle("hidden", v !== "trending");
  hide($("url-error")); hide($("analyze-error"));
  if (v === "compilation" || v === "album" || v === "trending") hide($("analyze-progress"));
  if (v === "trending" && typeof trState !== "undefined" && !trState.loaded) loadTrending(false);
}
document.querySelectorAll("#source-tabs .pill").forEach(b => {
  b.onclick = () => switchSourceTab(b.dataset.v);
});

function setUploadFile(f) {
  hide($("analyze-error"));
  if (!f) return;
  const ext = (f.name.split(".").pop() || "").toLowerCase();
  if (!["mp4", "mov"].includes(ext)) {
    return showErr($("analyze-error"), "Format tidak didukung. Pilih file MP4 atau MOV.");
  }
  if (f.size > 2 * 1024 * 1024 * 1024) {
    return showErr($("analyze-error"), "Ukuran file melebihi batas maksimal 2 GB.");
  }
  selectedUploadFile = f;
  $("dz-label").innerHTML = ico("check", "ico ico-sm") + " " + esc(f.name);
  $("dz-sub").textContent = (f.size / (1024 * 1024)).toFixed(1) + " MB — siap dianalisis";
  $("dropzone").classList.add("has-file");
}

$("dropzone").onclick = () => $("up-file").click();
$("up-file").onchange = () => setUploadFile($("up-file").files[0]);
$("dropzone").ondragover = e => { e.preventDefault(); $("dropzone").classList.add("drag"); };
$("dropzone").ondragleave = () => $("dropzone").classList.remove("drag");
$("dropzone").ondrop = e => {
  e.preventDefault();
  $("dropzone").classList.remove("drag");
  setUploadFile(e.dataTransfer.files[0]);
};

function uploadWithProgress(fd, barEl, msgEl) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/upload");
    xhr.upload.onprogress = e => {
      if (e.lengthComputable) {
        const pct = Math.round((e.loaded / e.total) * 100);
        if (barEl) barEl.style.width = Math.min(95, Math.round(pct * 0.4)) + "%";
        if (msgEl) msgEl.textContent = "Mengupload video... " + pct + "%";
      }
    };
    xhr.onload = () => {
      let j = {};
      try { j = JSON.parse(xhr.responseText || "{}"); } catch {}
      if (xhr.status >= 200 && xhr.status < 300) resolve(j);
      else reject(new Error(apiErrorMessage(j, xhr.status)));
    };
    xhr.onerror = () => reject(new Error("Upload gagal (koneksi terputus)."));
    xhr.send(fd);
  });
}

$("btn-upload").onclick = async () => {
  hide($("analyze-error"));
  if (!selectedUploadFile) return showErr($("analyze-error"), "Pilih file video MP4 atau MOV dulu ya.");
  if (!$("up-consent").checked) return showErr($("analyze-error"), "Centang izin pemrosesan video dulu ya.");
  $("btn-upload").disabled = true;
  $("analyze-progress").classList.remove("hidden");
  $("analyze-bar").style.width = "4%";
  $("analyze-msg").textContent = "Mengupload video...";
  try {
    const fd = new FormData();
    fd.append("file", selectedUploadFile);
    const subFile = $("up-sub").files[0];
    if (subFile) fd.append("subtitle", subFile);
    fd.append("consent", "true");
    const { job_id } = await uploadWithProgress(fd, $("analyze-bar"), $("analyze-msg"));
    state.lastJobId = job_id;
    const res = await pollJob(job_id, $("analyze-bar"), $("analyze-msg"), {
      stageEl: $("analyze-stage"), pctEl: $("analyze-pct"),
    });
    openProject(res.project_id, res);
  } catch (e) {
    showErr($("analyze-error"), e.message);
  } finally {
    $("btn-upload").disabled = false;
  }
};

/* ---------- home: info -> analyze ---------- */
$("btn-fetch").onclick = async () => {
  const url = $("url").value.trim();
  hide($("url-error")); hide($("analyze-error"));
  if (!url) return showErr($("url-error"), "Tempel link YouTube dulu ya.");
  $("btn-fetch").disabled = true;
  try {
    const { info } = await api("POST", "/api/info", { url });
    state.info = info;
    const thumb = thumbUrl(info);
    $("video-card").innerHTML =
      (thumb ? '<img src="' + esc(thumb) + '" alt="thumbnail" onerror="this.style.display=\'none\'">' : "") +
      '<div><div class="t">' + esc(info.title) + "</div>" +
      '<div class="muted small">' + esc(info.uploader || "") + " · " + fmt(info.duration) + "</div></div>";
    $("video-card").classList.remove("hidden");
    $("consent-wrap").classList.remove("hidden");
    $("btn-analyze").classList.remove("hidden");
    $("btn-fetch").classList.add("hidden");
  } catch (e) {
    showErr($("url-error"), e.message);
  } finally {
    $("btn-fetch").disabled = false;
  }
};

$("btn-analyze").onclick = async () => {
  hide($("analyze-error"));
  if (!$("consent").checked) {
    return showErr($("analyze-error"), "Centang izin pemrosesan video dulu ya.");
  }
  const url = $("url").value.trim();
  $("btn-analyze").disabled = true;
  $("analyze-progress").classList.remove("hidden");
  try {
    const { job_id } = await api("POST", "/api/analyze", { url });
    state.lastJobId = job_id;
    const res = await pollJob(job_id, $("analyze-bar"), $("analyze-msg"), {
      stageEl: $("analyze-stage"), pctEl: $("analyze-pct"),
    });
    openProject(res.project_id, res);
  } catch (e) {
    showErr($("analyze-error"), e.message);
  } finally {
    $("btn-analyze").disabled = false;
  }
};

function resetHomeForm() {
  $("video-card").classList.add("hidden");
  $("consent-wrap").classList.add("hidden");
  $("btn-analyze").classList.add("hidden");
  $("btn-fetch").classList.remove("hidden");
  $("analyze-progress").classList.add("hidden");
  $("consent").checked = false;
}
$("url").addEventListener("input", resetHomeForm);

/* ---------- projects ---------- */
async function loadProjects() {
  const box = $("projects");
  try {
    const { projects } = await api("GET", "/api/projects");
    if (!projects.length) {
      box.innerHTML = '<p class="muted">Belum ada project. Analisis video pertamamu atau coba Mode Demo di atas.</p>';
      return;
    }
    box.innerHTML = "";
    projects.forEach(p => {
      const el = document.createElement("div");
      el.className = "asset-card";
      const thumb = thumbUrl(p);
      const date = new Date(p.created_at * 1000).toLocaleDateString("id-ID", { day: "numeric", month: "short" });
      const thumbInner = thumb
        ? '<img src="' + esc(thumb) + '" alt="" loading="lazy" onerror="this.style.display=\'none\'">'
        : '<div class="asset-thumb-fallback">' + ico("film", "ico ico-lg") + "</div>";
      const isComp = p.project_type === "compilation" || p.transcript_source === "compilation";
      const isAlb = p.project_type === "album" || p.transcript_source === "album";
      const isFact = p.project_type === "fact_video" || p.transcript_source === "fact_video";
      const typeLbl = isComp ? "Kompilasi" : (isAlb ? "Album" : (isFact ? "Video Fakta" : "Clip"));
      const typeCls = isComp ? "t-comp" : (isAlb ? "t-alb" : (isFact ? "t-fact" : "t-clip"));
      const metaLbl = isComp ? "Kompilasi · " + date : (isAlb ? "Album · " + date : (isFact ? "Video Fakta · " + date : p.n_clips + " clip · " + date));
      const openLbl = (isComp || isAlb || isFact) ? ico("film", "ico ico-sm") + " Lihat Hasil" : ico("scissors", "ico ico-sm") + " Buka di Studio";
      el.innerHTML =
        '<div class="asset-thumb">' +
          thumbInner +
          '<span class="asset-type-badge ' + typeCls + '">' + typeLbl + "</span>" +
          '<span class="asset-dur">' + fmt(p.duration) + "</span>" +
        "</div>" +
        '<div class="asset-body">' +
          '<div class="asset-title">' + esc(p.title) + "</div>" +
          '<div class="asset-meta">' +
            '<span class="mono-meta">' + metaLbl + "</span>" +
            '<span class="badge ' + esc(p.status) + '">' + esc(p.status) + "</span>" +
          "</div>" +
        "</div>" +
        '<div class="asset-foot">' +
          '<span class="asset-open-lbl">' + openLbl + "</span>" +
          '<button class="ghost sm del-btn" title="Hapus project">' + ico("trash", "ico ico-sm") + "</button>" +
        "</div>";
      el.querySelector(".del-btn").onclick = async e => {
        e.stopPropagation();
        if (!confirm("Hapus project ini dari riwayat?")) return;
        try { await api("DELETE", "/api/projects/" + p.id); loadProjects(); }
        catch (err) { alert("Gagal menghapus: " + err.message); }
      };
      el.onclick = () => isComp ? openCompilationProject(p.id) : (isAlb ? openAlbumProject(p.id) : (isFact ? openFactProject(p.id) : openProject(p.id, null)));
      box.appendChild(el);
    });
  } catch (e) {
    box.innerHTML = '<p class="error">' + ico("alert", "ico ico-sm") + " Gagal memuat project.</p>";
  }
}

/* ---------- project view ---------- */
function resolveDuration(data) {
  let dur = Number(data && data.info && data.info.duration) || 0;
  if (dur <= 0 && data && data.info && Array.isArray(data.info.heatmap) && data.info.heatmap.length) {
    dur = Math.max(...data.info.heatmap.map(h => Number(h.end_time) || 0));
  }
  if (dur <= 0 && data && Array.isArray(data.clips) && data.clips.length) {
    dur = Math.max(...data.clips.map(c => Number(c.end) || 0));
  }
  return Math.max(dur, 0);
}

async function openProject(pid, preloaded) {
  showView("project");
  state.catFilter = "all";
  let data = preloaded;
  if (!data) {
    $("clips").innerHTML = '<p class="muted">Memuat project...</p>';
    try { data = await api("GET", "/api/projects/" + pid); }
    catch (e) { $("clips").innerHTML = '<p class="error">' + ico("alert", "ico ico-sm") + " " + esc(e.message) + "</p>"; return; }
  }
  state.projectId = data.project_id;
  state.info = data.info || {};
  const dur = resolveDuration(data);
  if (dur > 0) state.info.duration = dur;
  state.clips = data.clips || [];
  state.renders = data.renders || [];
  hide($("top3-panel"));
  hide($("top3-error"));

  const info = state.info;
  const tNote = data.transcript_note || (info && info.transcript_note) || "";
  $("project-info").innerHTML =
    '<div class="t">' + esc(info.title || "Video") + "</div>" +
    '<div class="muted small">' + esc(info.uploader || "") +
    (dur > 0 ? " · " + fmt(dur) : "") +
    " · transkrip: " + esc(data.transcript_source || "-") +
    " · mode: " + esc(data.ai_mode || "lite") + (data.ai_note ? " (cadangan)" : "") + "</div>" +
    // EVAL-10 #6: Gemini gagal -> klip dinilai LITE; wajib terlihat, bukan diam-diam
    (data.ai_note
      ? '<div class="small ai-fallback-note" role="status" style="color:#FCD34D;margin-top:3px">' +
        ico("alert", "ico ico-sm") + " " + esc(data.ai_note) + "</div>"
      : "") +
    (data.transcript_source === "audio+heatmap"
      ? '<div class="muted small" style="color:#FCD34D;margin-top:3px">' +
        esc(tNote || "Transkrip kosong (audio+heatmap) — subtitle karaoke tidak tersedia tanpa caption/Whisper.") + "</div>"
      : "");

  $("clip-count").textContent = state.clips.length + " potongan menarik ditemukan (urut skor tertinggi):";
  initPreviewAndTrimmer(data);
  renderHistory(state.renders);

  // filter kategori
  const cats = ["all", ...new Set(state.clips.map(c => c.category).filter(Boolean))];
  const cf = $("cat-filter");
  cf.innerHTML = "";
  cats.forEach(cat => {
    const b = document.createElement("button");
    b.className = "pill" + (state.catFilter === cat ? " selected" : "");
    b.dataset.v = cat;
    b.innerHTML = cat === "all"
      ? "Semua"
      : (ico(CAT_ICON[cat] || "book", "ico ico-sm") + " " + esc(cat));
    b.onclick = () => { state.catFilter = cat; renderClips(); };
    cf.appendChild(b);
  });
  renderClips();
}

function renderHistory(renders) {
  const box = $("render-history");
  if (!box) return;
  if (!renders || !renders.length) {
    box.innerHTML = '<p class="muted small">Belum ada clip yang dirender untuk project ini.</p>';
    return;
  }
  box.innerHTML = "";
  renders.forEach(r => {
    const el = document.createElement("div");
    el.className = "project render-row";
    const fileUrl = "/api/download/" + encodeURIComponent(r.file || "");
    el.innerHTML =
      '<div style="min-width:0;flex:1"><div class="t">' + esc(r.title || r.file) + "</div>" +
      '<div class="muted small">' + fmt(r.start) + " → " + fmt(r.end) + " · " + esc(r.format || "9:16") + "</div>" +
      '<span class="badge completed">' + esc(r.status || "completed") + "</span></div>" +
      '<div class="row"><a class="primary sm btn" href="' + fileUrl + '" download>' + ico("download", "ico ico-sm") + " MP4</a>" +
      '<button class="ghost sm del-btn" title="Hapus render">' + ico("trash", "ico ico-sm") + "</button></div>";
    el.querySelector(".del-btn").onclick = async () => {
      if (!confirm("Hapus file render ini?")) return;
      try {
        await api("DELETE", "/api/renders/" + r.id);
        const fresh = await api("GET", "/api/projects/" + state.projectId);
        state.renders = fresh.renders || [];
        renderHistory(state.renders);
      } catch (err) { alert("Gagal menghapus render: " + err.message); }
    };
    box.appendChild(el);
  });
}

function renderTop3Items(items) {
  const box = $("top3-items");
  if (!box) return;
  box.innerHTML = (items || []).map(it => {
    const st = it.status || "queued";
    const dl = it.file
      ? '<a class="primary sm btn" href="' + esc(it.file) + '" download>' + ico("download", "ico ico-sm") + " MP4</a>" +
        (it.srt ? '<a class="ghost sm btn" href="' + esc(it.srt) + '" download>.srt</a>' : "")
      : '<span class="stage-badge stage-' + esc(st) + '">' + esc(st) + "</span>";
    return '<div class="top3-item"><div><b>#' + it.rank + " · " + it.score + "</b> " + esc(it.title || "") +
      '<div class="muted small">' + fmt(it.start) + " → " + fmt(it.end) +
      (it.error ? ' · <span class="error">' + esc(it.error) + "</span>" : "") +
      "</div></div><div class='row'>" + dl + "</div></div>";
  }).join("");
}

$("btn-render-top3").onclick = async () => {
  if (!state.projectId) return;
  hide($("top3-error"));
  $("btn-render-top3").disabled = true;
  $("top3-panel").classList.remove("hidden");
  $("top3-items").innerHTML = "";
  try {
    const s = await api("GET", "/api/settings").catch(() => ({ settings: {} }));
    const st = (s && s.settings) || {};
    const { job_id } = await api("POST", "/api/jobs/" + state.projectId + "/render-top3", {
      format: st.format || "9:16",
      video_quality: st.video_quality || "1080p",
      subtitle_enabled: st.subtitle_enabled !== false,
      subtitle_style: st.subtitle_style || "pill",
      subtitle_size: st.subtitle_size || "M",
      subtitle_position: st.subtitle_position || "bottom",
      subtitle_offset_ms: Number(st.subtitle_offset_ms || 0),
      highlight_color: st.highlight_color || "blue",
      social_preset: st.social_preset || "tiktok",
      smart_crop: st.smart_crop !== false,
      silence_cut: !!st.silence_cut,
      music: !!st.music,
    });
    const res = await pollJob(job_id, $("top3-bar"), $("top3-msg"), {
      stageEl: $("top3-stage"), pctEl: $("top3-pct"),
      onUpdate: j => { if (j.items && j.items.length) renderTop3Items(j.items); },
    });
    if (res && res.items) renderTop3Items(res.items);
    if (res && res.renders) {
      state.renders = res.renders;
      renderHistory(state.renders);
    }
  } catch (e) {
    showErr($("top3-error"), e.message);
  } finally {
    $("btn-render-top3").disabled = false;
  }
};

/* ---------- Interactive Video Preview Player + Dual-Handle White Trimmer ---------- */

function stopPlayheadLoop() {
  if (_playheadTimer) {
    clearInterval(_playheadTimer);
    _playheadTimer = null;
  }
}

function stopPreviewPlayer() {
  stopPlayheadLoop();
  state.trim.previewPlaying = false;
  const v = $("preview-video");
  if (v && !v.paused) { try { v.pause(); } catch {} }
  if (_projYtPlayer && _projYtReady) {
    try { _projYtPlayer.pauseVideo(); } catch {}
  }
}

function getPreviewTime() {
  if (state.trim.isLocal) {
    const v = $("preview-video");
    return v ? (Number(v.currentTime) || 0) : state.trim.start;
  }
  if (_projYtPlayer && _projYtReady && typeof _projYtPlayer.getCurrentTime === "function") {
    try { return Number(_projYtPlayer.getCurrentTime()) || 0; } catch {}
  }
  return state.trim.start;
}

function seekPreviewPlayer(sec, autoplay = false) {
  const tr = state.trim;
  const target = Math.max(0, Math.min(tr.dur || sec, Number(sec) || 0));
  updatePlayheadUI(target);

  if (tr.isLocal) {
    const v = $("preview-video");
    if (!v) return;
    try { v.currentTime = target; } catch {}
    if (autoplay) v.play().catch(() => {});
    return;
  }
  if (tr.ytId) {
    if (_projYtPlayer && _projYtReady && typeof _projYtPlayer.seekTo === "function") {
      try {
        _projYtPlayer.seekTo(target, true);
        if (autoplay) _projYtPlayer.playVideo();
      } catch {}
    } else {
      // fallback iframe bila YouTube API belum siap
      const host = $("preview-yt-host");
      if (host && host.tagName === "IFRAME") {
        host.src = "https://www.youtube.com/embed/" + encodeURIComponent(tr.ytId) +
          "?rel=0&modestbranding=1&start=" + Math.floor(target) +
          (autoplay ? "&autoplay=1" : "");
      }
    }
  }
}

function playSelectedRange(autoplay = true) {
  state.trim.previewPlaying = autoplay;
  seekPreviewPlayer(state.trim.start, autoplay);
  startPlayheadLoop();
}

function updatePlayheadUI(curSec) {
  const ph = document.getElementById("trim-playhead");
  if (!ph) return;
  const tr = state.trim;
  const vMin = tr.viewMin, vMax = Math.max(vMin + 1, tr.viewMax);
  if (curSec < vMin || curSec > vMax) {
    ph.classList.add("hidden");
    return;
  }
  ph.classList.remove("hidden");
  ph.style.left = (((curSec - vMin) / (vMax - vMin)) * 100) + "%";
}

function startPlayheadLoop() {
  stopPlayheadLoop();
  _playheadTimer = setInterval(() => {
    const tr = state.trim;
    let cur = null;
    let playing = false;
    if (tr.isLocal) {
      const v = $("preview-video");
      if (v) {
        cur = Number(v.currentTime) || 0;
        playing = !v.paused && !v.ended;
      }
    } else if (_projYtPlayer && _projYtReady && typeof _projYtPlayer.getCurrentTime === "function") {
      try {
        cur = Number(_projYtPlayer.getCurrentTime()) || 0;
        const st = _projYtPlayer.getPlayerState ? _projYtPlayer.getPlayerState() : -1;
        playing = (st === 1);
      } catch {}
    }
    if (cur != null) {
      updatePlayheadUI(cur);
      if (playing && tr.previewPlaying && cur >= tr.end) {
        if (tr.loop) {
          seekPreviewPlayer(tr.start, true);
        } else {
          tr.previewPlaying = false;
          if (tr.isLocal) {
            const v = $("preview-video");
            if (v) { try { v.pause(); } catch {} }
          } else if (_projYtPlayer && _projYtReady) {
            try { _projYtPlayer.pauseVideo(); } catch {}
          }
        }
      }
    }
  }, 120);
}

async function mountProjectYouTubePlayer(vid, startSec) {
  const wrap = $("preview-yt-wrap");
  if (!wrap) return;
  wrap.classList.remove("hidden");

  const ok = await ensureYouTubeAPI();
  if (!ok || !window.YT || !window.YT.Player) {
    wrap.innerHTML = '<iframe id="preview-yt-host" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen src="https://www.youtube.com/embed/' +
      encodeURIComponent(vid) + "?rel=0&modestbranding=1&start=" + Math.floor(startSec) + '"></iframe>';
    _projYtPlayer = null;
    _projYtReady = false;
    return;
  }

  if (_projYtPlayer && _projYtReady && _projYtVideoId === vid && typeof _projYtPlayer.seekTo === "function") {
    try { _projYtPlayer.seekTo(startSec, true); } catch {}
    return;
  }
  if (_projYtPlayer) {
    try { _projYtPlayer.destroy(); } catch {}
    _projYtPlayer = null;
    _projYtReady = false;
  }
  wrap.innerHTML = '<div id="preview-yt-host"></div>';
  _projYtVideoId = vid;
  _projYtPlayer = new window.YT.Player("preview-yt-host", {
    videoId: vid,
    playerVars: {
      rel: 0,
      modestbranding: 1,
      playsinline: 1,
      start: Math.floor(startSec),
    },
    events: {
      onReady: e => {
        _projYtReady = true;
        try {
          const ytDur = Number(e.target.getDuration()) || 0;
          if (ytDur > 0 && state.trim.dur <= 1) {
            state.trim.dur = ytDur;
            if (state.info) state.info.duration = ytDur;
            renderHeatmap(state.trim.data);
          }
        } catch {}
        startPlayheadLoop();
      },
      onStateChange: e => {
        if (e.data === 1) startPlayheadLoop();
      },
    },
  });
}

function initPreviewAndTrimmer(data) {
  const info = data.info || {};
  const dur = Math.max(1, resolveDuration(data));
  const vid = String(info.id || "");
  const isLocal = vid.startsWith("up_") || vid.startsWith("tt_") || vid.startsWith("ig_") ||
    info.source === "upload" || info.source === "demo" ||
    String(info.url || "").startsWith("upload://");
  const c0 = (data.clips && data.clips[0]) || null;
  const defStart = c0 ? Math.max(0, Number(c0.start) || 0) : 0;
  const defEnd = c0
    ? Math.min(dur, Math.max(defStart + 5, Number(c0.end) || (defStart + 40)))
    : Math.min(dur, 40);

  state.trim = {
    start: defStart, end: defEnd, dur,
    viewMin: 0, viewMax: dur, zoomed: false,
    loop: false, previewPlaying: false,
    isLocal, ytId: isLocal ? "" : vid, data,
  };

  $("btn-prev-loop").classList.remove("active-toggle");
  $("btn-trim-zoom").classList.remove("active-toggle");
  $("btn-trim-zoom").innerHTML = ico("zoomIn", "ico ico-sm") + " Zoom";

  const wrap = $("preview-wrap");
  const vEl = $("preview-video");
  const ytWrap = $("preview-yt-wrap");
  if (wrap) wrap.classList.remove("hidden");

  if (isLocal) {
    ytWrap.classList.add("hidden");
    if (_projYtPlayer) { try { _projYtPlayer.pauseVideo(); } catch {} }
    vEl.classList.remove("hidden");
    vEl.src = "/api/projects/" + state.projectId + "/media";
    vEl.onloadedmetadata = () => {
      if (vEl.duration && isFinite(vEl.duration) && vEl.duration > 0) {
        state.trim.dur = vEl.duration;
        if (state.info) state.info.duration = vEl.duration;
        renderHeatmap(state.trim.data);
      }
      try { vEl.currentTime = state.trim.start; } catch {}
      updatePlayheadUI(state.trim.start);
    };
    vEl.onplay = () => startPlayheadLoop();
    vEl.ontimeupdate = () => updatePlayheadUI(vEl.currentTime || 0);
  } else if (vid) {
    vEl.classList.add("hidden");
    vEl.removeAttribute("src");
    mountProjectYouTubePlayer(vid, defStart);
  } else if (wrap) {
    wrap.classList.add("hidden");
  }

  syncTrimInputs();
  renderHeatmap(data);
}

function updateTrimWindow() {
  const tr = state.trim;
  const dur = Math.max(1, tr.dur || 0);
  if (!tr.zoomed || dur <= 240) {
    tr.viewMin = 0;
    tr.viewMax = dur;
  } else {
    const selSpan = Math.max(60, tr.end - tr.start);
    const half = Math.max(180, selSpan * 0.65);
    const mid = (tr.start + tr.end) / 2;
    let lo = Math.max(0, mid - half);
    let hi = Math.min(dur, lo + half * 2);
    lo = Math.max(0, hi - half * 2);
    tr.viewMin = lo;
    tr.viewMax = hi;
  }
}

function syncTrimInputs(fromInput = false) {
  const tr = state.trim;
  if (!fromInput) {
    $("man-start").value = fmt(Math.round(tr.start));
    $("man-end").value = fmt(Math.round(tr.end));
  }
  const d = Math.max(0, Math.round(tr.end - tr.start));
  const dTxt = fmtDur(d);
  const badge = $("trim-dur-badge");
  if (badge) badge.textContent = dTxt;
  const rlbl = $("trim-range-lbl");
  if (rlbl) rlbl.textContent = fmt(tr.start) + " -> " + fmt(tr.end) + " (" + dTxt + ")";
}

function setTrimRange(newStart, newEnd, shouldRender = true, fromInput = false) {
  const tr = state.trim;
  const dur = Math.max(1, tr.dur || 1);
  let s = Math.max(0, Math.min(dur - 1, Number(newStart) || 0));
  let e = Math.max(s + 1, Math.min(dur, Number(newEnd) || Math.min(dur, s + 40)));
  if (e - s < 1) s = Math.max(0, e - 1);
  tr.start = s;
  tr.end = e;
  syncTrimInputs(fromInput);
  if (shouldRender && tr.data) renderHeatmap(tr.data);
}

/* ---------- Reusable 2-White-Handle Timeline Trimmer ---------- */
function mountTimelineTrimmer(cfg) {
  const {
    wrapEl, minLblEl, maxLblEl, playheadId, data, dur, viewMin, viewMax,
    headerHtml, getRange, onDrag, onRelease, onClickSeek, onPlayheadSeek,
  } = cfg;
  if (!wrapEl || !dur) return null;
  wrapEl.innerHTML = "";
  const hm = (data && data.info && data.info.heatmap) || [];
  const vMin = viewMin, vMax = Math.max(vMin + 1, viewMax), vSpan = vMax - vMin;

  if (minLblEl) minLblEl.textContent = fmt(vMin);
  if (maxLblEl) maxLblEl.textContent = fmt(vMax);

  const label = document.createElement("div");
  label.className = "trim-header";
  label.innerHTML = headerHtml;

  const bar = document.createElement("div");
  bar.className = "heatmap";

  const visibleHm = hm.filter(p => (p.end_time || 0) >= vMin && (p.start_time || 0) <= vMax);
  if (visibleHm.length) {
    visibleHm.forEach(p => {
      const v = Math.max(0, Math.min(1, p.value || 0));
      const b = document.createElement("div");
      b.className = "hcell" + (v >= 0.6 ? " hot" : v >= 0.35 ? " warm" : "");
      b.style.height = Math.round(10 + v * 42) + "px";
      bar.appendChild(b);
    });
  } else {
    for (let k = 0; k < 64; k++) {
      const b = document.createElement("div");
      b.className = "hcell";
      b.style.height = (12 + ((k * 11) % 18)) + "px";
      bar.appendChild(b);
    }
  }

  ((data && data.clips) || []).forEach(c => {
    if (c.start < vMin || c.start > vMax) return;
    const m = document.createElement("div");
    m.className = "hmark";
    m.style.left = (100 * (c.start - vMin) / vSpan) + "%";
    bar.appendChild(m);
  });

  const dimL = document.createElement("div");
  dimL.className = "trim-dim-l";
  const dimR = document.createElement("div");
  dimR.className = "trim-dim-r";
  const sel = document.createElement("div");
  sel.className = "trim-sel";
  const playhead = document.createElement("div");
  playhead.id = playheadId;
  playhead.className = "trim-playhead" + (onPlayheadSeek ? " interactive" : "");
  if (onPlayheadSeek) {
    playhead.title = "Geser garis biru untuk preview di posisi mana saja";
    playhead.innerHTML = '<span class="ph-line"></span><span class="ph-head"></span><span class="ph-tip">0:00</span>';
  }

  const hLeft = document.createElement("div");
  hLeft.className = "trim-handle";
  hLeft.title = "Geser garis kiri untuk ubah waktu Mulai";
  hLeft.innerHTML = '<span class="trim-line"></span><span class="trim-grip"></span><span class="trim-tip"></span>';
  const tipL = hLeft.querySelector(".trim-tip");

  const hRight = document.createElement("div");
  hRight.className = "trim-handle";
  hRight.title = "Geser garis kanan untuk ubah waktu Selesai";
  hRight.innerHTML = '<span class="trim-line"></span><span class="trim-grip"></span><span class="trim-tip"></span>';
  const tipR = hRight.querySelector(".trim-tip");

  const pctOf = t => Math.max(0, Math.min(100, ((t - vMin) / vSpan) * 100));

  function positionHandles(fromInput = false) {
    const r = getRange();
    const lp = pctOf(r.start);
    const rp = pctOf(r.end);
    dimL.style.width = lp + "%";
    dimR.style.width = Math.max(0, 100 - rp) + "%";
    sel.style.left = lp + "%";
    sel.style.width = Math.max(0.4, rp - lp) + "%";
    hLeft.style.left = lp + "%";
    hRight.style.left = rp + "%";
    tipL.textContent = fmt(Math.round(r.start));
    tipR.textContent = fmt(Math.round(r.end));
    const gap = rp - lp;
    const tight = gap < 14;
    const veryTight = gap < 7;
    tipL.classList.toggle("shift-l", tight);
    tipR.classList.toggle("shift-r", tight);
    tipR.classList.toggle("shift-up", veryTight);
    onDrag(r.start, r.end, fromInput);
  }
  positionHandles(false);

  function clientXToTime(clientX) {
    const rect = bar.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (clientX - rect.left) / Math.max(1, rect.width)));
    return vMin + ratio * vSpan;
  }

  function startDrag(mode, e) {
    e.preventDefault();
    e.stopPropagation();
    const startX = e.clientX;
    const orig = getRange();
    const origS = orig.start, origE = orig.end, origLen = origE - origS;
    if (mode === "left") hLeft.classList.add("dragging");
    if (mode === "right") hRight.classList.add("dragging");

    const onMove = ev => {
      const cur = getRange();
      let ns = cur.start, ne = cur.end;
      const t = clientXToTime(ev.clientX);
      if (mode === "left") {
        ns = Math.max(0, Math.min(cur.end - 1, t));
      } else if (mode === "right") {
        ne = Math.min(dur, Math.max(cur.start + 1, t));
      } else if (mode === "move") {
        const rect = bar.getBoundingClientRect();
        const dt = ((ev.clientX - startX) / Math.max(1, rect.width)) * vSpan;
        ns = Math.max(0, Math.min(dur - origLen, origS + dt));
        ne = ns + origLen;
      }
      onDrag(ns, ne, false);
      positionHandles(false);
    };
    const onUp = () => {
      hLeft.classList.remove("dragging");
      hRight.classList.remove("dragging");
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      const cur = getRange();
      if (onRelease) onRelease(cur.start, cur.end, mode);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  }

  hLeft.addEventListener("pointerdown", e => startDrag("left", e));
  hRight.addEventListener("pointerdown", e => startDrag("right", e));
  sel.addEventListener("pointerdown", e => startDrag("move", e));

  if (onPlayheadSeek) {
    playhead.addEventListener("pointerdown", e => {
      e.preventDefault();
      e.stopPropagation();
      playhead.classList.add("dragging");
      state.ed.draggingPlayhead = true;
      const movePh = ev => {
        const t = clientXToTime(ev.clientX);
        onPlayheadSeek(t, true);
      };
      const upPh = ev => {
        playhead.classList.remove("dragging");
        state.ed.draggingPlayhead = false;
        window.removeEventListener("pointermove", movePh);
        window.removeEventListener("pointerup", upPh);
        onPlayheadSeek(clientXToTime(ev.clientX), false);
      };
      window.addEventListener("pointermove", movePh);
      window.addEventListener("pointerup", upPh);
    });
  }

  bar.addEventListener("pointerdown", e => {
    if (e.target.closest(".trim-handle") || e.target.closest(".trim-playhead") || e.target === sel) return;
    const t = clientXToTime(e.clientX);
    if (onPlayheadSeek) {
      onPlayheadSeek(t, false);
      return;
    }
    const cur = getRange();
    const keepDur = Math.max(1, cur.end - cur.start || 40);
    const ns = Math.max(0, Math.min(dur - 1, t));
    const ne = Math.min(dur, ns + keepDur);
    onDrag(ns, ne, false);
    positionHandles(false);
    if (onClickSeek) onClickSeek(ns);
  });

  bar.appendChild(dimL);
  bar.appendChild(dimR);
  bar.appendChild(sel);
  bar.appendChild(playhead);
  bar.appendChild(hLeft);
  bar.appendChild(hRight);
  wrapEl.appendChild(label);
  wrapEl.appendChild(bar);
  return { positionHandles, vMin, vMax };
}

function renderHeatmap(data) {
  const dur = Math.max(1, resolveDuration(data) || state.trim.dur || 0);
  state.trim.dur = dur;
  updateTrimWindow();
  const tr = state.trim;
  const hm = (data && data.info && data.info.heatmap) || [];
  mountTimelineTrimmer({
    wrapEl: $("heatmap-wrap"),
    minLblEl: $("trim-min-lbl"),
    maxLblEl: $("trim-max-lbl"),
    playheadId: "trim-playhead",
    data, dur,
    viewMin: tr.viewMin, viewMax: tr.viewMax,
    headerHtml: hm.length
      ? ico("flame", "ico ico-sm") + " <span><b>Timeline &amp; Heatmap</b> — geser <b>2 garis putih</b> atau klik timeline untuk memilih durasi klip</span>"
      : ico("film", "ico ico-sm") + " <span><b>Timeline Video</b> — geser <b>2 garis putih</b> atau klik timeline untuk memilih durasi klip</span>",
    getRange: () => ({ start: tr.start, end: tr.end }),
    onDrag: (ns, ne, fromInput) => {
      tr.start = ns; tr.end = ne;
      syncTrimInputs(fromInput);
    },
    onRelease: (ns, ne, mode) => {
      seekPreviewPlayer(mode === "right" ? Math.max(ns, ne - 2) : ns, false);
    },
    onClickSeek: ns => {
      hide($("man-error"));
      seekPreviewPlayer(ns, false);
    },
  });
  updatePlayheadUI(getPreviewTime());
}

$("btn-prev-play").onclick = () => playSelectedRange(true);
$("btn-prev-loop").onclick = () => {
  state.trim.loop = !state.trim.loop;
  $("btn-prev-loop").classList.toggle("active-toggle", state.trim.loop);
};
$("btn-prev-set-start").onclick = () => {
  const t = getPreviewTime();
  const ne = Math.min(state.trim.dur, Math.max(t + 1, state.trim.end > t + 1 ? state.trim.end : t + 40));
  setTrimRange(t, ne, true);
};
$("btn-prev-set-end").onclick = () => {
  const t = getPreviewTime();
  const ns = Math.max(0, t - state.trim.start >= 1 ? state.trim.start : t - 30);
  setTrimRange(ns, Math.max(ns + 1, t), true);
};
$("btn-trim-zoom").onclick = () => {
  state.trim.zoomed = !state.trim.zoomed;
  $("btn-trim-zoom").classList.toggle("active-toggle", state.trim.zoomed);
  $("btn-trim-zoom").innerHTML = state.trim.zoomed
    ? (ico("zoomOut", "ico ico-sm") + " Penuh")
    : (ico("zoomIn", "ico ico-sm") + " Zoom");
  if (state.trim.data) renderHeatmap(state.trim.data);
};

// Sinkronisasi 2 arah real-time: ketik manual di Mulai / Selesai -> 2 garis putih langsung berpindah
function onManualTimeTyped(shouldSeek = false) {
  const s = parseTime($("man-start").value);
  const e = parseTime($("man-end").value);
  const dur = state.trim.dur || e;
  if (!isNaN(s) && !isNaN(e) && e - s >= 1 && s >= 0 && e <= dur) {
    state.trim.start = s;
    state.trim.end = e;
    if (state.trim.data) {
      renderHeatmap(state.trim.data);
      syncTrimInputs(true);
    }
    if (shouldSeek) seekPreviewPlayer(s, false);
  }
}
$("man-start").addEventListener("input", () => onManualTimeTyped(false));
$("man-end").addEventListener("input", () => onManualTimeTyped(false));
$("man-start").addEventListener("change", () => onManualTimeTyped(true));
$("man-end").addEventListener("change", () => onManualTimeTyped(true));

/* ---------- Clip cards ---------- */
function renderClips() {
  const box = $("clips");
  box.innerHTML = "";
  document.querySelectorAll("#cat-filter .pill").forEach(b => {
    b.classList.toggle("selected", b.dataset.v === state.catFilter);
  });
  state.clips.forEach((c, i) => {
    if (state.catFilter !== "all" && c.category !== state.catFilter) return;
    const el = document.createElement("div");
    el.className = "clip";
    const catIcon = ico(CAT_ICON[c.category] || "book", "ico ico-sm");
    const bd = c.score_breakdown;
    const mkBar = (lbl, val, cls) => {
      const v = Math.max(0, Math.min(100, Math.round(val || 0)));
      return '<div class="bd-item">' +
        '<div class="bd-top"><span>' + lbl + '</span><span class="bd-val">' + v + "</span></div>" +
        '<div class="bd-track"><div class="bd-fill ' + cls + '" style="width:' + v + '%"></div></div>' +
        "</div>";
    };
    const bdHtml = bd
      ? '<div class="bd-grid">' +
          mkBar("AI 40%", bd.llm, "f-ai") +
          mkBar("Heat 25%", bd.heatmap, "f-hm") +
          mkBar("Audio 20%", bd.audio_energy, "f-au") +
          mkBar("Hook 15%", bd.hook_first_sentence, "f-hk") +
        "</div>"
      : "";
    const rawReason = c.viral_reason || ((c.reasons && c.reasons[0]) || "");
    const reasonHtml = rawReason
      ? '<div class="viral-reason">' + ico("lightbulb", "ico ico-sm") + "<span>" + esc(stripEmoji(rawReason)) + "</span></div>"
      : "";
    const scNum = Number(c.score) || 0;
    const scCls = scNum >= 75 ? "score-badge" : "score-badge mid";

    el.innerHTML =
      '<div class="head">' +
        '<span class="' + scCls + '">' + ico("star", "ico ico-sm") + " Skor " + scNum + "</span>" +
        '<span class="cat">' + catIcon + " " + esc(c.category || "") + "</span>" +
        '<span class="time">' + fmt(c.start) + " -> " + fmt(c.end) + " · " + Math.round(c.duration) + " dtk</span>" +
      "</div>" +
      bdHtml +
      '<div class="hook">"' + esc(stripEmoji(c.hook)) + '"</div>' +
      reasonHtml +
      '<div class="actions">' +
        '<button class="ghost sm" data-act="play">' + ico("play", "ico ico-sm") + " Preview</button>" +
        '<button class="ghost sm" data-act="preview">' + ico("eye", "ico ico-sm") + " Transkrip</button>" +
        '<button class="primary sm" data-act="use">' + ico("scissors", "ico ico-sm") + " Edit &amp; Render</button>" +
      "</div>";

    el.querySelector('[data-act="play"]').onclick = () => {
      setTrimRange(c.start, c.end, true);
      playSelectedRange(true);
      if (window.innerWidth < 1024) {
        $("preview-wrap").scrollIntoView({ behavior: "smooth", block: "center" });
      }
    };
    el.querySelector('[data-act="preview"]').onclick = () =>
      openModal("Pratinjau Clip #" + (i + 1),
        "<p class='mono'><b>" + fmt(c.start) + " -> " + fmt(c.end) + "</b></p><p style='margin-top:8px'>" +
        esc(c.text || "Tidak ada teks transkrip pada rentang ini.") + "</p>");
    el.querySelector('[data-act="use"]').onclick = () => openEditor(i);
    box.appendChild(el);
  });
}
$("back-home-1").onclick = goHome;

/* ---------- manual clip ---------- */
function getManualRange() {
  hide($("man-error"));
  const s = parseTime($("man-start").value);
  const e = parseTime($("man-end").value);
  const dur = (state.info && state.info.duration) || state.trim.dur || 0;
  if (isNaN(s) || isNaN(e) || s < 0 || e <= s) {
    showErr($("man-error"), "Format waktu tidak valid. Gunakan MM:SS (mis. 05:20), HH:MM:SS, atau detik.");
    return null;
  }
  if (e - s < 1) {
    showErr($("man-error"), "Durasi klip manual minimal 1 detik.");
    return null;
  }
  if (dur > 0 && s >= dur) {
    showErr($("man-error"), "Waktu mulai melebihi durasi video (" + fmt(dur) + ").");
    return null;
  }
  return { start: s, end: dur > 0 ? Math.min(e, dur) : e };
}

$("btn-man-preview").onclick = async () => {
  const rng = getManualRange();
  if (!rng) return;
  const pv = $("man-preview");
  pv.textContent = "Memuat transkrip...";
  pv.classList.remove("hidden");
  try {
    const { clip } = await api(
      "GET",
      "/api/projects/" + state.projectId + "/excerpt?start=" + rng.start + "&end=" + rng.end
    );
    pv.innerHTML = clip.text
      ? ico("fileText", "ico ico-sm") + ' "' + esc(clip.text) + '"'
      : ico("info", "ico ico-sm") + " Tidak ada teks transkrip pada rentang ini (tetap bisa dirender).";
  } catch (err) {
    pv.classList.add("hidden");
    showErr($("man-error"), err.message);
  }
};

$("btn-man-open").onclick = async () => {
  const rng = getManualRange();
  if (!rng) return;
  $("btn-man-open").disabled = true;
  try {
    const { clip } = await api(
      "GET",
      "/api/projects/" + state.projectId + "/excerpt?start=" + rng.start + "&end=" + rng.end
    );
    openEditor(-1, clip);
  } catch (err) {
    showErr($("man-error"), err.message);
  } finally {
    $("btn-man-open").disabled = false;
  }
};

/* ---------- editor + live visual preview + focused 2-handle trimmer ---------- */
const PREVIEW_HEX = {
  blue: "#0066ff", yellow: "#ffee00", green: "#00ee00", cyan: "#00eeee",
  pink: "#ff80ff", orange: "#ff8000", red: "#ff2244", white: "#ffffff",
};
const LIGHT_HL = new Set(["yellow", "cyan", "white"]);

function fmtTC(sec) {
  sec = Math.max(0, Number(sec) || 0);
  const totalFrames = Math.max(0, Math.round(sec * 30));
  const ff = totalFrames % 30;
  const s = Math.floor(totalFrames / 30) % 60;
  const m = Math.floor(totalFrames / 1800);
  return String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0") + ":" + String(ff).padStart(2, "0");
}

const nle = {
  fps: 30,
  zoomPct: 100,
  ripple: true,
  playheadTl: 0,
  totalDur: 40,
  selected: null, // { track: "video"|"text"|"overlay", id }
  videoSegments: [], // { id, sourceStart, sourceEnd, timelineStart, timelineEnd, label }
  textLayers: [],
  overlays: [],
  transcriptLines: [], // { id, start, end, text }
  _nextId: 1,
};
const nleHistory = { undo: [], redo: [] };
let _edRafId = null;

function pushNleUndo() {
  try {
    const snap = JSON.stringify({
      videoSegments: nle.videoSegments,
      textLayers: nle.textLayers,
      overlays: nle.overlays,
      transcriptLines: nle.transcriptLines,
    });
    nleHistory.undo.push(snap);
    if (nleHistory.undo.length > 25) nleHistory.undo.shift();
    nleHistory.redo = [];
  } catch {}
}

function applyNleSnapshot(snapStr) {
  try {
    const snap = JSON.parse(snapStr);
    nle.videoSegments = snap.videoSegments || [];
    nle.textLayers = snap.textLayers || [];
    nle.overlays = snap.overlays || [];
    nle.transcriptLines = snap.transcriptLines || [];
    recalcVideoTimeline();
    renderEditorTranscript();
    renderNLETimeline();
    syncInspectorSelection();
    buildEditorTimelineState();
  } catch {}
}

function doNleUndo() {
  if (!nleHistory.undo.length) return;
  const cur = JSON.stringify({
    videoSegments: nle.videoSegments,
    textLayers: nle.textLayers,
    overlays: nle.overlays,
    transcriptLines: nle.transcriptLines,
  });
  nleHistory.redo.push(cur);
  applyNleSnapshot(nleHistory.undo.pop());
}

function doNleRedo() {
  if (!nleHistory.redo.length) return;
  const cur = JSON.stringify({
    videoSegments: nle.videoSegments,
    textLayers: nle.textLayers,
    overlays: nle.overlays,
    transcriptLines: nle.transcriptLines,
  });
  nleHistory.undo.push(cur);
  applyNleSnapshot(nleHistory.redo.pop());
}

function initEditorTranscript(clipText, totalDur) {
  const clean = stripEmoji(clipText || "").trim();
  const dur = Math.max(4, Number(totalDur) || 30);
  const words = clean ? clean.split(/\s+/).filter(Boolean) : [];
  const chunks = [];
  if (words.length) {
    const chunkSize = Math.max(4, Math.min(7, Math.ceil(words.length / Math.max(3, Math.min(8, Math.round(dur / 5))))));
    for (let i = 0; i < words.length; i += chunkSize) {
      chunks.push(words.slice(i, i + chunkSize).join(" "));
    }
  } else {
    chunks.push("Momen pembuka yang menarik perhatian");
    chunks.push("Poin inti dari pembicaraan utama");
    chunks.push("Kesimpulan penting yang mudah diingat");
  }
  const step = dur / chunks.length;
  nle.transcriptLines = chunks.map((txt, idx) => ({
    id: nleId("tr"),
    start: Number((idx * step).toFixed(2)),
    end: Number(Math.min(dur, (idx + 1) * step).toFixed(2)),
    text: txt,
  }));
  renderEditorTranscript();
}

function renderEditorTranscript() {
  const list = $("ed-transcript-list");
  if (!list) return;
  list.innerHTML = "";
  const curT = nle.playheadTl || 0;
  nle.transcriptLines.forEach((ln, idx) => {
    const isAct = curT >= ln.start && (curT < ln.end || idx === nle.transcriptLines.length - 1);
    const row = document.createElement("div");
    row.className = "ed-tr-row" + (isAct ? " active" : "");
    row.dataset.trId = ln.id;
    row.innerHTML =
      '<span class="ed-tr-time">' + fmt(ln.start) + "</span>" +
      '<input type="text" class="ed-tr-text" value="' + esc(ln.text) + '">';
    row.onclick = e => {
      if (e.target.tagName !== "INPUT") seekEditorPlayer(ln.start, false);
    };
    const inp = row.querySelector("input");
    inp.onfocus = () => seekEditorPlayer(ln.start, false);
    inp.oninput = () => {
      ln.text = inp.value;
      state.ed.clipText = nle.transcriptLines.map(x => x.text).join(" ");
      renderEditorLivePreview();
      renderNLETimeline();
    };
    list.appendChild(row);
  });
}

function syncActiveTranscriptUI(tlSec) {
  if (!nle.transcriptLines.length) return;
  let activeLine = null;
  nle.transcriptLines.forEach((ln, idx) => {
    const isAct = tlSec >= ln.start && (tlSec < ln.end || idx === nle.transcriptLines.length - 1);
    if (isAct && !activeLine) activeLine = ln;
    const row = document.querySelector('#ed-transcript-list .ed-tr-row[data-tr-id="' + ln.id + '"]');
    if (row) row.classList.toggle("active", isAct);
    const capBlock = document.querySelector('#nle-track-text .nle-clip[data-cap-id="' + ln.id + '"]');
    if (capBlock) capBlock.classList.toggle("cap-active", isAct);
  });
  if (activeLine && activeLine.text !== state.ed.activeSubText) {
    state.ed.activeSubText = activeLine.text;
    renderEditorLivePreview();
  }
}

function renderEditorSmartClips() {
  const box = $("ed-smart-clips");
  const cnt = $("ed-clips-count");
  if (!box) return;
  const list = state.clips || [];
  if (cnt) cnt.textContent = list.length + " highlights";
  box.innerHTML = "";
  const thumb = thumbUrl(state.info);
  if (!list.length) {
    box.innerHTML = '<p class="muted sm">Belum ada klip AI. Gunakan tab Klip Manual.</p>';
    return;
  }
  list.forEach((c, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "ed-sclip-card" + (state.clipIndex === idx ? " active" : "");
    const title = (c.titles && c.titles[0]) || stripEmoji(c.hook || "") || ("Clip #" + (idx + 1));
    const durS = Math.max(1, Math.round(c.duration || (c.end - c.start) || 0));
    const thumbHtml = thumb ? '<img src="' + esc(thumb) + '" alt="" loading="lazy">' : "";
    btn.innerHTML =
      '<div class="ed-sclip-thumb">' + thumbHtml + "</div>" +
      '<div class="ed-sclip-body">' +
        '<div class="ed-sclip-top"><span>' + fmt(c.start) + " - " + fmt(c.end) + "</span><span>" + durS + "s</span></div>" +
        '<div class="ed-sclip-title">' + esc(title) + "</div>" +
        '<div class="ed-sclip-meta">' +
          '<span class="ed-sclip-score">Viral Score ' + (Number(c.score) || 0) + "%</span>" +
          (c.category ? '<span class="ed-sclip-tag">' + esc(c.category) + "</span>" : "") +
        "</div>" +
      "</div>";
    btn.onclick = () => openEditor(idx);
    box.appendChild(btn);
  });
}

function updateStudioHeaderMeta() {
  const fmtVal = state.opts.format || "9:16";
  const resMap = { "9:16": "1080x1920", "1:1": "1080x1080", "16:9": "1920x1080" };
  if ($("btn-render-lbl")) $("btn-render-lbl").textContent = "Export Clip (" + (resMap[fmtVal] || "1080x1920") + ")";
  document.querySelectorAll("#ed-ratio-cards .ratio-card, #ed-ratio-cards .fr-box").forEach(b => {
    const match = b.dataset.v === fmtVal;
    b.classList.toggle("selected", match);
    b.classList.toggle("active", match);
  });
  if ($("chk-podcast-dualcam")) {
    $("chk-podcast-dualcam").checked = state.opts.layout === "podcast";
  }
}

function nleId(pref) { return pref + "_" + (nle._nextId++); }

function recalcVideoTimeline() {
  if (nle.ripple) {
    let cur = 0;
    nle.videoSegments.forEach((seg, idx) => {
      const d = Math.max(0.2, seg.sourceEnd - seg.sourceStart);
      seg.timelineStart = Number(cur.toFixed(3));
      seg.timelineEnd = Number((cur + d).toFixed(3));
      seg.label = "Segmen " + (idx + 1);
      cur = seg.timelineEnd;
    });
    nle.totalDur = Math.max(0.5, cur);
  } else {
    let maxE = 0.5;
    nle.videoSegments.forEach((seg, idx) => {
      seg.label = "Segmen " + (idx + 1);
      if (seg.timelineEnd > maxE) maxE = seg.timelineEnd;
    });
    nle.totalDur = maxE;
  }
  if (nle.videoSegments.length) {
    const first = nle.videoSegments[0];
    const last = nle.videoSegments[nle.videoSegments.length - 1];
    if ($("in-start")) $("in-start").value = Number(first.sourceStart.toFixed(2));
    if ($("in-end")) $("in-end").value = Number(last.sourceEnd.toFixed(2));
  }
  nle.playheadTl = Math.max(0, Math.min(nle.totalDur, nle.playheadTl));
  updateEditorDurBadge();
  buildEditorTimelineState();
}

function tlToSourceTime(tlSec) {
  const t = Math.max(0, Math.min(nle.totalDur, Number(tlSec) || 0));
  for (let i = 0; i < nle.videoSegments.length; i++) {
    const seg = nle.videoSegments[i];
    if (t >= seg.timelineStart && t <= seg.timelineEnd + 0.001) {
      return { segIdx: i, seg, srcSec: seg.sourceStart + Math.max(0, t - seg.timelineStart) };
    }
  }
  const last = nle.videoSegments[nle.videoSegments.length - 1];
  return last ? { segIdx: nle.videoSegments.length - 1, seg: last, srcSec: last.sourceEnd } : { segIdx: 0, seg: null, srcSec: 0 };
}

function sourceToTlTime(srcSec) {
  for (let i = 0; i < nle.videoSegments.length; i++) {
    const seg = nle.videoSegments[i];
    if (srcSec >= seg.sourceStart - 0.05 && srcSec <= seg.sourceEnd + 0.05) {
      return seg.timelineStart + Math.max(0, Math.min(seg.sourceEnd - seg.sourceStart, srcSec - seg.sourceStart));
    }
  }
  return nle.playheadTl;
}

function buildEditorTimelineState() {
  const st = {
    aspect_ratio: state.opts.format || "9:16",
    fps: nle.fps,
    ripple_enabled: !!nle.ripple,
    total_duration: Number(nle.totalDur.toFixed(3)),
    video_segments: nle.videoSegments.map(s => ({
      id: s.id, sourceStart: s.sourceStart, sourceEnd: s.sourceEnd,
      timelineStart: s.timelineStart, timelineEnd: s.timelineEnd,
    })),
    overlays: nle.overlays.map(o => ({
      id: o.id, file_id: o.file_id || "", media_type: o.media_type, name: o.name,
      start: o.start, end: o.end, x: o.x, y: o.y, scale: o.scale, rotation: o.rotation, opacity: o.opacity,
    })),
    text_layers: nle.textLayers.map(t => ({
      id: t.id, text: t.text, font: t.font, size: t.size, color: t.color,
      strokeW: t.strokeW, strokeColor: t.strokeColor, bg: t.bgNone ? "transparent" : t.bg,
      align: t.align, start: t.start, end: t.end, x: t.x, y: t.y, scale: t.scale, rotation: t.rotation, opacity: t.opacity,
    })),
    subtitle_config: {
      enabled: $("sub-enabled") ? $("sub-enabled").checked : true,
      style: state.opts.style, size: state.opts.size, position: state.opts.pos,
      highlight_color: state.opts.hcolor, social_preset: state.opts.preset,
      offset_ms: $("ed-sub-offset") ? parseInt($("ed-sub-offset").value || "0", 10) : 0,
    },
    framing_config: {
      crop_position: state.opts.crop, layout: state.opts.layout || null,
      bg_blur: state.opts.bg === "blur",
      smart_crop: $("pro-smart") ? $("pro-smart").checked : false,
      video_quality: state.opts.quality,
      silence_cut: $("pro-silence") ? $("pro-silence").checked : false,
      music: $("pro-music") ? $("pro-music").checked : false,
      watermark_text: $("in-wmtext") ? $("in-wmtext").value.trim() : "",
      watermark_pos: state.opts.wmpos,
    },
  };
  window.editorTimelineState = st;
  return st;
}

function stopEditorPreview() {
  if (_edTimer) { clearInterval(_edTimer); _edTimer = null; }
  if (_edRafId) { cancelAnimationFrame(_edRafId); _edRafId = null; }
  state.ed.playing = false;
  const v = $("ed-preview-video");
  if (v && !v.paused) { try { v.pause(); } catch {} }
  if (_edYtPlayer && _edYtReady) { try { _edYtPlayer.pauseVideo(); } catch {} }
}

function getEditorPlayTime() {
  if (state.trim.isLocal) {
    const v = $("ed-preview-video");
    return v ? (Number(v.currentTime) || 0) : (parseFloat($("in-start").value) || 0);
  }
  if (_edYtPlayer && _edYtReady && typeof _edYtPlayer.getCurrentTime === "function") {
    try { return Number(_edYtPlayer.getCurrentTime()) || 0; } catch {}
  }
  return parseFloat($("in-start").value) || 0;
}

function seekEditorPlayer(tlSec, autoplay = false) {
  const safeTl = Math.max(0, Math.min(nle.totalDur || 1, Number(tlSec) || 0));
  nle.playheadTl = safeTl;
  const mapped = tlToSourceTime(safeTl);
  const target = mapped.srcSec;
  updateEditorPlayheadUI(safeTl);
  if (state.trim.isLocal) {
    const v = $("ed-preview-video");
    if (!v) return;
    try { v.currentTime = target; } catch {}
    if (autoplay) v.play().catch(() => {});
  } else if (_edYtPlayer && _edYtReady && typeof _edYtPlayer.seekTo === "function") {
    try {
      _edYtPlayer.seekTo(target, true);
      if (autoplay) _edYtPlayer.playVideo();
    } catch {}
  }
}

function updateEditorPlayBtn(isPlaying) {
  const btn = $("btn-ed-play");
  if (!btn) return;
  btn.innerHTML = (isPlaying ? ico("pause", "ico ico-sm") : ico("play", "ico ico-sm")) +
    "<span>" + (isPlaying ? "Pause" : "Play") + "</span>";
}

function isEditorActuallyPlaying() {
  if (state.trim.isLocal) {
    const v = $("ed-preview-video");
    return v ? (!v.paused && !v.ended) : false;
  }
  if (_edYtPlayer && _edYtReady && _edYtPlayer.getPlayerState) {
    try { return _edYtPlayer.getPlayerState() === 1; } catch {}
  }
  return false;
}

function updateEditorPlayheadUI(tlSec) {
  const safeTl = Math.max(0, Math.min(nle.totalDur || 1, Number(tlSec) || 0));
  nle.playheadTl = safeTl;
  state.ed.playheadSec = safeTl;
  const readout = $("ed-time-readout");
  if (readout) {
    readout.textContent = fmtTC(safeTl) + " (" + safeTl.toFixed(2) + "s) / " + fmtTC(nle.totalDur);
  }
  const ph = $("nle-playhead");
  if (ph) {
    const pct = nle.totalDur > 0 ? (safeTl / nle.totalDur) * 100 : 0;
    ph.style.left = Math.max(0, Math.min(100, pct)) + "%";
    const badge = $("nle-ph-badge") || ph.querySelector(".ph-tip");
    if (badge) badge.textContent = fmt(safeTl);
  }
  syncActiveTranscriptUI(safeTl);
  renderNLECanvasOverlays();
}

function startEditorPlayheadLoop() {
  if (_edTimer) { clearInterval(_edTimer); _edTimer = null; }
  if (_edRafId) { cancelAnimationFrame(_edRafId); _edRafId = null; }
  let lastJumpAt = 0;

  function tick() {
    const playing = isEditorActuallyPlaying();
    updateEditorPlayBtn(playing || state.ed.playing);
    if (!state.ed.draggingPlayhead) {
      const rawSrc = getEditorPlayTime();
      if (playing && nle.videoSegments.length) {
        const curMap = tlToSourceTime(nle.playheadTl);
        const curSeg = curMap.seg;
        if (curSeg && rawSrc >= curSeg.sourceEnd - 0.04 && (performance.now() - lastJumpAt) > 250) {
          if (curMap.segIdx < nle.videoSegments.length - 1) {
            const nextSeg = nle.videoSegments[curMap.segIdx + 1];
            lastJumpAt = performance.now();
            seekEditorPlayer(nextSeg.timelineStart, true);
          } else if (state.ed.loop) {
            lastJumpAt = performance.now();
            seekEditorPlayer(0, true);
          } else {
            state.ed.playing = false;
            if (state.trim.isLocal) {
              const v = $("ed-preview-video");
              if (v) { try { v.pause(); } catch {} }
            } else if (_edYtPlayer && _edYtReady) {
              try { _edYtPlayer.pauseVideo(); } catch {}
            }
            updateEditorPlayheadUI(nle.totalDur);
            updateEditorPlayBtn(false);
            return;
          }
        } else {
          updateEditorPlayheadUI(sourceToTlTime(rawSrc));
        }
      }
    }
    if (playing || state.ed.playing) {
      _edRafId = requestAnimationFrame(tick);
    } else {
      _edRafId = null;
    }
  }
  _edRafId = requestAnimationFrame(tick);
}

function updateEditorDurBadge() {
  const d = Math.max(0, nle.totalDur || 0);
  const b = $("ed-dur-badge");
  if (b) b.textContent = "Durasi: " + fmtTC(d) + " (" + d.toFixed(1) + "s)";
  const mn = $("ed-trim-min-lbl"), mx = $("ed-trim-max-lbl");
  if (mn) mn.textContent = fmtTC(0);
  if (mx) mx.textContent = fmtTC(d);
}

function renderEditorLivePreview() {
  const overlay = $("ed-overlay-layer");
  const vp = $("ed-viewport-frame");
  const tag = $("ed-vp-tag");
  const splitLine = $("ed-split-line");
  const subEl = $("ed-sub-preview");
  const wmEl = $("ed-wm-preview");
  const szEl = $("ed-safezone-overlay");
  const szLbl = $("ed-sz-label");
  if (!overlay || !vp) return;

  const fmtVal = state.opts.format || "9:16";
  const cropVal = state.opts.crop || "center";
  const layoutVal = state.opts.layout || "";
  const isBlur = state.opts.bg === "blur" && fmtVal === "9:16" && !layoutVal;

  overlay.classList.toggle("bg-blur", isBlur);
  vp.className = "ed-viewport-frame " +
    (fmtVal === "9:16" ? "ratio-916" : fmtVal === "1:1" ? "ratio-11" : "ratio-169") +
    " pos-" + (fmtVal === "16:9" || isBlur || layoutVal ? "center" : cropVal);

  if (splitLine) splitLine.classList.toggle("hidden", !(fmtVal === "9:16" && layoutVal));
  if (tag) {
    const parts = [fmtVal];
    if (layoutVal === "podcast") parts.push("Dual-Cam Atas-Bawah");
    else if (layoutVal) parts.push("Split " + layoutVal);
    else if (isBlur) parts.push("Latar Blur");
    else if (fmtVal !== "16:9") parts.push(cropVal === "left" ? "Kiri" : cropVal === "right" ? "Kanan" : "Tengah");
    tag.textContent = parts.join(" · ");
  }

  // Live Subtitle Preview
  if (subEl) {
    const subOn = $("sub-enabled") ? $("sub-enabled").checked : true;
    subEl.classList.toggle("hidden", !subOn);
    if (subOn) {
      const st = state.opts.style || "pill";
      const sz = state.opts.size || "M";
      const pos = state.opts.pos || "bottom";
      const preset = state.opts.preset || "tiktok";
      const hc = state.opts.hcolor || "yellow";
      const hex = PREVIEW_HEX[hc] || "#F59E0B";
      const txtHex = LIGHT_HL.has(hc) ? "#0B0E14" : "#ffffff";

      subEl.className = "ed-sub-preview pos-" + pos + " size-" + sz + " st-" + st + " preset-" + preset;
      subEl.style.setProperty("--hl", hex);
      subEl.style.setProperty("--hl-txt", txtHex);
      if (state.opts.subFont) subEl.style.fontFamily = '"' + state.opts.subFont + '", sans-serif';
      else subEl.style.fontFamily = "";

      const activeLineTxt = state.ed.activeSubText || state.ed.clipText || "Kunci Utama Adalah Konsistensi";
      const sampleRaw = stripEmoji(activeLineTxt).split(/\s+/).filter(Boolean).slice(0, 4);
      const words = sampleRaw.length >= 2 ? sampleRaw : ["KUNCI", "UTAMA", "KONSISTENSI"];
      const w0 = esc(words[0] || "KUNCI");
      const w1 = esc(words[1] || "UTAMA");
      const w2 = esc(words[2] || "KONSISTENSI");

      if (st === "mega_impact") {
        const up = [w0, w1, w2].map(w => w.toUpperCase());
        const lns = [up[0] + " " + up[1], up[2]];
        subEl.innerHTML = lns.map(ln => {
          const sc = Math.max(0.75, Math.min(1.65, 11 / Math.max(3, ln.length))).toFixed(2);
          return '<span class="mega-ln" style="font-size:' + sc + 'em">' + ln + "</span>";
        }).join("");
      } else if (st === "pill") {
        subEl.innerHTML = w0.toUpperCase() + " " + w1.toUpperCase() + ' <span class="sub-w-pill">' + w2.toUpperCase() + "</span>";
      } else if (st === "hormozi") {
        subEl.innerHTML = w0.toUpperCase() + ' <span class="sub-w-pop">' + w1.toUpperCase() + "</span> " + w2.toUpperCase();
      } else if (st === "highlight") {
        subEl.innerHTML = '<span class="sub-w-hl">' + w0.toUpperCase() + " " + w1.toUpperCase() + "</span> " + w2.toUpperCase();
      } else if (st === "bold") {
        subEl.textContent = words.join(" ").toUpperCase();
      } else {
        subEl.textContent = words.join(" ");
      }
    }
  }

  // Live Watermark Preview
  if (wmEl) {
    const wmToggleOn = $("chk-ed-wm") ? $("chk-ed-wm").checked : true;
    const wmText = ($("in-wmtext") ? $("in-wmtext").value : "").trim() || (wmToggleOn && $("chk-ed-wm") && $("chk-ed-wm").checked ? "@ClipKuAI" : "");
    const showWm = wmToggleOn && !!wmText;
    wmEl.classList.toggle("hidden", !showWm);
    if (showWm) {
      wmEl.textContent = wmText;
      wmEl.className = "ed-wm-preview " + (state.opts.wmpos || "top-right");
    }
  }

  // Safe Zone Overlay
  if (szEl) {
    szEl.classList.toggle("hidden", !state.ed.showSafeZone);
    if (szLbl) {
      const pName = { tiktok: "TikTok", reels: "Instagram Reels", shorts: "YouTube Shorts" }[state.opts.preset || "tiktok"] || "TikTok";
      szLbl.textContent = pName + " UI Safe Zone";
    }
  }
}

function updateEditorTrimWindow() {
  const dur = Math.max(1, state.trim.dur || 1);
  const s = parseFloat($("in-start").value) || 0;
  const e = parseFloat($("in-end").value) || Math.min(dur, s + 40);
  const selSpan = Math.max(10, e - s);
  const half = Math.max(state.ed.half, selSpan * 0.65);
  if (dur <= half * 2) {
    state.ed.viewMin = 0;
    state.ed.viewMax = dur;
  } else {
    const mid = (s + e) / 2;
    let lo = Math.max(0, mid - half);
    let hi = Math.min(dur, lo + half * 2);
    lo = Math.max(0, hi - half * 2);
    state.ed.viewMin = lo;
    state.ed.viewMax = hi;
  }
}

function renderEditorTrimmer() {
  renderNLETimeline();
}

function renderNLETimeline() {
  const canvas = $("nle-canvas");
  const ruler = $("nle-ruler");
  const tText = $("nle-track-text");
  const tOv = $("nle-track-overlay");
  const tVid = $("nle-track-video");
  if (!canvas || !ruler || !tText || !tOv || !tVid) return;

  const total = Math.max(0.5, nle.totalDur);
  canvas.style.width = Math.max(100, nle.zoomPct) + "%";
  if ($("ed-zoom-pct")) $("ed-zoom-pct").textContent = nle.zoomPct + "%";

  // Ruler ticks
  ruler.innerHTML = "";
  const stepSec = nle.zoomPct >= 250 ? 1 : (nle.zoomPct >= 125 ? 2 : 5);
  for (let t = 0; t <= total + 0.001; t += stepSec) {
    const tk = document.createElement("div");
    tk.className = "nle-tick";
    tk.style.left = ((t / total) * 100) + "%";
    tk.textContent = fmtTC(t);
    ruler.appendChild(tk);
  }

  const makeTrackBlock = (trackName, cls, id, st, en, label, onUpdate) => {
    const el = document.createElement("div");
    const isSel = nle.selected && nle.selected.track === trackName && nle.selected.id === id;
    el.className = "nle-clip " + cls + (isSel ? " selected" : "");
    el.style.left = ((st / total) * 100) + "%";
    el.style.width = Math.max(1.5, ((en - st) / total) * 100) + "%";
    el.innerHTML =
      '<div class="nle-handle l"></div>' +
      '<span class="nle-clip-lbl">' + esc(label) + "</span>" +
      '<div class="nle-handle r"></div>';

    const attachDrag = (mode, startEv) => {
      startEv.stopPropagation();
      nle.selected = { track: trackName, id };
      renderNLETimeline();
      syncInspectorSelection();
      if (trackName === "video" && mode === "move") return; // Track 1 ripple segments move via Split/Delete
      const rect = canvas.getBoundingClientRect();
      const x0 = startEv.clientX;
      const origS = st, origE = en;
      const onMove = ev => {
        const dxSec = ((ev.clientX - x0) / Math.max(1, rect.width)) * total;
        let ns = origS, ne = origE;
        if (mode === "move") {
          const span = origE - origS;
          ns = Math.max(0, Math.min(total - span, origS + dxSec));
          ne = ns + span;
        } else if (mode === "left") {
          ns = Math.max(0, Math.min(origE - 0.2, origS + dxSec));
        } else if (mode === "right") {
          ne = Math.min(total, Math.max(origS + 0.2, origE + dxSec));
        }
        onUpdate(Number(ns.toFixed(2)), Number(ne.toFixed(2)), mode);
        el.style.left = ((ns / total) * 100) + "%";
        el.style.width = Math.max(1.5, ((ne - ns) / total) * 100) + "%";
        renderNLECanvasOverlays();
      };
      const onUp = () => {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        buildEditorTimelineState();
        renderNLETimeline();
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    };

    el.addEventListener("pointerdown", ev => attachDrag("move", ev));
    el.querySelector(".nle-handle.l").addEventListener("pointerdown", ev => attachDrag("left", ev));
    el.querySelector(".nle-handle.r").addEventListener("pointerdown", ev => attachDrag("right", ev));
    return el;
  };

  // Track 3: Captions (Transcript segments + Custom Text Layers)
  tText.innerHTML = "";
  nle.transcriptLines.forEach(ln => {
    const capEl = document.createElement("div");
    const isAct = nle.playheadTl >= ln.start && nle.playheadTl < ln.end;
    capEl.className = "nle-clip txt" + (isAct ? " cap-active" : "");
    capEl.dataset.capId = ln.id;
    capEl.style.left = ((ln.start / total) * 100) + "%";
    capEl.style.width = Math.max(2, ((ln.end - ln.start) / total) * 100) + "%";
    capEl.innerHTML = '<span class="nle-clip-lbl">' + esc(ln.text) + "</span>";
    capEl.onclick = () => seekEditorPlayer(ln.start, false);
    tText.appendChild(capEl);
  });
  nle.textLayers.forEach(tl => {
    tText.appendChild(makeTrackBlock("text", "txt", tl.id, tl.start, tl.end, tl.text || "Teks", (ns, ne) => {
      tl.start = ns; tl.end = ne;
    }));
  });

  // Track 2: Cyan-Teal Audio Waveform + Overlays
  const wf = $("nle-waveform");
  if (wf) {
    const barCount = Math.min(180, Math.max(64, Math.round((nle.zoomPct / 100) * 90)));
    let wfHtml = "";
    for (let i = 0; i < barCount; i++) {
      const h = 22 + Math.round((Math.abs(Math.sin(i * 0.55) * Math.cos(i * 0.23)) * 72));
      wfHtml += '<span class="wf-bar" style="height:' + h + '%"></span>';
    }
    wf.innerHTML = wfHtml;
  }
  tOv.innerHTML = "";
  nle.overlays.forEach(ov => {
    tOv.appendChild(makeTrackBlock("overlay", "ov", ov.id, ov.start, ov.end, ov.name || "Overlay", (ns, ne) => {
      ov.start = ns; ov.end = ne;
    }));
  });

  // Track 1: Main Video Segments with Filmstrip Thumbnail
  tVid.innerHTML = "";
  const thumb = thumbUrl(state.info);
  nle.videoSegments.forEach(seg => {
    const lbl = "Selected Clip (" + fmt(seg.sourceStart) + " - " + fmt(seg.sourceEnd) + ")";
    const blk = makeTrackBlock("video", "vid", seg.id, seg.timelineStart, seg.timelineEnd, lbl, (ns, ne, mode) => {
      if (mode === "left") {
        const diff = ns - seg.timelineStart;
        seg.sourceStart = Math.max(0, seg.sourceStart + diff);
        recalcVideoTimeline();
      } else if (mode === "right") {
        const maxSrc = state.trim.dur || 99999;
        const diff = ne - seg.timelineEnd;
        seg.sourceEnd = Math.min(maxSrc, Math.max(seg.sourceStart + 0.2, seg.sourceEnd + diff));
        recalcVideoTimeline();
      }
    });
    if (thumb) blk.style.backgroundImage = 'url("' + thumb + '")';
    tVid.appendChild(blk);
  });

  updateEditorPlayheadUI(nle.playheadTl);
  renderNLECanvasOverlays();
}

function initNLEInteractions() {
  const canvas = $("nle-canvas");
  const ruler = $("nle-ruler");
  const ph = $("nle-playhead");
  if (!canvas || !ruler || !ph) return;

  const scrubAtClientX = clientX => {
    const rect = canvas.getBoundingClientRect();
    const frac = Math.max(0, Math.min(1, (clientX - rect.left) / Math.max(1, rect.width)));
    seekEditorPlayer(frac * nle.totalDur, false);
  };

  const startScrub = ev => {
    ev.preventDefault();
    state.ed.draggingPlayhead = true;
    ph.classList.add("dragging");
    scrubAtClientX(ev.clientX);
    const onMove = mv => scrubAtClientX(mv.clientX);
    const onUp = () => {
      state.ed.draggingPlayhead = false;
      ph.classList.remove("dragging");
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  };
  ruler.addEventListener("pointerdown", startScrub);
  ph.addEventListener("pointerdown", startScrub);

  const stage = $("ed-nle-stage");
  if (stage) {
    stage.addEventListener("pointerdown", ev => {
      if (ev.target === stage) {
        if (nle.selected) {
          nle.selected = null;
          renderNLETimeline();
          syncInspectorSelection();
        }
        if ($("btn-ed-play")) $("btn-ed-play").click();
      }
    });
  }

  document.addEventListener("keydown", ev => {
    if (ev.code !== "Space") return;
    if (!document.body.classList.contains("mode-editor")) return;
    const tag = (ev.target && ev.target.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (ev.target && ev.target.isContentEditable)) return;
    ev.preventDefault();
    if ($("btn-ed-play")) $("btn-ed-play").click();
  });
}
initNLEInteractions();

function renderNLECanvasOverlays() {
  const stage = $("ed-nle-stage");
  if (!stage) return;
  const t = nle.playheadTl;
  stage.innerHTML = "";

  const attachCanvasTransform = (el, layerObj, trackName) => {
    const isSel = nle.selected && nle.selected.track === trackName && nle.selected.id === layerObj.id;
    if (isSel) {
      el.classList.add("selected");
      ["nw", "ne", "sw", "se"].forEach(corner => {
        const h = document.createElement("div");
        h.className = "nle-bbox-handle " + corner;
        h.addEventListener("pointerdown", ev => {
          ev.stopPropagation();
          const x0 = ev.clientX;
          const origScale = Number(layerObj.scale || 1);
          const onMove = mv => {
            const delta = (corner.includes("e") ? 1 : -1) * (mv.clientX - x0) / 140;
            layerObj.scale = Math.max(0.25, Math.min(3.5, Number((origScale + delta).toFixed(2))));
            el.style.transform = `translate(-50%, -50%) rotate(${layerObj.rotation || 0}deg) scale(${layerObj.scale})`;
            syncInspectorSelection();
          };
          const onUp = () => {
            window.removeEventListener("pointermove", onMove);
            window.removeEventListener("pointerup", onUp);
            buildEditorTimelineState();
          };
          window.addEventListener("pointermove", onMove);
          window.addEventListener("pointerup", onUp);
        });
        el.appendChild(h);
      });
    }

    el.addEventListener("pointerdown", ev => {
      if (ev.target.classList.contains("nle-bbox-handle")) return;
      ev.stopPropagation();
      nle.selected = { track: trackName, id: layerObj.id };
      renderNLETimeline();
      syncInspectorSelection();
      const rect = stage.getBoundingClientRect();
      const x0 = ev.clientX, y0 = ev.clientY;
      const ox = layerObj.x, oy = layerObj.y;
      const onMove = mv => {
        layerObj.x = Math.max(5, Math.min(95, Number((ox + ((mv.clientX - x0) / Math.max(1, rect.width)) * 100).toFixed(1))));
        layerObj.y = Math.max(5, Math.min(95, Number((oy + ((mv.clientY - y0) / Math.max(1, rect.height)) * 100).toFixed(1))));
        el.style.left = layerObj.x + "%";
        el.style.top = layerObj.y + "%";
      };
      const onUp = () => {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
        buildEditorTimelineState();
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
    });
  };

  // Render active Overlays (Track 2)
  nle.overlays.filter(o => t >= o.start && t <= o.end).forEach(ov => {
    const el = document.createElement("div");
    el.className = "ed-nle-layer ov-layer";
    el.style.left = ov.x + "%";
    el.style.top = ov.y + "%";
    el.style.opacity = (ov.opacity ?? 100) / 100;
    el.style.transform = `translate(-50%, -50%) rotate(${ov.rotation || 0}deg) scale(${ov.scale || 1})`;
    if (ov.media_type === "video") {
      el.innerHTML = `<video src="${esc(ov.url)}" muted loop autoplay playsinline></video>`;
    } else {
      el.innerHTML = `<img src="${esc(ov.url)}" alt="">`;
    }
    attachCanvasTransform(el, ov, "overlay");
    stage.appendChild(el);
  });

  // Render active Text Layers (Track 3)
  nle.textLayers.filter(tl => t >= tl.start && t <= tl.end).forEach(tl => {
    const el = document.createElement("div");
    el.className = "ed-nle-layer text-layer";
    el.style.left = tl.x + "%";
    el.style.top = tl.y + "%";
    el.style.fontFamily = `"${tl.font}", sans-serif`;
    el.style.fontSize = (tl.size || 28) + "px";
    el.style.fontWeight = "800";
    el.style.color = tl.color || "#ffffff";
    el.style.textAlign = tl.align || "center";
    el.style.opacity = (tl.opacity ?? 100) / 100;
    el.style.backgroundColor = tl.bgNone ? "transparent" : (tl.bg || "#2563eb");
    if ((tl.strokeW || 0) > 0) {
      el.style.webkitTextStroke = `${tl.strokeW}px ${tl.strokeColor || "#000000"}`;
    }
    el.style.transform = `translate(-50%, -50%) rotate(${tl.rotation || 0}deg) scale(${tl.scale || 1})`;
    el.textContent = tl.text || "Teks Kustom";
    attachCanvasTransform(el, tl, "text");
    stage.appendChild(el);
  });
}

function syncInspectorSelection() {
  const sel = nle.selected;
  const txtObj = sel && sel.track === "text" ? nle.textLayers.find(x => x.id === sel.id) : null;
  const ovObj = sel && sel.track === "overlay" ? nle.overlays.find(x => x.id === sel.id) : null;

  $("txt-props-empty").classList.toggle("hidden", !!txtObj);
  $("txt-props-form").classList.toggle("hidden", !txtObj);
  if (txtObj) {
    $("txt-content").value = txtObj.text;
    $("txt-font").value = txtObj.font;
    $("txt-size").value = txtObj.size;
    $("txt-color").value = txtObj.color;
    $("txt-stroke-w").value = txtObj.strokeW;
    $("txt-stroke-c").value = txtObj.strokeColor;
    $("txt-bg").value = txtObj.bg;
    $("txt-bg-none").checked = !!txtObj.bgNone;
    $("txt-rot").value = txtObj.rotation;
    $("txt-rot-val").textContent = txtObj.rotation + "°";
    $("txt-opacity").value = txtObj.opacity;
    $("txt-op-val").textContent = txtObj.opacity + "%";
    document.querySelectorAll("#txt-align-pills .pill").forEach(b => b.classList.toggle("selected", b.dataset.a === txtObj.align));
  }

  $("ov-props-empty").classList.toggle("hidden", !!ovObj);
  $("ov-props-form").classList.toggle("hidden", !ovObj);
  if (ovObj) {
    const scPct = Math.round((ovObj.scale || 1) * 100);
    $("ov-scale").value = scPct;
    $("ov-scale-val").textContent = scPct + "%";
    $("ov-rot").value = ovObj.rotation || 0;
    $("ov-rot-val").textContent = (ovObj.rotation || 0) + "°";
    $("ov-opacity").value = ovObj.opacity ?? 100;
    $("ov-op-val").textContent = (ovObj.opacity ?? 100) + "%";
  }
}

async function initEditorPreview(startSec) {
  const wrap = $("ed-preview-wrap");
  const vEl = $("ed-preview-video");
  const ytWrap = $("ed-preview-yt-wrap");
  if (!wrap) return;
  wrap.classList.remove("hidden");
  updateEditorDurBadge();

  if (state.trim.isLocal) {
    ytWrap.classList.add("hidden");
    vEl.classList.remove("hidden");
    vEl.src = "/api/projects/" + state.projectId + "/media";
    vEl.onloadedmetadata = () => {
      if (vEl.duration && isFinite(vEl.duration) && vEl.duration > 0) {
        state.trim.dur = vEl.duration;
        renderEditorTrimmer();
      }
      const mapped = tlToSourceTime(nle.playheadTl);
      try { vEl.currentTime = mapped.srcSec; } catch {}
      updateEditorPlayheadUI(nle.playheadTl);
    };
    vEl.onplay = () => startEditorPlayheadLoop();
  } else if (state.trim.ytId) {
    vEl.classList.add("hidden");
    vEl.removeAttribute("src");
    ytWrap.classList.remove("hidden");
    const vid = state.trim.ytId;
    const ok = await ensureYouTubeAPI();
    if (!ok || !window.YT || !window.YT.Player) {
      ytWrap.innerHTML = '<iframe id="ed-preview-yt-host" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen src="https://www.youtube.com/embed/' +
        encodeURIComponent(vid) + "?rel=0&modestbranding=1&start=" + Math.floor(startSec) + '"></iframe>';
      _edYtPlayer = null; _edYtReady = false;
      return;
    }
    if (_edYtPlayer && _edYtReady && _edYtVideoId === vid) {
      try { _edYtPlayer.seekTo(startSec, true); } catch {}
      startEditorPlayheadLoop();
      return;
    }
    if (_edYtPlayer) { try { _edYtPlayer.destroy(); } catch {} _edYtPlayer = null; _edYtReady = false; }
    ytWrap.innerHTML = '<div id="ed-preview-yt-host"></div>';
    _edYtVideoId = vid;
    _edYtPlayer = new window.YT.Player("ed-preview-yt-host", {
      videoId: vid,
      playerVars: { rel: 0, modestbranding: 1, playsinline: 1, start: Math.floor(startSec) },
      events: {
        onReady: () => { _edYtReady = true; startEditorPlayheadLoop(); },
        onStateChange: e => { if (e.data === 1) startEditorPlayheadLoop(); },
      },
    });
  } else {
    wrap.classList.add("hidden");
  }
}

$("btn-ed-play").onclick = () => {
  if (state.ed.playing || isEditorActuallyPlaying()) {
    state.ed.playing = false;
    if (state.trim.isLocal) {
      const v = $("ed-preview-video");
      if (v) { try { v.pause(); } catch {} }
    } else if (_edYtPlayer && _edYtReady) {
      try { _edYtPlayer.pauseVideo(); } catch {}
    }
    updateEditorPlayBtn(false);
    return;
  }
  const cur = nle.playheadTl >= nle.totalDur - 0.05 ? 0 : nle.playheadTl;
  state.ed.playFromInside = true;
  state.ed.playing = true;
  seekEditorPlayer(cur, true);
  updateEditorPlayBtn(true);
  startEditorPlayheadLoop();
};

$("btn-ed-prev-frame").onclick = () => seekEditorPlayer(nle.playheadTl - (1 / 30), false);
$("btn-ed-next-frame").onclick = () => seekEditorPlayer(nle.playheadTl + (1 / 30), false);

$("btn-ed-split").onclick = () => {
  pushNleUndo();
  const t = nle.playheadTl;
  if (nle.selected && nle.selected.track === "text") {
    const idx = nle.textLayers.findIndex(x => x.id === nle.selected.id);
    if (idx >= 0 && t > nle.textLayers[idx].start + 0.2 && t < nle.textLayers[idx].end - 0.2) {
      const orig = nle.textLayers[idx];
      const copy = { ...orig, id: nleId("txt"), start: Number(t.toFixed(2)) };
      orig.end = Number(t.toFixed(2));
      nle.textLayers.splice(idx + 1, 0, copy);
      renderNLETimeline(); buildEditorTimelineState();
      return;
    }
  }
  const hitIdx = nle.videoSegments.findIndex(s => t > s.timelineStart + 0.25 && t < s.timelineEnd - 0.25);
  if (hitIdx < 0) return;
  const seg = nle.videoSegments[hitIdx];
  const cutSrc = Number((seg.sourceStart + (t - seg.timelineStart)).toFixed(3));
  const segA = { ...seg, sourceEnd: cutSrc };
  const segB = { id: nleId("vid"), sourceStart: cutSrc, sourceEnd: seg.sourceEnd, timelineStart: 0, timelineEnd: 0, label: "" };
  nle.videoSegments.splice(hitIdx, 1, segA, segB);
  nle.selected = { track: "video", id: segB.id };
  recalcVideoTimeline();
  renderNLETimeline();
};

$("btn-ed-del-seg").onclick = () => {
  const sel = nle.selected;
  if (!sel) return;
  pushNleUndo();
  if (sel.track === "text") {
    nle.textLayers = nle.textLayers.filter(x => x.id !== sel.id);
    nle.selected = null;
  } else if (sel.track === "overlay") {
    nle.overlays = nle.overlays.filter(x => x.id !== sel.id);
    nle.selected = null;
  } else if (sel.track === "video") {
    if (nle.videoSegments.length <= 1) return alert("Minimal harus tersisa 1 segmen video utama.");
    nle.videoSegments = nle.videoSegments.filter(x => x.id !== sel.id);
    nle.selected = null;
    recalcVideoTimeline();
  }
  renderNLETimeline();
  syncInspectorSelection();
  buildEditorTimelineState();
};

$("ed-ripple-chk").onchange = () => {
  nle.ripple = $("ed-ripple-chk").checked;
  recalcVideoTimeline();
  renderNLETimeline();
};

$("ed-zoom-slider").oninput = () => {
  nle.zoomPct = parseInt($("ed-zoom-slider").value || "100", 10);
  renderNLETimeline();
};

if ($("btn-ed-loop")) {
  $("btn-ed-loop").onclick = () => {
    state.ed.loop = !state.ed.loop;
    $("btn-ed-loop").classList.toggle("active-toggle", state.ed.loop);
  };
}
if ($("btn-ed-set-start")) {
  $("btn-ed-set-start").onclick = () => {
    const e = parseFloat($("in-end").value) || 1;
    const t = Math.max(0, Math.min(e - 1, state.ed.playheadSec || 0));
    $("in-start").value = Number(t.toFixed(1));
    onEditorTimeInput(false);
  };
}
if ($("btn-ed-set-end")) {
  $("btn-ed-set-end").onclick = () => {
    const dur = state.trim.dur || 99999;
    const s = parseFloat($("in-start").value) || 0;
    const t = Math.min(dur, Math.max(s + 1, state.ed.playheadSec || s + 1));
    $("in-end").value = Number(t.toFixed(1));
    onEditorTimeInput(false);
  };
}
document.querySelectorAll("#inspector-tabs .itab").forEach(btn => {
  btn.onclick = () => {
    const tab = btn.dataset.tab;
    document.querySelectorAll("#inspector-tabs .itab").forEach(x => x.classList.toggle("active", x === btn));
    document.querySelectorAll(".inspector-scroll .itab-pane").forEach(p => {
      p.classList.toggle("hidden", p.dataset.pane !== tab);
    });
  };
});

if ($("btn-ed-safezone")) {
  $("btn-ed-safezone").onclick = () => {
    state.ed.showSafeZone = !state.ed.showSafeZone;
    $("btn-ed-safezone").classList.toggle("active-toggle", state.ed.showSafeZone);
    renderEditorLivePreview();
  };
}
if ($("btn-ed-zoom-in")) {
  $("btn-ed-zoom-in").onclick = () => {
    nle.zoomPct = Math.min(400, nle.zoomPct + 25);
    $("ed-zoom-slider").value = String(nle.zoomPct);
    renderNLETimeline();
  };
}
if ($("btn-ed-zoom-out")) {
  $("btn-ed-zoom-out").onclick = () => {
    nle.zoomPct = Math.max(25, nle.zoomPct - 25);
    $("ed-zoom-slider").value = String(nle.zoomPct);
    renderNLETimeline();
  };
}

// Inspector Teks Kustom & Overlay handlers
$("btn-nle-add-text").onclick = () => {
  const st = Math.max(0, Math.min(nle.totalDur - 0.5, nle.playheadTl));
  const en = Math.min(nle.totalDur, st + 4.0);
  const obj = {
    id: nleId("txt"), start: Number(st.toFixed(2)), end: Number(en.toFixed(2)),
    text: "TEKS BARU", font: "Montserrat", size: 28, color: "#ffffff",
    strokeW: 2, strokeColor: "#000000", bg: "#2563eb", bgNone: true,
    align: "center", x: 50, y: 28, scale: 1, rotation: 0, opacity: 100,
  };
  nle.textLayers.push(obj);
  nle.selected = { track: "text", id: obj.id };
  renderNLETimeline();
  syncInspectorSelection();
  buildEditorTimelineState();
};

const bindTxtInput = (id, fn) => {
  const el = $(id);
  if (!el) return;
  el.addEventListener("input", () => {
    if (!nle.selected || nle.selected.track !== "text") return;
    const obj = nle.textLayers.find(x => x.id === nle.selected.id);
    if (!obj) return;
    fn(obj, el);
    renderNLECanvasOverlays();
    renderNLETimeline();
    buildEditorTimelineState();
  });
};
bindTxtInput("txt-content", (o, el) => { o.text = el.value; });
bindTxtInput("txt-font", (o, el) => { o.font = el.value; });
bindTxtInput("txt-size", (o, el) => { o.size = Math.max(12, Math.min(120, parseInt(el.value || "28", 10))); });
bindTxtInput("txt-color", (o, el) => { o.color = el.value; });
bindTxtInput("txt-stroke-w", (o, el) => { o.strokeW = parseFloat(el.value || "0"); });
bindTxtInput("txt-stroke-c", (o, el) => { o.strokeColor = el.value; });
bindTxtInput("txt-bg", (o, el) => { o.bg = el.value; });
bindTxtInput("txt-bg-none", (o, el) => { o.bgNone = el.checked; });
bindTxtInput("txt-rot", (o, el) => { o.rotation = parseInt(el.value || "0", 10); $("txt-rot-val").textContent = o.rotation + "°"; });
bindTxtInput("txt-opacity", (o, el) => { o.opacity = parseInt(el.value || "100", 10); $("txt-op-val").textContent = o.opacity + "%"; });

document.querySelectorAll("#txt-align-pills .pill").forEach(b => {
  b.onclick = () => {
    if (!nle.selected || nle.selected.track !== "text") return;
    const obj = nle.textLayers.find(x => x.id === nle.selected.id);
    if (!obj) return;
    obj.align = b.dataset.a;
    syncInspectorSelection();
    renderNLECanvasOverlays();
    buildEditorTimelineState();
  };
});
$("btn-nle-del-text").onclick = () => $("btn-ed-del-seg").click();

$("btn-nle-add-ov").onclick = () => $("ov-file").click();
$("ov-file").onchange = async () => {
  const f = $("ov-file").files[0];
  if (!f) return;
  const localUrl = URL.createObjectURL(f);
  const isVid = /\.(mp4|mov)$/i.test(f.name);
  const st = Math.max(0, Math.min(nle.totalDur - 0.5, nle.playheadTl));
  const en = Math.min(nle.totalDur, st + 5.0);
  const ovObj = {
    id: nleId("ov"), start: Number(st.toFixed(2)), end: Number(en.toFixed(2)),
    url: localUrl, file_id: "", media_type: isVid ? "video" : "image",
    name: f.name, x: 50, y: 30, scale: 1, rotation: 0, opacity: 100,
  };
  nle.overlays.push(ovObj);
  nle.selected = { track: "overlay", id: ovObj.id };
  renderNLETimeline();
  syncInspectorSelection();

  $("ov-upload-msg").textContent = "Mengupload overlay " + f.name + "...";
  $("ov-upload-msg").classList.remove("hidden");
  try {
    const fd = new FormData();
    fd.append("file", f);
    const r = await fetch("/api/album/visual", { method: "POST", body: fd });
    const j = await r.json().catch(() => ({}));
    if (r.ok && j.file_id) {
      ovObj.file_id = j.file_id;
      $("ov-upload-msg").textContent = "Overlay siap: " + f.name;
    } else {
      $("ov-upload-msg").textContent = r.ok ? "Preview lokal aktif." : apiErrorMessage(j, r.status);
    }
  } catch {
    $("ov-upload-msg").textContent = "Preview lokal aktif.";
  }
  $("ov-file").value = "";
  buildEditorTimelineState();
};

const bindOvInput = (id, fn) => {
  const el = $(id);
  if (!el) return;
  el.addEventListener("input", () => {
    if (!nle.selected || nle.selected.track !== "overlay") return;
    const obj = nle.overlays.find(x => x.id === nle.selected.id);
    if (!obj) return;
    fn(obj, el);
    renderNLECanvasOverlays();
    buildEditorTimelineState();
  });
};
bindOvInput("ov-scale", (o, el) => { const v = parseInt(el.value || "100", 10); o.scale = v / 100; $("ov-scale-val").textContent = v + "%"; });
bindOvInput("ov-rot", (o, el) => { o.rotation = parseInt(el.value || "0", 10); $("ov-rot-val").textContent = o.rotation + "°"; });
bindOvInput("ov-opacity", (o, el) => { o.opacity = parseInt(el.value || "100", 10); $("ov-op-val").textContent = o.opacity + "%"; });
$("btn-nle-del-ov").onclick = () => $("btn-ed-del-seg").click();

function onEditorTimeInput(shouldSeek = false) {
  const s = parseFloat($("in-start").value);
  const e = parseFloat($("in-end").value);
  if (!isNaN(s) && !isNaN(e) && e - s >= 0.5 && s >= 0 && nle.videoSegments.length) {
    nle.videoSegments[0].sourceStart = s;
    nle.videoSegments[nle.videoSegments.length - 1].sourceEnd = Math.max(
      nle.videoSegments[nle.videoSegments.length - 1].sourceStart + 0.5, e
    );
    recalcVideoTimeline();
    renderEditorTrimmer();
    if (shouldSeek) seekEditorPlayer(0, false);
  } else {
    updateEditorDurBadge();
  }
}
$("in-start").addEventListener("input", () => onEditorTimeInput(false));
$("in-end").addEventListener("input", () => onEditorTimeInput(false));
$("in-start").addEventListener("change", () => onEditorTimeInput(true));
$("in-end").addEventListener("change", () => onEditorTimeInput(true));
if ($("in-wmtext")) $("in-wmtext").addEventListener("input", renderEditorLivePreview);

function pillGroup(id, key) {
  const box = $(id);
  if (!box) return;
  box.querySelectorAll(".pill").forEach(b => {
    b.classList.toggle("selected", b.dataset.v === state.opts[key]);
    b.onclick = () => {
      state.opts[key] = b.dataset.v;
      box.querySelectorAll(".pill").forEach(x => x.classList.toggle("selected", x === b));
      updateStudioHeaderMeta();
      renderEditorLivePreview();
      buildEditorTimelineState();
    };
  });
}
function syncPills() {
  pillGroup("format-pills", "format");
  pillGroup("quality-pills", "quality");
  pillGroup("crop-pills", "crop");
  pillGroup("layout-pills", "layout");
  pillGroup("bg-pills", "bg");
  pillGroup("wmpos-pills", "wmpos");
  pillGroup("style-pills", "style");
  pillGroup("size-pills", "size");
  pillGroup("pos-pills", "pos");
  pillGroup("preset-pills", "preset");
  updateStudioHeaderMeta();
  document.querySelectorAll("#color-swatches .sw").forEach(b => {
    b.classList.toggle("selected", b.dataset.v === state.opts.hcolor);
    b.onclick = () => {
      state.opts.hcolor = b.dataset.v;
      document.querySelectorAll("#color-swatches .sw").forEach(x =>
        x.classList.toggle("selected", x === b));
      renderEditorLivePreview();
      buildEditorTimelineState();
    };
  });
}

// 4-Zone Studio extra controls
if ($("btn-ed-undo")) $("btn-ed-undo").onclick = doNleUndo;
if ($("btn-ed-redo")) $("btn-ed-redo").onclick = doNleRedo;
if ($("btn-tl-undo")) $("btn-tl-undo").onclick = doNleUndo;
if ($("btn-tl-redo")) $("btn-tl-redo").onclick = doNleRedo;
if ($("btn-ed-save")) {
  $("btn-ed-save").onclick = () => {
    try {
      const stObj = buildEditorTimelineState();
      localStorage.setItem("clipku_nle_" + (state.projectId || "draft"), JSON.stringify(stObj));
    } catch {}
    const btn = $("btn-ed-save");
    const prev = btn.innerHTML;
    btn.innerHTML = ico("check", "ico ico-sm") + " Tersimpan";
    setTimeout(() => { btn.innerHTML = prev; }, 1400);
  };
}

document.querySelectorAll("#ed-left-tabs .sp-tab").forEach(btn => {
  btn.onclick = () => {
    const mode = btn.dataset.ltab;
    document.querySelectorAll("#ed-left-tabs .sp-tab").forEach(x => x.classList.toggle("active", x === btn));
    if ($("ed-left-clips-pane")) $("ed-left-clips-pane").classList.toggle("hidden", mode !== "clips");
    if ($("ed-left-manual-pane")) $("ed-left-manual-pane").classList.toggle("hidden", mode !== "manual");
  };
});

document.querySelectorAll("#ed-ratio-cards .ratio-card, #ed-ratio-cards .fr-box").forEach(btn => {
  btn.onclick = () => {
    state.opts.format = btn.dataset.v;
    document.querySelectorAll("#format-pills .pill").forEach(p => p.classList.toggle("selected", p.dataset.v === state.opts.format));
    updateStudioHeaderMeta();
    renderEditorLivePreview();
    buildEditorTimelineState();
  };
});

if ($("chk-podcast-dualcam")) {
  $("chk-podcast-dualcam").onchange = () => {
    state.opts.layout = $("chk-podcast-dualcam").checked ? "podcast" : "";
    document.querySelectorAll("#layout-pills .pill").forEach(p => p.classList.toggle("selected", p.dataset.v === state.opts.layout));
    renderEditorLivePreview();
    buildEditorTimelineState();
  };
}

if ($("ed-vol-slider")) {
  $("ed-vol-slider").oninput = () => {
    const v = Math.max(0, Math.min(100, parseInt($("ed-vol-slider").value || "100", 10)));
    const vid = $("ed-preview-video");
    if (vid) vid.volume = v / 100;
    if (_edYtPlayer && _edYtReady && typeof _edYtPlayer.setVolume === "function") {
      try { _edYtPlayer.setVolume(v); } catch {}
    }
  };
}

if ($("ed-preview-zoom")) {
  $("ed-preview-zoom").onchange = () => {
    const z = parseFloat($("ed-preview-zoom").value || "1");
    const st = $("ed-stage");
    if (st) st.style.transform = z === 1 ? "" : ("scale(" + z + ")");
  };
}

if ($("btn-ed-fullscreen")) {
  $("btn-ed-fullscreen").onclick = () => {
    const el = $("ed-preview-wrap");
    if (!el) return;
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
    else if (el.requestFullscreen) el.requestFullscreen().catch(() => {});
  };
}

if ($("btn-add-sub-row")) {
  $("btn-add-sub-row").onclick = () => {
    pushNleUndo();
    const st = Number(Math.max(0, Math.min(nle.totalDur - 0.5, nle.playheadTl)).toFixed(2));
    const en = Number(Math.min(nle.totalDur, st + 3.0).toFixed(2));
    nle.transcriptLines.push({ id: nleId("tr"), start: st, end: en, text: "Baris subtitle baru..." });
    nle.transcriptLines.sort((a, b) => a.start - b.start);
    renderEditorTranscript();
    renderNLETimeline();
  };
}

if ($("sub-font-select")) {
  $("sub-font-select").onchange = () => {
    state.opts.subFont = $("sub-font-select").value;
    renderEditorLivePreview();
  };
}

if ($("chk-ed-wm")) {
  $("chk-ed-wm").onchange = () => renderEditorLivePreview();
}

async function openEditor(i, manualClip = null) {
  state.clipIndex = i;
  state.manualClip = i === -1 ? manualClip : null;
  state.content = null;
  const c = i === -1 ? manualClip : state.clips[i];
  state.ed.clipText = c.text || c.hook || "";
  state.ed.half = 90;
  state.ed.playheadSec = c.start;
  state.ed.playFromInside = false;
  updateEditorPlayBtn(false);
  showView("editor");
  const label = i === -1 ? (ico("scissors", "ico ico-sm") + " Klip Manual") : ("Clip #" + (i + 1));
  const scoreTxt = i === -1 ? "" : (" · skor " + c.score);
  $("clip-summary").innerHTML =
    '<b class="h-ico">' + label + '</b> <span class="muted">· ' + fmt(c.start) + " → " + fmt(c.end) +
    " (" + fmtDur(c.duration) + ")" + scoreTxt + "</span>" +
    '<div class="hook">"' + esc(stripEmoji(c.hook)) + '"</div>';
  if ($("ed-breadcrumb")) {
    const pTitle = (state.info && state.info.title) ? state.info.title : "Project Aktif";
    const cLabel = i === -1 ? "Klip Manual" : ("Clip #" + (i + 1) + (c.titles && c.titles[0] ? (" — " + c.titles[0]) : ""));
    $("ed-breadcrumb").innerHTML = '<span class="bc-dim">' + esc(pTitle) + '</span> <span class="bc-dim">&rsaquo;</span> ' + esc(cLabel);
  }
  $("in-start").value = c.start;
  $("in-end").value = c.end;
  try {
    const defWm = localStorage.getItem("clipku_default_wm") || "";
    if (defWm && $("in-wmtext") && !$("in-wmtext").value.trim()) {
      $("in-wmtext").value = defWm;
      if ($("chk-ed-wm")) $("chk-ed-wm").checked = true;
    }
  } catch {}
  nle.zoomPct = 100;
  if ($("ed-zoom-slider")) $("ed-zoom-slider").value = "100";
  nle.ripple = true;
  if ($("ed-ripple-chk")) $("ed-ripple-chk").checked = true;
  nle.selected = null;
  nle.textLayers = [];
  nle.overlays = [];
  nleHistory.undo = [];
  nleHistory.redo = [];
  nle.videoSegments = [{
    id: nleId("vid"),
    sourceStart: Number(c.start),
    sourceEnd: Number(c.end),
    timelineStart: 0,
    timelineEnd: Number(Math.max(1, c.end - c.start).toFixed(3)),
    label: "Segmen 1",
  }];
  nle.playheadTl = 0;
  recalcVideoTimeline();
  initEditorTranscript(state.ed.clipText, nle.totalDur);
  renderEditorSmartClips();
  syncInspectorSelection();
  initEditorPreview(c.start);
  renderEditorTrimmer();
  try {
    const s = await api("GET", "/api/settings");
    const st = s.settings || {};
    state.opts.style = st.subtitle_style || "pill";
    state.opts.size = st.subtitle_size || "M";
    state.opts.pos = st.subtitle_position || "bottom";
    state.opts.format = st.format || "9:16";
    state.opts.quality = st.video_quality || "1080p";
    state.opts.preset = st.social_preset || "tiktok";
    state.opts.hcolor = st.highlight_color || "blue";
    $("sub-enabled").checked = st.subtitle_enabled !== false;
    const savedOffMs = Number(st.subtitle_offset_ms || 0);
    const offMs = savedOffMs !== 0 ? savedOffMs : (s.whisper_available ? 0 : -350);
    if ($("ed-sub-offset")) {
      $("ed-sub-offset").value = String(offMs);
      const secVal = (offMs / 1000).toFixed(2);
      $("ed-sub-offset-val").textContent = (offMs > 0 ? "+" : "") + secVal + " dtk";
    }
    $("pro-smart").checked = !!st.smart_crop;
    $("pro-silence").checked = !!st.silence_cut;
    $("pro-music").checked = !!st.music;
    $("smart-hint").textContent = s.cv2_available
      ? "(opencv terdeteksi)" : "(butuh: pip install opencv-python-headless)";
  } catch { /* pakai default */ }
  syncPills();
  toggleSubOpts();
  renderEditorLivePreview();
  const br = c.broll || [];
  const bp = $("broll-panel");
  if (br.length) {
    bp.classList.remove("hidden");
    $("broll-list").innerHTML = br.map(b =>
      '<a class="broll-item" target="_blank" rel="noopener" href="https://www.pexels.com/search/video/' +
      encodeURIComponent(b.keyword) + '/">' +
      '<span><span class="btime">' + fmt(b.timestamp) + "</span>" + esc(b.keyword) + "</span>" +
      ico("extLink", "ico ico-sm") + "</a>"
    ).join("");
  } else {
    bp.classList.add("hidden");
  }
  loadContent();
}
$("back-project").onclick = () => openProject(state.projectId, null);
$("sub-enabled").onchange = () => { toggleSubOpts(); renderEditorLivePreview(); };

$("in-wmimg").onchange = () => {
  const f = $("in-wmimg").files[0];
  const prev = $("wm-preview"), clr = $("btn-wmclear");
  if (!f) return;
  if (f.size > 1.5 * 1024 * 1024) { alert("Gambar watermark maksimal 1,5 MB."); $("in-wmimg").value = ""; return; }
  const rd = new FileReader();
  rd.onload = () => {
    state.wmImageData = rd.result;
    prev.src = rd.result;
    prev.classList.remove("hidden");
    clr.classList.remove("hidden");
  };
  rd.readAsDataURL(f);
};
$("btn-wmclear").onclick = () => {
  state.wmImageData = null;
  $("in-wmimg").value = "";
  $("wm-preview").classList.add("hidden");
  $("btn-wmclear").classList.add("hidden");
};
function toggleSubOpts() {
  $("sub-opts").style.display = $("sub-enabled").checked ? "" : "none";
}
if ($("ed-sub-offset")) {
  $("ed-sub-offset").oninput = () => {
    const v = parseInt($("ed-sub-offset").value || "0", 10);
    const secVal = (v / 1000).toFixed(2);
    $("ed-sub-offset-val").textContent = (v > 0 ? "+" : "") + secVal + " dtk";
  };
}

async function loadContent() {
  $("ai-loading").classList.remove("hidden");
  $("ai-content").classList.add("hidden");
  try {
    const payload = { project_id: state.projectId, clip_index: state.clipIndex };
    if (state.clipIndex === -1) {
      payload.start = parseFloat($("in-start").value);
      payload.end = parseFloat($("in-end").value);
    }
    const data = await api("POST", "/api/content", payload);
    state.content = data;
    $("content-mode").textContent = data.mode === "full" ? "Full AI" : "Lite";
    const tb = $("title-options");
    tb.innerHTML = "";
    data.titles.forEach((t, ti) => {
      const d = document.createElement("div");
      d.className = "title-opt" + (ti === data.recommended ? " selected" : "");
      d.innerHTML = esc(t) + (ti === data.recommended ? '<span class="rec-badge">Recommended</span>' : "");
      d.onclick = () => {
        tb.querySelectorAll(".title-opt").forEach(x => x.classList.remove("selected"));
        d.classList.add("selected");
        $("in-title").value = t;
      };
      tb.appendChild(d);
    });
    $("in-title").value = data.titles[data.recommended] || data.titles[0] || "";
    $("in-hook").value = stripEmoji(data.hook || "");
    $("in-caption").value = stripEmoji(data.caption || "");
    $("in-hashtags").value = (data.hashtags || []).join(", ");
    $("ai-loading").classList.add("hidden");
    $("ai-content").classList.remove("hidden");
  } catch (e) {
    $("ai-loading").textContent = "Gagal membuat konten: " + e.message;
  }
}
$("btn-regen").onclick = loadContent;

/* ---------- render ---------- */
$("btn-render").onclick = async () => {
  const s = parseFloat($("in-start").value), e = parseFloat($("in-end").value);
  if (!(s >= 0 && e - s >= 1)) { alert("Rentang waktu tidak valid (minimal 1 detik)."); return; }
  $("btn-render").disabled = true;
  hide($("render-error"));
  $("render-progress").classList.remove("hidden");
  try {
    const hashtags = $("in-hashtags").value.split(",").map(x => x.trim().replace(/^#/, "")).filter(Boolean);
    const { job_id } = await api("POST", "/api/render", {
      project_id: state.projectId, clip_index: state.clipIndex,
      title: $("in-title").value.trim(),
      start: s, end: e,
      format: state.opts.format, video_quality: state.opts.quality, crop_position: state.opts.crop,
      subtitle_enabled: $("sub-enabled").checked,
      subtitle_style: state.opts.style, subtitle_size: state.opts.size,
      subtitle_position: state.opts.pos,
      subtitle_offset_ms: $("ed-sub-offset") ? parseInt($("ed-sub-offset").value || "0", 10) : 0,
      hashtags,
      smart_crop: $("pro-smart").checked,
      silence_cut: $("pro-silence").checked,
      music: $("pro-music").checked,
      highlight_color: state.opts.hcolor,
      social_preset: state.opts.preset,
      split: state.opts.layout || null,
      bg_blur: state.opts.bg === "blur",
      watermark_text: $("in-wmtext").value.trim(),
      watermark_pos: state.opts.wmpos,
      watermark_image_data: state.wmImageData,
      timeline: buildEditorTimelineState(),
      timeline_state: buildEditorTimelineState(),
    });
    const res = await pollJob(job_id, $("render-bar"), $("render-msg"), {
      stageEl: $("render-stage"), pctEl: $("render-pct"),
    });
    showResult(res);
  } catch (err) {
    showErr($("render-error"), err.message);
  } finally {
    $("btn-render").disabled = false;
  }
};

/* ---------- result ---------- */
function showResult(res) {
  showView("result");
  const fmtVal = res.format || state.opts.format || "9:16";
  const vf = $("result-video-frame");
  if (vf) {
    vf.className = "result-video-frame " +
      (fmtVal === "1:1" ? "ratio-11" : fmtVal === "16:9" ? "ratio-169" : "ratio-916");
  }
  $("result-video").src = res.file;
  $("btn-download").href = res.file;
  const bs = $("btn-srt"), ba = $("btn-ass");
  if (res.srt) { bs.href = res.srt; bs.classList.remove("hidden"); } else bs.classList.add("hidden");
  if (res.ass) { ba.href = res.ass; ba.classList.remove("hidden"); } else ba.classList.add("hidden");
  const badges = [];
  if (res.smart_crop_applied) badges.push(ico("target", "ico ico-sm") + " Smart crop" + (res.duo_detected ? " (duo)" : ""));
  if (res.silences_cut) badges.push(ico("scissors", "ico ico-sm") + " " + res.silences_cut + " jeda dipotong");
  if (res.music) badges.push(ico("music", "ico ico-sm") + " Musik + ducking");
  $("pro-badges").innerHTML = badges.map(b => '<span class="chip">' + b + "</span>").join("");

  // Skor Viral + penjelasan
  const scoreBox = $("res-score-box");
  if (scoreBox) {
    const clipObj = state.clipIndex >= 0 ? state.clips[state.clipIndex] : state.manualClip;
    if (clipObj && state.clipIndex >= 0) {
      const scNum = Number(clipObj.score) || 0;
      const scCls = scNum >= 75 ? "score-badge" : "score-badge mid";
      const reason = clipObj.viral_reason || ((clipObj.reasons && clipObj.reasons[0]) || "");
      scoreBox.innerHTML =
        '<div class="res-score-head">' +
          '<span class="' + scCls + '">' + ico("star", "ico ico-sm") + " Skor Viral " + scNum + "</span>" +
          '<span class="cat">' + esc(clipObj.category || "Clip") + " · " + fmtVal + "</span>" +
        "</div>" +
        (reason ? '<div class="muted small">' + esc(stripEmoji(reason)) + "</div>" : "");
      scoreBox.classList.remove("hidden");
    } else {
      scoreBox.innerHTML =
        '<div class="res-score-head">' +
          '<span class="chip">' + ico("scissors", "ico ico-sm") + " Klip Manual</span>" +
          '<span class="mono muted small">' + fmtVal + "</span>" +
        "</div>";
      scoreBox.classList.remove("hidden");
    }
  }

  // 3 pilihan Judul siap klik
  const c = state.content || {};
  const titles = (c.titles || []).slice(0, 3);
  const tWrap = $("res-titles-wrap");
  const tBox = $("res-title-options");
  if (tWrap && tBox) {
    if (titles.length) {
      tWrap.classList.remove("hidden");
      tBox.innerHTML = "";
      titles.forEach((t, ti) => {
        const d = document.createElement("label");
        const isRec = ti === (c.recommended || 0);
        const isChecked = t === res.title || (!res.title && isRec);
        d.className = "title-opt" + (isChecked ? " selected" : "");
        d.innerHTML =
          '<input type="radio" name="res-title-radio"' + (isChecked ? " checked" : "") + ">" +
          '<span class="title-opt-txt">' + esc(t) + "</span>" +
          (isRec ? '<span class="rec-badge">Recommended</span>' : "");
        d.onclick = () => {
          tBox.querySelectorAll(".title-opt").forEach(x => x.classList.remove("selected"));
          d.classList.add("selected");
          const rd = d.querySelector("input");
          if (rd) rd.checked = true;
          $("res-title").value = t;
        };
        tBox.appendChild(d);
      });
    } else {
      tWrap.classList.add("hidden");
    }
  }

  $("res-title").value = res.title || titles[0] || "";
  $("res-hook").value = stripEmoji(c.hook || "");
  $("res-caption").value = stripEmoji(c.caption || "");
  $("res-hashtags").value = (c.hashtags || []).join(" ");
  $("res-desc").value = res.description || "";
}

document.querySelectorAll("[data-copy]").forEach(b => {
  b.onclick = async () => {
    const el = $(b.dataset.copy);
    try { await navigator.clipboard.writeText(el.value); b.textContent = "Tersalin"; }
    catch { el.select(); document.execCommand("copy"); b.textContent = "Tersalin"; }
    setTimeout(() => b.textContent = "Copy", 1500);
  };
});
$("btn-again").onclick = () => openProject(state.projectId, null);
$("btn-home-2").onclick = goHome;

async function triggerQuickShare(platformName, url) {
  const txt = [
    $("res-title") ? $("res-title").value : "",
    $("res-caption") ? $("res-caption").value : "",
    $("res-hashtags") ? $("res-hashtags").value : "",
  ].filter(Boolean).join("\n\n");
  try { if (txt) await navigator.clipboard.writeText(txt); } catch {}
  const toast = $("share-toast");
  if (toast) {
    toast.textContent = "Judul, caption & hashtag disalin ke clipboard. Membuka " + platformName + "...";
    toast.classList.remove("hidden");
    setTimeout(() => toast.classList.add("hidden"), 4000);
  }
  window.open(url, "_blank", "noopener");
}
if ($("btn-share-tiktok")) {
  $("btn-share-tiktok").onclick = () => triggerQuickShare("TikTok Studio", "https://www.tiktok.com/creator-center/upload");
}
if ($("btn-share-shorts")) {
  $("btn-share-shorts").onclick = () => triggerQuickShare("YouTube Studio", "https://studio.youtube.com/");
}

/* ---------- settings ---------- */
async function loadSettings() {
  try {
    const s = await api("GET", "/api/settings");
    const st = s.settings || {};
    document.querySelectorAll('input[name="ai_mode"]').forEach(r => {
      r.checked = r.value === st.ai_mode;
    });
    $("api-status").textContent = s.ai_configured
      ? (s.gemini_ok === false
          ? "Gemini bermasalah: " + (s.gemini_status || "gagal terhubung") + " (otomatis fallback ke Lite Mode)."
          : (s.gemini_status || "Terhubung") + " · model: " + s.ai_model + ". Full AI Mode aktif bila dipilih.")
      : "GEMINI_API_KEY belum diisi — aplikasi berjalan dalam Lite Mode. Isi GEMINI_API_KEY di file .env untuk Gemini Scoring.";
    $("set-style").value = st.subtitle_style;
    $("set-size").value = st.subtitle_size;
    $("set-position").value = st.subtitle_position;
    $("set-format").value = st.format;
    $("set-quality").value = st.video_quality || "1080p";
    if ($("set-sub-offset")) $("set-sub-offset").value = String(st.subtitle_offset_ms || 0);
    $("set-whisper-fb").checked = !!st.whisper_fallback;
    $("set-whisper-karaoke").checked = !!st.whisper_karaoke;
    $("whisper-status").textContent = s.whisper_available
      ? "faster-whisper terinstall."
      : "faster-whisper belum terinstall (opsional).";
    $("set-smart").checked = !!st.smart_crop;
    $("set-silence").checked = !!st.silence_cut;
    $("set-music").checked = !!st.music;
    $("set-hcolor").value = st.highlight_color || "blue";
    $("set-preset").value = st.social_preset || "tiktok";
    $("set-maxdur").value = String(st.max_duration !== undefined ? st.max_duration : 36000);
    $("cv2-status").textContent = s.cv2_available
      ? "(opencv terinstall)" : "(belum terinstall — opsional)";
    $("about-ver").textContent = "FFmpeg: " + (s.ffmpeg_ok ? s.ffmpeg_version : "tidak ditemukan");
    $("about-ver").innerHTML += "<br>Cookies manual (data/cookies.txt): " +
      (s.cookies_txt ? "<b style='color:#4ade80'>Terdeteksi</b> — dipakai otomatis" : "<span class='muted'>tidak ada</span>");
    $("cookies-status").innerHTML = s.cookies_txt
      ? "<b style='color:#4ade80'>cookies.txt sudah tersimpan</b>"
      : "<span class='muted'>belum ada cookies tersimpan</span>";
    if ($("conn-gemini")) {
      const cg = $("conn-gemini");
      if (!s.ai_configured) { cg.textContent = "Lite Mode"; cg.className = "badge"; }
      else if (s.gemini_ok === false) { cg.textContent = "Bermasalah"; cg.className = "badge warn"; }
      else { cg.textContent = "Terhubung"; cg.className = "badge ok"; }
    }
    if ($("conn-yt-api")) {
      const cy = $("conn-yt-api");
      cy.textContent = s.youtube_trend_source || (s.youtube_api_configured ? "YouTube API v3 (Resmi)" : "Fallback yt-dlp");
      cy.className = "badge " + (s.youtube_api_configured ? "ok" : "");
    }
    if ($("yt-key-hint")) {
      $("yt-key-hint").textContent = s.youtube_api_configured ? "(sudah terpasang)" : "(belum diisi)";
    }
    if ($("set-yt-api-key")) $("set-yt-api-key").value = "";
    if ($("set-wm-text")) {
      try { $("set-wm-text").value = localStorage.getItem("clipku_default_wm") || ""; } catch {}
    }
    loadEvalTable();
  } catch (e) {
    $("api-status").textContent = "Gagal memuat pengaturan.";
  }
}

async function loadEvalTable() {
  const wrap = $("eval-table-wrap");
  if (!wrap) return;
  try {
    const ev = await api("GET", "/api/eval");
    if (!ev || !ev.available || !ev.summary) {
      wrap.innerHTML = '<p class="muted small">Belum ada laporan <code>data/eval.json</code>. Jalankan <code>python eval/run_eval.py</code>.</p>';
      return;
    }
    const sm = ev.summary;
    const rows = (ev.results || []).slice(0, 8).map(r =>
      "<tr><td>" + esc(r.video_id || r.title || "-") + "</td>" +
      '<td class="mono">' + (r.top3_hit ? '<span class="badge ok">HIT</span>' : '<span class="badge warn">MISS</span>') + "</td>" +
      '<td class="mono">' + esc(r.top1_score ?? r.best_score ?? "-") + "</td></tr>"
    ).join("");
    wrap.innerHTML =
      '<div class="eval-summary-pills">' +
        '<span class="chip mono">Top-3 Hit: ' + esc(sm.top3_hit_rate_pct) + "%</span>" +
        '<span class="chip mono">Queries: ' + esc(sm.top3_hits) + "/" + esc(sm.total_queries) + "</span>" +
        '<span class="chip mono">Videos: ' + esc(sm.total_videos) + "</span>" +
      "</div>" +
      (rows
        ? '<table class="eval-table"><thead><tr><th>Fixture</th><th>Top-3</th><th>Skor</th></tr></thead><tbody>' + rows + "</tbody></table>"
        : "") +
      '<p class="muted small" style="margin-top:6px">Catatan: Evaluasi menggunakan fixture sintetis (<code>eval/dataset.json</code>) untuk regression test logika <code>find_clips</code>.</p>';
  } catch {
    wrap.innerHTML = '<p class="muted small">Gagal memuat Eval Harness.</p>';
  }
}

$("btn-cookies-save").onclick = async () => {
  const t = $("in-cookies").value.trim();
  if (!t) { $("cookies-msg").textContent = "Tempel dulu isi cookies.txt."; return; }
  try {
    const r = await api("POST", "/api/cookies", { content: t });
    $("cookies-msg").textContent = "Cookies tersimpan (" + r.size + " bytes). Coba Analisis lagi.";
    $("in-cookies").value = "";
    loadSettings();
  } catch (e) { $("cookies-msg").textContent = e.message; }
};

$("btn-cookies-del").onclick = async () => {
  try {
    await api("DELETE", "/api/cookies");
    $("cookies-msg").textContent = "Cookies dihapus.";
    loadSettings();
  } catch (e) { $("cookies-msg").textContent = e.message; }
};

$("btn-save-settings").onclick = async () => {
  const mode = document.querySelector('input[name="ai_mode"]:checked');
  try {
    const patch = {
      ai_mode: mode ? mode.value : "lite",
      subtitle_style: $("set-style").value,
      subtitle_size: $("set-size").value,
      subtitle_position: $("set-position").value,
      format: $("set-format").value,
      video_quality: $("set-quality").value,
      subtitle_offset_ms: $("set-sub-offset") ? parseInt($("set-sub-offset").value || "0", 10) : 0,
      whisper_fallback: $("set-whisper-fb").checked,
      whisper_karaoke: $("set-whisper-karaoke").checked,
      smart_crop: $("set-smart").checked,
      silence_cut: $("set-silence").checked,
      music: $("set-music").checked,
      highlight_color: $("set-hcolor").value,
      social_preset: $("set-preset").value,
      max_duration: parseInt($("set-maxdur").value, 10),
    };
    const ytKeyVal = $("set-yt-api-key") ? $("set-yt-api-key").value.trim() : "";
    if (ytKeyVal) patch.youtube_api_key = ytKeyVal;
    const savedRes = await api("POST", "/api/settings", { patch });
    if ($("conn-yt-api") && savedRes.youtube_trend_source) {
      $("conn-yt-api").textContent = savedRes.youtube_trend_source;
      $("conn-yt-api").className = "badge " + (savedRes.youtube_api_configured ? "ok" : "");
    }
    if ($("set-yt-api-key")) $("set-yt-api-key").value = "";
    if ($("set-wm-text")) {
      try { localStorage.setItem("clipku_default_wm", $("set-wm-text").value.trim()); } catch {}
    }
    $("settings-msg").textContent = "Pengaturan tersimpan.";
    setTimeout(() => $("settings-msg").textContent = "", 2500);
  } catch (e) {
    $("settings-msg").textContent = "Gagal menyimpan: " + e.message;
  }
};

$("btn-cleanup").onclick = async () => {
  if (!confirm("Hapus file sementara (cache download)? Project & pengaturan tetap aman.")) return;
  try {
    const r = await api("POST", "/api/cleanup", { confirm: true });
    $("cleanup-msg").textContent = "Dihapus " + r.deleted + " file (" + r.freed_mb + " MB).";
  } catch (e) {
    $("cleanup-msg").textContent = "Gagal: " + e.message;
  }
};

/* ---------- M6: Kompilasi Short ---------- */
const compState = {
  searchResults: [],
  items: [], // { video_id, url, title, thumbnail, duration, start, end }
};

function fmtViews(n) {
  n = Number(n) || 0;
  if (n >= 1000000) return (n / 1000000).toFixed(1).replace(/\.0$/, "") + " jt";
  if (n >= 1000) return Math.round(n / 1000) + " rb";
  return n + " views";
}

function fmtMMSS(sec) {
  sec = Math.max(0, Math.round(Number(sec) || 0));
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return String(m).padStart(2, "0") + ":" + String(s).padStart(2, "0");
}

function compClipDur(it) {
  const s = Math.max(0, Number(it.start) || 0);
  const e = it.end != null && it.end !== "" ? Number(it.end) : Number(it.duration) || 0;
  return Math.max(0, e - s);
}

function addCompItem(item) {
  hide($("comp-error"));
  if (compState.items.length >= 10) {
    showErr($("comp-error"), "Maksimal 10 klip per kompilasi.");
    return false;
  }
  const dur = Math.max(1, Math.round(Number(item.duration) || 0));
  if (dur > 60) {
    showErr($("comp-error"), "Klip \"" + (item.title || item.url) + "\" berdurasi " + dur + " dtk (maksimal 60 detik per klip Short).");
    return false;
  }
  compState.items.push({
    video_id: item.video_id || "",
    url: item.url,
    title: item.title || item.url,
    thumbnail: item.thumbnail || (item.video_id ? "https://i.ytimg.com/vi/" + item.video_id + "/hqdefault.jpg" : ""),
    duration: dur,
    start: 0,
    end: dur,
  });
  renderCompList();
  renderCompSearchGrid();
  return true;
}

function renderCompSearchGrid() {
  const grid = $("comp-search-results");
  if (!compState.searchResults.length) {
    grid.classList.add("hidden");
    grid.innerHTML = "";
    return;
  }
  grid.classList.remove("hidden");
  grid.innerHTML = "";
  const addedUrls = new Set(compState.items.map(x => x.video_id || x.url));
  compState.searchResults.forEach(r => {
    const card = document.createElement("div");
    card.className = "comp-res-card";
    const isLong = r.duration > 60;
    const isAdded = addedUrls.has(r.video_id) || addedUrls.has(r.url);
    card.innerHTML =
      '<div class="comp-res-thumb">' +
        '<img src="' + esc(r.thumbnail) + '" alt="" loading="lazy" onerror="this.style.display=\'none\'">' +
        '<span class="comp-res-dur">' + fmtMMSS(r.duration) + "</span>" +
      "</div>" +
      '<div class="comp-res-body">' +
        '<div class="comp-res-title">' + esc(r.title) + "</div>" +
        '<div class="comp-res-meta">' + esc(r.channel) + " · " + fmtViews(r.view_count) + "</div>" +
      "</div>" +
      '<div class="comp-res-foot">' +
        '<button type="button" class="' + (isAdded ? "ghost sm" : "primary sm") + '">' +
          (isLong ? "> 60 dtk" : (isAdded ? ico("check", "ico ico-sm") + " Ditambahkan" : ico("plus", "ico ico-sm") + " Tambah")) +
        "</button>" +
      "</div>";
    const btn = card.querySelector("button");
    if (isLong) {
      btn.disabled = true;
      btn.title = "Melebihi batas 60 detik per klip Short";
    } else {
      btn.onclick = () => addCompItem(r);
    }
    grid.appendChild(card);
  });
}

function updateCompCounter() {
  const totalSec = compState.items.reduce((acc, it) => acc + compClipDur(it), 0);
  $("comp-counter").textContent = compState.items.length + " klip • total " + fmtMMSS(totalSec) + " (maks 10:00)";
  $("comp-long-info").classList.toggle("hidden", totalSec <= 180);
}

function renderCompList() {
  const box = $("comp-list");
  updateCompCounter();
  if (!compState.items.length) {
    box.innerHTML = '<p class="muted small comp-empty">Belum ada klip dipilih. Cari Short di atas atau tempel link untuk mulai menyusun kompilasi.</p>';
    return;
  }
  box.innerHTML = "";
  compState.items.forEach((it, idx) => {
    const row = document.createElement("div");
    row.className = "comp-item";
    row.innerHTML =
      '<span class="comp-item-idx">' + (idx + 1) + "</span>" +
      '<img class="comp-item-thumb" src="' + esc(it.thumbnail) + '" alt="" onerror="this.style.display=\'none\'">' +
      '<div class="comp-item-info">' +
        '<div class="comp-item-title">' + esc(it.title) + "</div>" +
        '<div class="comp-item-sub mono">Durasi asli: ' + fmtMMSS(it.duration) + " · Pakai: " + fmtMMSS(compClipDur(it)) + "</div>" +
      "</div>" +
      '<div class="comp-item-trim">' +
        '<span>Trim</span>' +
        '<input type="number" class="comp-st" min="0" max="' + it.duration + '" step="0.5" value="' + it.start + '" aria-label="Mulai detik">' +
        '<span>-</span>' +
        '<input type="number" class="comp-en" min="0.5" max="' + it.duration + '" step="0.5" value="' + it.end + '" aria-label="Selesai detik">' +
      "</div>" +
      '<div class="comp-item-actions">' +
        '<button type="button" class="ghost sm comp-up" title="Naik">' + ico("chevronUp", "ico ico-sm") + "</button>" +
        '<button type="button" class="ghost sm comp-dn" title="Turun">' + ico("chevronDown", "ico ico-sm") + "</button>" +
        '<button type="button" class="ghost sm comp-rm" title="Hapus">' + ico("trash", "ico ico-sm") + "</button>" +
      "</div>";
    const stIn = row.querySelector(".comp-st");
    const enIn = row.querySelector(".comp-en");
    const syncTrim = () => {
      let s = Math.max(0, Math.min(it.duration - 0.5, parseFloat(stIn.value) || 0));
      let e = Math.max(s + 0.5, Math.min(it.duration, parseFloat(enIn.value) || it.duration));
      if (e - s > 60) e = s + 60;
      it.start = Math.round(s * 10) / 10;
      it.end = Math.round(e * 10) / 10;
      row.querySelector(".comp-item-sub").textContent =
        "Durasi asli: " + fmtMMSS(it.duration) + " · Pakai: " + fmtMMSS(compClipDur(it));
      updateCompCounter();
    };
    stIn.onchange = syncTrim;
    enIn.onchange = syncTrim;
    const upBtn = row.querySelector(".comp-up");
    const dnBtn = row.querySelector(".comp-dn");
    upBtn.disabled = idx === 0;
    dnBtn.disabled = idx === compState.items.length - 1;
    upBtn.onclick = () => {
      if (idx > 0) {
        [compState.items[idx - 1], compState.items[idx]] = [compState.items[idx], compState.items[idx - 1]];
        renderCompList();
      }
    };
    dnBtn.onclick = () => {
      if (idx < compState.items.length - 1) {
        [compState.items[idx + 1], compState.items[idx]] = [compState.items[idx], compState.items[idx + 1]];
        renderCompList();
      }
    };
    row.querySelector(".comp-rm").onclick = () => {
      compState.items.splice(idx, 1);
      renderCompList();
      renderCompSearchGrid();
    };
    box.appendChild(row);
  });
}

async function runCompSearch(query) {
  const q = (query || "").trim();
  hide($("comp-search-error"));
  if (!q) return showErr($("comp-search-error"), "Masukkan kata kunci pencarian dulu ya.");
  $("btn-comp-search").disabled = true;
  $("comp-search-status").textContent = "Mencari Short \"" + q + "\"...";
  $("comp-search-status").classList.remove("hidden");
  try {
    const data = await api("POST", "/api/search-shorts", { q, max_results: 12 });
    compState.searchResults = data.results || [];
    const shortCount = compState.searchResults.filter(x => x.duration <= 60).length;
    $("comp-search-status").textContent = compState.searchResults.length
      ? "Ditemukan " + compState.searchResults.length + " hasil (" + shortCount + " Short <= 60 dtk)."
      : "Tidak ada hasil yang cocok. Coba kata kunci lain.";
    renderCompSearchGrid();
  } catch (e) {
    hide($("comp-search-status"));
    showErr($("comp-search-error"), e.message);
  } finally {
    $("btn-comp-search").disabled = false;
  }
}

$("btn-comp-search").onclick = () => runCompSearch($("comp-search-q").value);
$("comp-search-q").addEventListener("keydown", e => {
  if (e.key === "Enter") { e.preventDefault(); runCompSearch($("comp-search-q").value); }
});
document.querySelectorAll(".comp-chip").forEach(ch => {
  ch.onclick = () => {
    $("comp-search-q").value = ch.dataset.q;
    runCompSearch(ch.dataset.q);
  };
});

$("btn-comp-add-links").onclick = async () => {
  hide($("comp-paste-error"));
  hide($("comp-error"));
  const raw = ($("comp-paste-urls").value || "").split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  if (!raw.length) return showErr($("comp-paste-error"), "Tempel minimal 1 link YouTube terlebih dahulu.");
  if (compState.items.length + raw.length > 10) {
    return showErr($("comp-paste-error"), "Total maksimal 10 klip dalam satu kompilasi.");
  }
  for (const u of raw) {
    if (!isSupportedVideoUrl(u)) {
      return showErr($("comp-paste-error"), "Link tidak valid (harus YouTube, TikTok, atau Instagram): " + u);
    }
  }
  $("btn-comp-add-links").disabled = true;
  $("comp-paste-status").textContent = "Memeriksa " + raw.length + " link...";
  $("comp-paste-status").classList.remove("hidden");
  const failed = [];
  const remaining = [];
  for (const u of raw) {
    try {
      const { info } = await api("POST", "/api/info", { url: u });
      const dur = Number(info.duration) || 0;
      if (dur <= 0) {
        failed.push(u + " (durasi tidak terbaca)");
        remaining.push(u);
      } else if (dur > 60.5) {
        failed.push((info.title || u) + " (" + Math.round(dur) + " dtk > maks 60 dtk)");
        remaining.push(u);
      } else {
        addCompItem({
          video_id: info.id,
          url: u,
          title: info.title || u,
          thumbnail: info.thumbnail || ("https://i.ytimg.com/vi/" + info.id + "/hqdefault.jpg"),
          duration: dur,
        });
      }
    } catch (e) {
      failed.push(u + " (" + e.message + ")");
      remaining.push(u);
    }
  }
  $("btn-comp-add-links").disabled = false;
  hide($("comp-paste-status"));
  $("comp-paste-urls").value = remaining.join("\n");
  if (failed.length) {
    showErr($("comp-paste-error"), "Sebagian link dilewati: " + failed.join("; "));
  }
};

function showCompResult(res) {
  $("comp-result-title").textContent = res.title || "Kompilasi Short";
  $("comp-result-meta").textContent =
    (res.width || 1080) + "x" + (res.height || 1920) + " · " +
    fmtMMSS(res.duration || 0) + " · " + (res.n_clips || compState.items.length) + " klip";
  const dl = res.download_url || ("/api/download/" + encodeURIComponent(res.file));
  $("comp-result-video").src = dl;
  $("comp-download").href = dl;
  $("comp-download").setAttribute("download", res.file || "compilation.mp4");
  $("comp-result").classList.remove("hidden");
}

async function openCompilationProject(pid) {
  goHome();
  switchSourceTab("compilation");
  try {
    const data = await api("GET", "/api/projects/" + pid);
    const r = (data.renders || [])[0];
    if (r && r.file) {
      showCompResult({
        title: data.info && data.info.title || r.title,
        file: r.file,
        duration: data.info && data.info.duration || r.end,
        width: 1080,
        height: 1920,
        n_clips: "-",
      });
      $("panel-compilation").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  } catch (e) {
    showErr($("comp-error"), e.message);
  }
}

$("btn-comp-merge").onclick = async () => {
  hide($("comp-error"));
  hide($("comp-result"));
  if (!compState.items.length) {
    return showErr($("comp-error"), "Tambahkan minimal 1 klip Short sebelum menggabungkan.");
  }
  $("btn-comp-merge").disabled = true;
  $("comp-progress").classList.remove("hidden");
  $("comp-bar").style.width = "3%";
  $("comp-msg").textContent = "Memulai kompilasi...";
  try {
    const payload = {
      title: ($("comp-title").value || "").trim() || "Kompilasi Short",
      items: compState.items.map(it => ({ url: it.url, start: it.start, end: it.end })),
    };
    const { job_id } = await api("POST", "/api/compilation", payload);
    const res = await pollJob(job_id, $("comp-bar"), $("comp-msg"), {
      stageEl: $("comp-stage"), pctEl: $("comp-pct"),
    });
    showCompResult(res);
    loadProjects();
  } catch (e) {
    showErr($("comp-error"), e.message);
  } finally {
    $("btn-comp-merge").disabled = false;
  }
};

/* ---------- M7: Album / Loop + Musik ---------- */
const albState = {
  visType: "video", // "video" | "image" | "youtube"
  visFileId: null,
  visFileName: "",
  format: "16:9",
  tracks: [], // { audio_id, title, duration }
};

function updateAlbVisMode(vt) {
  albState.visType = vt;
  albState.visFileId = null;
  document.querySelectorAll("#alb-vis-tabs .pill").forEach(b => b.classList.toggle("selected", b.dataset.vt === vt));
  const upWrap = $("alb-vis-upload-wrap");
  const ytWrap = $("alb-vis-yt-wrap");
  const fIn = $("alb-vis-file");
  fIn.value = "";
  if (vt === "youtube") {
    upWrap.classList.add("hidden");
    ytWrap.classList.remove("hidden");
  } else {
    ytWrap.classList.add("hidden");
    upWrap.classList.remove("hidden");
    if (vt === "image") {
      fIn.setAttribute("accept", "image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp");
      $("alb-vis-status").textContent = "Pilih gambar cover album (JPG/PNG/WEBP) — akan diberi efek slow zoom halus.";
    } else {
      fIn.setAttribute("accept", "video/mp4,video/quicktime,.mp4,.mov");
      $("alb-vis-status").textContent = "Pilih video pendek 5–60 detik (MP4/MOV) yang akan di-loop sepanjang album.";
    }
  }
}

document.querySelectorAll("#alb-vis-tabs .pill").forEach(b => {
  b.onclick = () => updateAlbVisMode(b.dataset.vt);
});

$("alb-vis-file").onchange = async () => {
  const f = $("alb-vis-file").files[0];
  hide($("alb-error"));
  if (!f) return;
  $("alb-vis-status").textContent = "Mengupload visual \"" + f.name + "\"...";
  try {
    const fd = new FormData();
    fd.append("file", f);
    const r = await fetch("/api/album/visual", { method: "POST", body: fd });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(apiErrorMessage(j, r.status));
    albState.visFileId = j.file_id;
    albState.visFileName = f.name;
    $("alb-vis-status").textContent = "Siap: " + f.name + (j.duration > 0 ? " (" + fmtMMSS(j.duration) + ")" : " (gambar cover)");
  } catch (e) {
    albState.visFileId = null;
    $("alb-vis-status").textContent = "Gagal upload visual.";
    showErr($("alb-error"), e.message);
  }
};

document.querySelectorAll("#alb-format-pills .pill").forEach(b => {
  b.onclick = () => {
    albState.format = b.dataset.fmt;
    document.querySelectorAll("#alb-format-pills .pill").forEach(x => x.classList.toggle("selected", x === b));
  };
});

function updateAlbCounter() {
  const tot = albState.tracks.reduce((a, t) => a + (Number(t.duration) || 0), 0);
  $("alb-counter").textContent = albState.tracks.length + " lagu • total " + fmtMMSS(tot);
}

function renderAlbTracks() {
  const box = $("alb-track-list");
  updateAlbCounter();
  if (!albState.tracks.length) {
    box.innerHTML = '<p class="muted small comp-empty">Belum ada lagu diunggah. Klik tombol di atas untuk menambah lagu (bisa pilih banyak sekaligus).</p>';
    return;
  }
  box.innerHTML = "";
  albState.tracks.forEach((tr, idx) => {
    const row = document.createElement("div");
    row.className = "comp-item";
    row.innerHTML =
      '<span class="comp-item-idx">' + (idx + 1) + "</span>" +
      '<div class="comp-item-info">' +
        '<div class="comp-item-title">' + esc(tr.title) + "</div>" +
        '<div class="comp-item-sub mono">Durasi: ' + fmtMMSS(tr.duration) + "</div>" +
      "</div>" +
      '<div class="comp-item-actions">' +
        '<button type="button" class="ghost sm alb-up" title="Naik">' + ico("chevronUp", "ico ico-sm") + "</button>" +
        '<button type="button" class="ghost sm alb-dn" title="Turun">' + ico("chevronDown", "ico ico-sm") + "</button>" +
        '<button type="button" class="ghost sm alb-rm" title="Hapus">' + ico("trash", "ico ico-sm") + "</button>" +
      "</div>";
    const up = row.querySelector(".alb-up");
    const dn = row.querySelector(".alb-dn");
    up.disabled = idx === 0;
    dn.disabled = idx === albState.tracks.length - 1;
    up.onclick = () => {
      if (idx > 0) {
        [albState.tracks[idx - 1], albState.tracks[idx]] = [albState.tracks[idx], albState.tracks[idx - 1]];
        renderAlbTracks();
      }
    };
    dn.onclick = () => {
      if (idx < albState.tracks.length - 1) {
        [albState.tracks[idx + 1], albState.tracks[idx]] = [albState.tracks[idx], albState.tracks[idx + 1]];
        renderAlbTracks();
      }
    };
    row.querySelector(".alb-rm").onclick = () => {
      albState.tracks.splice(idx, 1);
      renderAlbTracks();
    };
    box.appendChild(row);
  });
}

$("btn-alb-add-audio").onclick = () => $("alb-audio-files").click();
$("alb-audio-files").onchange = async () => {
  const files = Array.from($("alb-audio-files").files || []);
  if (!files.length) return;
  hide($("alb-error"));
  if (albState.tracks.length + files.length > 10) {
    showErr($("alb-error"), "Maksimal 10 lagu dalam satu album.");
    $("alb-audio-files").value = "";
    return;
  }
  $("btn-alb-add-audio").disabled = true;
  for (let i = 0; i < files.length; i++) {
    const f = files[i];
    $("alb-audio-status").textContent = "Mengupload lagu " + (i + 1) + "/" + files.length + ": " + f.name + "...";
    try {
      const fd = new FormData();
      fd.append("file", f);
      const r = await fetch("/api/album/audio", { method: "POST", body: fd });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(apiErrorMessage(j, r.status));
      albState.tracks.push({ audio_id: j.audio_id, title: j.title, duration: j.duration });
      renderAlbTracks();
    } catch (e) {
      showErr($("alb-error"), f.name + ": " + e.message);
    }
  }
  $("alb-audio-status").textContent = "";
  $("btn-alb-add-audio").disabled = false;
  $("alb-audio-files").value = "";
};

function showAlbResult(res) {
  $("alb-result-title").textContent = res.title || "Full Album Musik";
  $("alb-result-meta").textContent =
    (res.width || 1920) + "x" + (res.height || 1080) + " · " +
    fmtMMSS(res.duration || 0) + " · " + (res.n_tracks || albState.tracks.length) + " lagu";
  $("alb-result-media").classList.toggle("portrait", res.format === "9:16" || (res.height > res.width));
  const dlMp4 = res.download_url || ("/api/download/" + encodeURIComponent(res.file));
  const tlFile = res.tracklist_file || (res.file ? res.file.replace(/\.mp4$/i, "_tracklist.txt") : "tracklist.txt");
  const dlTxt = res.tracklist_url || ("/api/download/" + encodeURIComponent(tlFile));
  $("alb-result-video").src = dlMp4;
  $("alb-download-mp4").href = dlMp4;
  $("alb-download-mp4").setAttribute("download", res.file || "album.mp4");
  $("alb-download-txt").href = dlTxt;
  $("alb-download-txt").setAttribute("download", tlFile);
  $("alb-result").classList.remove("hidden");
}

async function openAlbumProject(pid) {
  goHome();
  switchSourceTab("album");
  try {
    const data = await api("GET", "/api/projects/" + pid);
    const r = (data.renders || [])[0];
    if (r && r.file) {
      showAlbResult({
        title: (data.info && data.info.title) || r.title,
        file: r.file,
        format: r.format || "16:9",
        duration: (data.info && data.info.duration) || r.end,
        width: r.format === "9:16" ? 1080 : 1920,
        height: r.format === "9:16" ? 1920 : 1080,
        n_tracks: "-",
      });
      $("panel-album").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  } catch (e) {
    showErr($("alb-error"), e.message);
  }
}

$("btn-alb-render").onclick = async () => {
  hide($("alb-error"));
  hide($("alb-result"));
  if (!albState.tracks.length) {
    return showErr($("alb-error"), "Tambahkan minimal 1 lagu terlebih dahulu.");
  }
  const visual = { type: albState.visType };
  if (albState.visType === "youtube") {
    const u = ($("alb-vis-url").value || "").trim();
    if (!u) return showErr($("alb-error"), "Tempel link YouTube visual terlebih dahulu.");
    visual.url = u;
  } else {
    if (!albState.visFileId) return showErr($("alb-error"), "Upload file visual (video atau gambar cover) terlebih dahulu.");
    visual.file_id = albState.visFileId;
  }

  $("btn-alb-render").disabled = true;
  $("alb-progress").classList.remove("hidden");
  $("alb-bar").style.width = "4%";
  $("alb-msg").textContent = "Memulai render album...";
  try {
    const payload = {
      visual,
      tracks: albState.tracks.map(t => ({ audio_id: t.audio_id, title: t.title })),
      title: ($("alb-title").value || "").trim() || "Full Album Musik",
      format: albState.format,
      crossfade: $("alb-crossfade").checked,
      show_titles: $("alb-show-titles").checked,
    };
    const { job_id } = await api("POST", "/api/album", payload);
    const res = await pollJob(job_id, $("alb-bar"), $("alb-msg"), {
      stageEl: $("alb-stage"), pctEl: $("alb-pct"),
    });
    showAlbResult(res);
    loadProjects();
  } catch (e) {
    showErr($("alb-error"), e.message);
  } finally {
    $("btn-alb-render").disabled = false;
  }
};

/* ---------- M8a: Visual Viral Video Radar + Trending Topik + Ide Konten IG ---------- */
const trState = {
  country: "ID",
  category: "all",
  platform: "all",
  loaded: false,
  viralVideos: [],
  topics: [],
  items: [],
  lastIgText: "",
};

const TR_PLAT_LABEL = {
  youtube: "YouTube",
  youtube_shorts: "Shorts",
  tiktok: "TikTok",
  instagram_reels: "IG Reels",
};

const TR_CAT_LABEL = {
  all: "Semua",
  politics: "Politik",
  finance: "Keuangan",
  national: "Nasional",
  entertainment: "Hiburan",
  sports: "Olahraga",
  technology: "Teknologi",
};

function copyTextBtn(btn, text) {
  navigator.clipboard.writeText(text).then(() => {
    const prev = btn.textContent;
    btn.textContent = "Tersalin";
    setTimeout(() => { btn.textContent = prev; }, 1600);
  }).catch(() => {});
}

function renderTrendingSources(st, ytMode) {
  const bar = $("tr-sources-bar");
  const g = st.google || {};
  const yt = st.youtube || {};
  const tt = st.tiktok || {};
  const ig = st.instagram_reels || {};
  const x = st.x || {};
  const xCls = x.status === "ok" ? "ok" : "warn";
  const xMsg = x.message || "Butuh API key X";
  if ($("tr-yt-mode-badge")) $("tr-yt-mode-badge").textContent = ytMode || yt.mode || "Fallback yt-dlp";
  bar.innerHTML =
    '<span class="tr-src-pill ' + (yt.count > 0 ? "ok" : "") + '">YouTube &amp; Shorts: ' + (yt.count || 0) + " video</span>" +
    '<span class="tr-src-pill ' + (tt.count > 0 ? "ok" : "") + '">TikTok: ' + (tt.count || 0) + "</span>" +
    '<span class="tr-src-pill ' + (ig.count > 0 ? "ok" : "") + '">IG Reels: ' + (ig.count || 0) + "</span>" +
    '<span class="tr-src-pill ' + (g.count > 0 ? "ok" : "") + '">Google Trends: ' + (g.count || 0) + " berita</span>" +
    '<span class="tr-src-pill ' + xCls + '">X: ' + esc(xMsg) + "</span>";
}

function renderViralVideoGrid() {
  const vidSec = $("tr-video-section");
  const newsSec = $("tr-news-section");
  const grid = $("tr-video-grid");
  if (!grid) return;

  const plat = trState.platform || "all";
  if (vidSec) vidSec.classList.toggle("hidden", plat === "news");
  if (newsSec) newsSec.classList.toggle("hidden", plat !== "all" && plat !== "news");
  if (plat === "news") return;

  const list = plat === "all"
    ? trState.viralVideos
    : trState.viralVideos.filter(v => v.platform === plat);

  if (!list.length) {
    grid.innerHTML = '<p class="muted small comp-empty">Belum ada video untuk filter platform ini. Coba klik Refresh atau pilih Semua Video.</p>';
    return;
  }

  grid.innerHTML = "";
  list.forEach(v => {
    const card = document.createElement("div");
    card.className = "vv-card";
    const pLbl = TR_PLAT_LABEL[v.platform] || "Video";
    const thumbHtml = v.thumbnail
      ? '<img src="' + esc(v.thumbnail) + '" alt="" loading="lazy" onerror="this.style.display=\'none\'">'
      : '<div class="vv-thumb-fallback">' + ico("film", "ico ico-lg") + "<span>" + esc(pLbl) + "</span></div>";
    const canPlay = Boolean(v.embed_url || (!v.is_reference && v.url));
    const canComp = !v.is_reference && (Number(v.duration) || 0) > 0 && Number(v.duration) <= 60;

    card.innerHTML =
      '<div class="vv-thumb-wrap">' +
        thumbHtml +
        '<span class="vv-plat-badge p-' + esc(v.platform) + '">' + esc(pLbl) + "</span>" +
        '<span class="vv-stats-badge">' + esc(v.views_text || "Populer") + " • " + esc(v.duration_text || "0:30") + "</span>" +
        (canPlay ? '<button type="button" class="vv-play-btn" title="Putar Preview">' + ico("play", "ico") + "</button>" : "") +
      "</div>" +
      '<div class="vv-body">' +
        '<div class="vv-title" title="' + esc(v.title) + '">' + esc(v.title) + "</div>" +
        '<div class="vv-meta">' + esc(v.channel || pLbl) + " · " + esc(v.published_at || "") + "</div>" +
        '<div class="vv-actions">' +
          (v.is_reference
            ? '<a class="primary sm vv-btn-cut" href="' + esc(safeUrl(v.url)) + '" target="_blank" rel="noopener noreferrer">Buka Tagar ' + esc(pLbl) + "</a>"
            : '<button type="button" class="primary sm vv-btn-cut">' + ico("scissors", "ico ico-sm") + " Potong / Analisis Klip</button>") +
          (canComp ? '<button type="button" class="ghost sm vv-btn-comp">+ Kompilasi</button>' : "") +
          '<button type="button" class="ghost sm vv-btn-ig" title="Buat Ide IG">' + ico("lightbulb", "ico ico-sm") + " Ide IG</button>" +
        "</div>" +
      "</div>";

    const playBtn = card.querySelector(".vv-play-btn");
    if (playBtn) {
      playBtn.onclick = async () => {
        const wrap = card.querySelector(".vv-thumb-wrap");
        let embed = v.embed_url || "";
        if (!embed && v.url) {
          try {
            const pr = await api("POST", "/api/trending/preview-stream", { url: v.url });
            embed = pr.embed_url || "";
          } catch {}
        }
        embed = safeUrl(embed) === "#" ? "" : embed;
        if (!embed) {
          if (safeUrl(v.url) !== "#") window.open(safeUrl(v.url), "_blank", "noopener");
          return;
        }
        const box = document.createElement("div");
        box.className = "vv-player-box";
        box.innerHTML =
          '<iframe src="' + esc(embed) + '" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe>' +
          '<button type="button" class="vv-player-close">Tutup</button>';
        box.querySelector(".vv-player-close").onclick = () => box.remove();
        wrap.appendChild(box);
      };
    }

    const cutBtn = card.querySelector(".vv-btn-cut");
    if (cutBtn && !v.is_reference) {
      cutBtn.onclick = () => {
        switchSourceTab("youtube");
        setActiveSidebar("nav-dashboard");
        if ($("url")) $("url").value = v.url;
        if ($("btn-fetch")) $("btn-fetch").click();
        window.scrollTo({ top: 0, behavior: "smooth" });
      };
    }

    const compBtn = card.querySelector(".vv-btn-comp");
    if (compBtn) {
      compBtn.onclick = () => {
        switchSourceTab("compilation");
        setActiveSidebar("nav-compilation");
        if (typeof addCompItem === "function") {
          addCompItem({
            video_id: v.video_id || v.id,
            url: v.url,
            title: v.title,
            thumbnail: v.thumbnail,
            duration: Number(v.duration) || 30,
          });
        } else if ($("comp-paste-urls")) {
          $("comp-paste-urls").value = v.url;
          if ($("btn-comp-add-links")) $("btn-comp-add-links").click();
        }
      };
    }

    const igBtn = card.querySelector(".vv-btn-ig");
    if (igBtn) {
      igBtn.onclick = () => {
        generateIgFromTopic({
          topic: v.title,
          category: v.category || "entertainment",
          published_at: v.published_at,
          related_articles: [{ title: v.title, media: pLbl + " · " + (v.channel || ""), url: v.url, date: v.published_at }],
        }, igBtn);
      };
    }

    grid.appendChild(card);
  });
}

document.querySelectorAll("#tr-platform-tabs .pill").forEach(b => {
  b.onclick = () => {
    trState.platform = b.dataset.plat || "all";
    document.querySelectorAll("#tr-platform-tabs .pill").forEach(x => x.classList.toggle("selected", x === b));
    renderViralVideoGrid();
  };
});

function renderTrendingList(items) {
  const box = $("tr-list");
  if (!items.length) {
    box.innerHTML = '<p class="muted small comp-empty">Belum ada topik trending untuk filter ini. Coba kategori lain atau klik Refresh.</p>';
    return;
  }
  box.innerHTML = "";
  items.forEach(item => {
    const card = document.createElement("div");
    card.className = "tr-card";
    const isYt = item.source === "YouTube";
    const artsHtml = (item.related_articles || []).slice(0, 2).map(a =>
      '<a class="tr-art-link" href="' + esc(safeUrl(a.url)) + '" target="_blank" rel="noopener noreferrer" title="' + esc(a.title) + '">' +
        esc(a.media || "Sumber") + " (" + esc(a.date || item.published_at) + "): " + esc(a.title) +
      "</a>"
    ).join("");
    card.innerHTML =
      '<div class="tr-card-head">' +
        '<div class="tr-badges">' +
          '<span class="tr-src-badge ' + (isYt ? "yt" : "") + '">' + esc(item.source) + "</span>" +
          '<span class="badge">' + esc(TR_CAT_LABEL[item.category] || item.category) + "</span>" +
        "</div>" +
        '<span class="mono muted small">' + esc(item.traffic_or_views || "") + "</span>" +
      "</div>" +
      '<div class="tr-card-title">' + esc(item.topic) + "</div>" +
      '<div class="tr-card-meta">' + esc(item.published_at || "") + "</div>" +
      (artsHtml ? '<div class="tr-articles">' + artsHtml + "</div>" : "") +
      '<div class="tr-card-actions">' +
        '<button type="button" class="primary sm tr-btn-ig">Buat Ide IG</button>' +
        '<button type="button" class="ghost sm tr-btn-fact">Buat Video Fakta</button>' +
        '<button type="button" class="ghost sm tr-btn-find">Cari videonya</button>' +
      "</div>";
    card.querySelector(".tr-btn-ig").onclick = () => generateIgFromTopic(item, card.querySelector(".tr-btn-ig"));
    card.querySelector(".tr-btn-fact").onclick = () => openFactBuilder(item);
    card.querySelector(".tr-btn-find").onclick = () => {
      switchSourceTab("compilation");
      $("comp-search-q").value = item.topic;
      runCompSearch(item.topic);
    };
    box.appendChild(card);
  });
}

async function loadTrending(refresh = false) {
  hide($("tr-error"));
  $("tr-status").textContent = "Memuat topik trending (" + trState.country + " · " + (TR_CAT_LABEL[trState.category] || trState.category) + ")...";
  $("tr-status").classList.remove("hidden");
  $("btn-tr-refresh").disabled = true;
  try {
    const qs = new URLSearchParams({
      country: trState.country,
      category: trState.category,
      refresh: refresh ? "true" : "false",
    });
    const data = await api("GET", "/api/trending?" + qs.toString());
    trState.loaded = true;
    trState.viralVideos = data.viral_videos || [];
    trState.topics = data.trending_topics || data.items || [];
    trState.items = data.items || [];
    renderTrendingSources(data.sources_status || {}, data.youtube_source);
    renderViralVideoGrid();
    renderTrendingList(trState.topics);
    $("tr-status").textContent =
      "Diperbarui " + (data.fetched_at || "") +
      (data.cached ? " (dari cache 1 jam)" : "") +
      " · " + trState.viralVideos.length + " video viral · " + trState.topics.length + " berita Google Trends";
  } catch (e) {
    hide($("tr-status"));
    showErr($("tr-error"), e.message);
  } finally {
    $("btn-tr-refresh").disabled = false;
  }
}

$("tr-country").onchange = () => {
  trState.country = $("tr-country").value;
  loadTrending(false);
};
document.querySelectorAll("#tr-cat-pills .pill").forEach(b => {
  b.onclick = () => {
    trState.category = b.dataset.cat;
    document.querySelectorAll("#tr-cat-pills .pill").forEach(x => x.classList.toggle("selected", x === b));
    loadTrending(false);
  };
});
$("btn-tr-refresh").onclick = () => loadTrending(true);

$("btn-tr-threads").onclick = async () => {
  const q = ($("tr-threads-q").value || "").trim();
  const box = $("tr-threads-res");
  hide($("tr-error"));
  if (!q) return showErr($("tr-error"), "Masukkan kata kunci topik Threads dulu ya.");
  $("btn-tr-threads").disabled = true;
  try {
    const data = await api("GET", "/api/trending/threads?q=" + encodeURIComponent(q));
    box.classList.remove("hidden");
    const rows = (data.items || []).map(it =>
      '<div class="tr-thread-row">' +
        '<span>' + esc(it.snippet) + ' <span class="muted">(' + esc(it.author) + " · " + esc(it.date) + ")</span></span>" +
        '<a href="' + esc(safeUrl(it.url)) + '" target="_blank" rel="noopener noreferrer">Buka</a>' +
      "</div>"
    ).join("");
    box.innerHTML =
      '<div class="muted small">' + esc(data.note || "") + ' · <a href="' + esc(safeUrl(data.threads_search_url)) + '" target="_blank" rel="noopener noreferrer" style="color:var(--sky)">Cari langsung di Threads</a></div>' +
      rows;
  } catch (e) {
    showErr($("tr-error"), e.message);
  } finally {
    $("btn-tr-threads").disabled = false;
  }
};

async function generateIgFromTopic(item, btn) {
  hide($("tr-error"));
  const orig = btn.textContent;
  btn.disabled = true;
  btn.textContent = "Menyusun...";
  try {
    const res = await api("POST", "/api/trending/generate-ig", {
      topic: item.topic,
      category: item.category,
      articles: item.related_articles || [],
    });
    const reel = res.reel_script || {};
    const reelTxt =
      "HOOK:\n" + (reel.hook || "") + "\n\nPOIN INTI:\n" +
      (reel.points || []).map((p, i) => (i + 1) + ". " + p).join("\n") +
      "\n\nCTA:\n" + (reel.cta || "");
    const carTxt = (res.carousel || []).map(s => "Slide " + s.slide + ": " + s.title + "\n" + s.body).join("\n\n");
    const capTxt = res.caption || "";
    trState.lastIgText = "=== SCRIPT REEL 30 DETIK ===\n" + reelTxt + "\n\n=== CAROUSEL 5 SLIDE ===\n" + carTxt + "\n\n=== CAPTION INSTAGRAM ===\n" + capTxt;

    $("tr-ig-mode").textContent = res.mode === "lite" ? "Lite Template" : ("AI: " + res.mode);
    $("tr-ig-topic").textContent = res.topic || item.topic;

    const slidesHtml = (res.carousel || []).map(s =>
      '<div class="tr-slide-item"><b>Slide ' + s.slide + " — " + esc(s.title) + '</b><div class="muted" style="margin-top:3px">' + esc(s.body) + "</div></div>"
    ).join("");
    const srcHtml = (res.sources_used || []).map(s =>
      '<div>• <a href="' + esc(safeUrl(s.url)) + '" target="_blank" rel="noopener noreferrer" style="color:var(--sky)">' +
        esc(s.media) + " (" + esc(s.date) + "): " + esc(s.title) + "</a></div>"
    ).join("") || '<div class="muted small">Belum ada artikel sumber terlampir — verifikasi sumber resmi sebelum posting.</div>';

    $("tr-ig-body").innerHTML =
      '<div class="tr-ig-block">' +
        '<div class="tr-ig-block-head"><h4>Script Reel 30 Detik</h4><button type="button" class="ghost sm" id="cp-reel">Copy</button></div>' +
        '<pre class="tr-ig-pre">' + esc(reelTxt) + "</pre>" +
      "</div>" +
      '<div class="tr-ig-block">' +
        '<div class="tr-ig-block-head"><h4>Carousel 5 Slide</h4><button type="button" class="ghost sm" id="cp-car">Copy</button></div>' +
        '<div class="tr-slide-list">' + slidesHtml + "</div>" +
      "</div>" +
      '<div class="tr-ig-block">' +
        '<div class="tr-ig-block-head"><h4>Caption + Hashtag</h4><button type="button" class="ghost sm" id="cp-cap">Copy</button></div>' +
        '<pre class="tr-ig-pre">' + esc(capTxt) + "</pre>" +
      "</div>" +
      '<div class="tr-ig-block">' +
        '<div class="tr-ig-block-head"><h4>Sumber &amp; Tanggal Rujukan</h4></div>' +
        '<div class="small">' + srcHtml + "</div>" +
      "</div>";

    $("cp-reel").onclick = () => copyTextBtn($("cp-reel"), reelTxt);
    $("cp-car").onclick = () => copyTextBtn($("cp-car"), carTxt);
    $("cp-cap").onclick = () => copyTextBtn($("cp-cap"), capTxt);
    $("tr-ig-panel").classList.remove("hidden");
    $("tr-ig-panel").scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (e) {
    showErr($("tr-error"), e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = orig;
  }
}

$("btn-tr-ig-copy-all").onclick = () => copyTextBtn($("btn-tr-ig-copy-all"), trState.lastIgText);
$("btn-tr-ig-close").onclick = () => hide($("tr-ig-panel"));

/* ---------- M8b: Builder Video Fakta ---------- */
const fvState = {
  topicItem: null,
  footageResults: [],
  selectedFootage: null, // { download_url, media_type, source_platform, license_label, title }
  segments: [], // { type, text, source_label, duration, og_image_url, screenshot_file_id }
};

function renderFactSegments() {
  const box = $("fv-seg-list");
  if (!fvState.segments.length) {
    box.innerHTML = '<p class="muted small comp-empty">Belum ada segmen. Klik "Ambil Kartu Headline & Fakta" atau "+ Tambah Segmen Fakta".</p>';
    return;
  }
  box.innerHTML = "";
  fvState.segments.forEach((seg, idx) => {
    const el = document.createElement("div");
    el.className = "fv-seg-card";
    const lbl = seg.type === "headline" ? "HEADLINE" : (seg.type === "screenshot" ? "SCREENSHOT" : "FAKTA #" + (idx + 1));
    el.innerHTML =
      '<div class="fv-seg-top">' +
        '<span class="badge">' + lbl + (seg.screenshot_file_id ? " (Lokal)" : "") + "</span>" +
        '<button type="button" class="ghost sm fv-seg-rm" title="Hapus segmen">' + ico("trash", "ico ico-sm") + "</button>" +
      "</div>" +
      '<textarea rows="2" class="fv-seg-txt" placeholder="Teks headline atau poin fakta...">' + esc(seg.text || "") + "</textarea>" +
      '<input type="text" class="fv-seg-src" value="' + esc(seg.source_label || "") + '" placeholder="Label Sumber wajib (mis. Sumber: Kompas, 6 Des 2026)">';
    el.querySelector(".fv-seg-txt").oninput = e => { seg.text = e.target.value; };
    el.querySelector(".fv-seg-src").oninput = e => { seg.source_label = e.target.value; };
    el.querySelector(".fv-seg-rm").onclick = () => {
      fvState.segments.splice(idx, 1);
      renderFactSegments();
    };
    box.appendChild(el);
  });
}

function renderFactFootageGrid() {
  const grid = $("fv-bg-grid");
  if (!fvState.footageResults.length) {
    grid.classList.add("hidden");
    grid.innerHTML = "";
    return;
  }
  grid.classList.remove("hidden");
  grid.innerHTML = "";
  fvState.footageResults.forEach(r => {
    const card = document.createElement("div");
    const isSel = fvState.selectedFootage && fvState.selectedFootage.download_url === r.download_url;
    card.className = "fv-bg-card" + (isSel ? " selected" : "");
    card.innerHTML =
      '<img src="' + esc(r.preview_url) + '" alt="" loading="lazy" onerror="this.style.display=\'none\'">' +
      '<span class="fv-lic-badge">' + esc(r.source_platform + " · " + r.license_label) + "</span>" +
      '<div class="fv-bg-info">' + esc(r.title) + "</div>";
    card.onclick = () => {
      fvState.selectedFootage = r;
      $("fv-bg-selected").textContent = "Dipilih: " + r.title + " (" + r.source_platform + " · " + r.license_label + ")";
      renderFactFootageGrid();
    };
    grid.appendChild(card);
  });
}

async function searchFactFootage(query) {
  const q = (query || "").trim();
  hide($("fv-error"));
  if (!q) return showErr($("fv-error"), "Masukkan kata kunci footage latar dulu ya.");
  $("btn-fv-bg-search").disabled = true;
  $("fv-bg-selected").textContent = "Mencari footage bebas lisensi \"" + q + "\"...";
  try {
    const data = await api("POST", "/api/trending/footage", { q, orientation: "portrait" });
    fvState.footageResults = data.results || [];
    if (fvState.footageResults.length && !fvState.selectedFootage) {
      fvState.selectedFootage = fvState.footageResults[0];
    }
    $("fv-bg-selected").textContent = fvState.selectedFootage
      ? "Dipilih: " + fvState.selectedFootage.title + " (" + fvState.selectedFootage.source_platform + " · " + fvState.selectedFootage.license_label + ")"
      : "Tidak ada footage ditemukan; memakai kanvas studio gelap.";
    renderFactFootageGrid();
  } catch (e) {
    showErr($("fv-error"), e.message);
  } finally {
    $("btn-fv-bg-search").disabled = false;
  }
}

async function extractFactsForBuilder(item) {
  const art = (item.related_articles || [])[0] || {};
  $("btn-fv-extract").disabled = true;
  $("fv-extract-status").textContent = "Mengambil headline & fakta dari artikel...";
  try {
    const res = await api("POST", "/api/trending/extract-facts", {
      url: art.url || "",
      title: art.title || item.topic,
      media: art.media || item.source || "",
      date: art.date || item.published_at || "",
    });
    $("fv-extract-status").textContent = res.status_label || "";
    const hl = res.headline || {};
    const srcLbl = res.source_label || ("Sumber: " + (hl.media || "Media Publik") + ", " + (hl.date || ""));
    const newSegs = [{
      type: "headline",
      text: hl.title || item.topic,
      source_label: srcLbl,
      duration: 5.0,
      og_image_url: hl.og_image || "",
      screenshot_file_id: "",
    }];
    if (res.facts && res.facts.length) {
      res.facts.slice(0, 3).forEach(f => {
        newSegs.push({
          type: "fact",
          text: f,
          source_label: srcLbl,
          duration: 5.0,
          og_image_url: "",
          screenshot_file_id: "",
        });
      });
    } else {
      newSegs.push({
        type: "fact",
        text: "Belum terverifikasi / artikel tidak dapat diakses — sunting dengan fakta resmi sebelum render.",
        source_label: srcLbl,
        duration: 5.0,
        og_image_url: "",
        screenshot_file_id: "",
      });
    }
    fvState.segments = newSegs;
    renderFactSegments();
  } catch (e) {
    $("fv-extract-status").textContent = "Gagal mengekstrak: " + e.message;
  } finally {
    $("btn-fv-extract").disabled = false;
  }
}

function openFactBuilder(item) {
  fvState.topicItem = item;
  fvState.selectedFootage = null;
  fvState.footageResults = [];
  hide($("fv-error"));
  hide($("fv-result"));
  hide($("fv-progress"));
  $("fv-topic-title").textContent = "Video Fakta: " + item.topic;
  $("fv-title").value = item.topic;
  $("fv-bg-q").value = item.topic;
  const art = (item.related_articles || [])[0] || {};
  const srcLbl = "Sumber: " + (art.media || item.source || "Media Publik") + ", " + (art.date || item.published_at || "");
  fvState.segments = [{
    type: "headline",
    text: art.title || item.topic,
    source_label: srcLbl,
    duration: 5.0,
    og_image_url: "",
    screenshot_file_id: "",
  }];
  renderFactSegments();
  $("tr-fact-panel").classList.remove("hidden");
  $("tr-fact-panel").scrollIntoView({ behavior: "smooth", block: "nearest" });
  searchFactFootage(item.topic);
  if (art.url) extractFactsForBuilder(item);
}

$("btn-fv-close").onclick = () => hide($("tr-fact-panel"));
$("btn-fv-bg-search").onclick = () => searchFactFootage($("fv-bg-q").value);
$("btn-fv-extract").onclick = () => fvState.topicItem && extractFactsForBuilder(fvState.topicItem);
$("btn-fv-add-seg").onclick = () => {
  if (fvState.segments.length >= 8) return showErr($("fv-error"), "Maksimal 8 segmen per Video Fakta.");
  const art = (fvState.topicItem && fvState.topicItem.related_articles && fvState.topicItem.related_articles[0]) || {};
  const srcLbl = "Sumber: " + (art.media || "Media Publik") + ", " + (art.date || "");
  fvState.segments.push({ type: "fact", text: "", source_label: srcLbl, duration: 5.0, og_image_url: "", screenshot_file_id: "" });
  renderFactSegments();
};

$("btn-fv-add-scr").onclick = async () => {
  hide($("fv-error"));
  const f = $("fv-scr-file").files[0];
  const lbl = ($("fv-scr-label").value || "").trim();
  if (!f) return showErr($("fv-error"), "Pilih file screenshot (JPG/PNG/WEBP) dulu ya.");
  if (!lbl) return showErr($("fv-error"), "Label sumber wajib diisi (mis. Sumber: Kompas, 6 Des 2026).");
  $("btn-fv-add-scr").disabled = true;
  try {
    const fd = new FormData();
    fd.append("file", f);
    fd.append("source_label", lbl);
    const r = await fetch("/api/trending/screenshot", { method: "POST", body: fd });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(apiErrorMessage(j, r.status));
    fvState.segments.push({
      type: "screenshot",
      text: ($("fv-title").value || "").trim() || "Bukti Sumber Berita",
      source_label: j.source_label,
      duration: 5.0,
      og_image_url: "",
      screenshot_file_id: j.file_id,
    });
    $("fv-scr-file").value = "";
    renderFactSegments();
  } catch (e) {
    showErr($("fv-error"), e.message);
  } finally {
    $("btn-fv-add-scr").disabled = false;
  }
};

function showFactResult(res) {
  $("fv-result-title").textContent = res.title || "Video Fakta";
  $("fv-result-meta").textContent =
    (res.width || 1080) + "x" + (res.height || 1920) + " · " +
    fmtMMSS(res.duration || 0) + " · " + (res.n_segments || fvState.segments.length) + " segmen";
  const dl = res.download_url || ("/api/download/" + encodeURIComponent(res.file));
  $("fv-result-video").src = dl;
  $("fv-download-mp4").href = dl;
  $("fv-download-mp4").setAttribute("download", res.file || "fact_video.mp4");
  $("fv-result").classList.remove("hidden");
}

async function openFactProject(pid) {
  goHome();
  switchSourceTab("trending");
  try {
    const data = await api("GET", "/api/projects/" + pid);
    const r = (data.renders || [])[0];
    if (r && r.file) {
      $("tr-fact-panel").classList.remove("hidden");
      showFactResult({
        title: (data.info && data.info.title) || r.title,
        file: r.file,
        duration: (data.info && data.info.duration) || r.end,
        width: 1080,
        height: 1920,
        n_segments: "-",
      });
      $("tr-fact-panel").scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  } catch (e) {
    showErr($("fv-error"), e.message);
  }
}

$("btn-fv-render").onclick = async () => {
  hide($("fv-error"));
  hide($("fv-result"));
  if (!fvState.segments.length) return showErr($("fv-error"), "Tambahkan minimal 1 segmen fakta atau headline.");
  const bg = fvState.selectedFootage;
  const payload = {
    title: ($("fv-title").value || "").trim() || "Video Fakta",
    segments: fvState.segments.map(s => ({
      type: s.type,
      text: s.text,
      source_label: s.source_label,
      duration: s.duration || 5.0,
      og_image_url: s.og_image_url || "",
      screenshot_file_id: s.screenshot_file_id || "",
      footage_url: bg ? bg.download_url : "",
      footage_type: bg ? bg.media_type : "image",
      source_platform: bg ? bg.source_platform : "",
      license_label: bg ? bg.license_label : "",
    })),
  };
  $("btn-fv-render").disabled = true;
  $("fv-progress").classList.remove("hidden");
  $("fv-bar").style.width = "4%";
  $("fv-msg").textContent = "Memulai render Video Fakta...";
  try {
    const { job_id } = await api("POST", "/api/trending/render-video", payload);
    const res = await pollJob(job_id, $("fv-bar"), $("fv-msg"), {
      stageEl: $("fv-stage"), pctEl: $("fv-pct"),
    });
    showFactResult(res);
    loadProjects();
  } catch (e) {
    showErr($("fv-error"), e.message);
  } finally {
    $("btn-fv-render").disabled = false;
  }
};

/* ---------- utils ---------- */
function showErr(el, msg) {
  el.innerHTML = ico("alert", "ico ico-sm") + " " + esc(stripEmoji(msg));
  el.classList.remove("hidden");
}
function hide(el) { el.classList.add("hidden"); }

goHome();
