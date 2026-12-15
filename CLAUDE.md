# CLAUDE.md — ClipKu AI v3.0 (clipper-tool)

Tool lokal untuk memotong video panjang (YouTube/TikTok/IG/upload MP4-MOV) menjadi klip 9:16 bersubtitle.
Stack: FastAPI + yt-dlp + FFmpeg + (opsional) faster-whisper/OpenCV + Gemini via `urllib`. Frontend Vanilla JS tanpa build step.
Hasil audit terakhir: lihat `AUDIT-CLAUDE.md` (ID temuan F01–F25, **ditutup 2026-12-15**; status akhir di §7).
Masih terbuka (sengaja ditunda, butuh persetujuan pemilik): F16 (duplikasi rerank/offset), F24 (upload sinkron),
sisa F17 (endpoint `/api/render-nle` yang tidak dipakai frontend).

## ⛔ Scope freeze (berlaku sampai rilis portofolio v3.0)

- **Tidak ada fitur baru.** Jangan menambah endpoint, halaman, mode, setting, atau milestone baru.
- Pekerjaan yang boleh: memperbaiki bug, keamanan, keandalan, pesan error/UX pada fitur yang **sudah ada**, kebersihan repo, test, dokumentasi.
- Jangan rewrite framework (tetap FastAPI + Vanilla JS), jangan hapus fitur yang ada, jangan ganti library inti.
- Setiap perbaikan harus bisa ditelusuri ke ID temuan di `AUDIT-CLAUDE.md` dan perlu persetujuan pemilik repo sebelum dikerjakan.

## Cara menjalankan

```bat
:: Windows (sekali klik) — butuh Python 3.10+ dan FFmpeg di PATH
run.bat                       :: buat .venv, pip install, uvicorn 127.0.0.1:8000
```

```bash
# Linux/macOS
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt opencv-python-headless
./run.sh                      # HOST/PORT bisa dioverride lewat env
# Docker
docker compose up --build     # publish ke 127.0.0.1:8000 saja; buka ke LAN hanya sengaja (README §5C)
```

- Opsional: `.env` (salin dari `.env.example`) untuk `GEMINI_API_KEY` → FULL AI mode. Tanpa itu = LITE mode.
- Opsional: `pip install opencv-python-headless` (Smart Crop), `pip install faster-whisper` (Whisper/karaoke).
- Mode Demo 1-Klik (`POST /api/demo`) tidak butuh internet — pakai ini untuk cek alur inti cepat.

### Test & eval

```bash
.venv\Scripts\python -m unittest discover -s tests -p "test_*.py"
.venv\Scripts\python eval/run_eval.py          # LITE; harus: Top-3 95.0%, IoU 0.843
```

`run_eval.py` **menimpa `data/eval.json`** (ter-track git, minimal `generated_at` berubah). Jalankan hanya di
clone/salinan repo dan pastikan cwd memang clone sebelum menjalankannya; di repo asli kembalikan dengan
`git checkout -- data/eval.json`.
Dari shell otomatis yang memasang `NoDefaultCurrentDirectoryInExePath=1`, panggil `run.bat` dengan path lengkap
(`cmd /c "<repo>\run.bat"`), bukan `cmd /c run.bat`.

Test terisolasi (AUDIT-F05): `tests/_isolation.py` mengarahkan `CLIPKU_DATA_DIR` ke folder temp
(berisi salinan `data/eval.json`) dan menghapusnya saat selesai, jadi aman dijalankan di repo asli.
**Setiap file test baru wajib** `from tests import _isolation` sebelum `from app import ...`
(dijaga oleh `tests/test_isolation.py`).

## Struktur folder

```
app/
  main.py       # semua endpoint FastAPI, request models, fungsi job do_*, SSE /api/jobs/{id}/events
  pipeline.py   # yt-dlp, ffprobe/ffmpeg, caption parser, smart crop, render (clip/NLE/album/fakta/kompilasi)
  stt.py        # SpeechToTextService: caption → whisper (opsional) → "audio+heatmap"
  analyzer.py   # find_clips, skor viral 4 faktor, judul/hook/deskripsi LITE
  ai.py         # Gemini (header X-goog-api-key) + fallback OpenAI-compatible; gagal → None → LITE
  subtitles.py  # ASS/SRT builder (gaya, karaoke, zona aman)
  db.py         # SQLite data/clipku.db (projects, renders) + migrasi aditif di init_db()
  config.py     # loader .env (stdlib), data/settings.json + validasi, service_status()
  trending.py   # radar trending / threads / footage / extract-facts (M8)
static/         # index.html, app.js (SPA), style.css — disajikan di "/"
fonts/          # font .ttf yang dibundel untuk ASS & drawtext (jangan dihapus)
tests/          # unittest; jalankan semua lewat `unittest discover` (README §8), jangan per file
eval/           # run_eval.py + dataset.json (fixture sintetis)
data/           # RUNTIME, di-.gitignore kecuali data/eval.json. Berisi unduhan, wav, caption,
                # hasil render, uploads/, models/, clipku.db, settings.json, cookies.txt
```

Alur inti: `POST /api/analyze` → job `do_analyze` → `db.save_project` → `POST /api/render` → job `do_render`
→ `data/<file>.mp4` → `GET /api/download/<file>`. Progress via SSE, fallback polling `GET /api/jobs/{id}`.

### Kontrak API untuk rombak UI: titik crop manual (`crop_x`, EVAL-10 R1)

Disetujui pemilik repo sebagai pengecualian scope freeze, supaya UI baru bisa menggeser jendela crop.

- **Request** `POST /api/render` dan `POST /api/render-nle` (`RenderReq`): field opsional `crop_x: float | null`.
  - `crop_x` = titik **tengah** jendela crop, sebagai pecahan lebar video **sumber**: `0.0` paling kiri,
    `0.5` tengah, `1.0` paling kanan. Jendela selalu dijepit agar tetap di dalam frame (`0.0` = jendela menempel
    tepi kiri).
  - Diisi → Smart Crop **dilewati**, posisi ini dipakai untuk seluruh klip (statis, tanpa zoom).
  - `null`/tidak dikirim → perilaku otomatis lama (Smart Crop bila aktif, selain itu `crop_position`).
  - Hanya berlaku untuk format `9:16` tanpa `split`/`bg_blur`. Format `1:1`/`16:9` dan tata letak split/blur
    mengabaikannya.
  - Nilai di luar `0.0..1.0`, NaN, atau Infinity → **HTTP 400** dengan pesan yang menyebut `crop_x`.
- **Hasil job render** (`GET /api/jobs/{id}` → `result`) menambah:
  - `crop_mode`: `"manual"` (crop_x dipakai), `"smart"` (Smart Crop dipakai), atau `"auto"` (crop tengah/posisi).
  - `crop_x`: nilai yang dikirim, atau `null`.
  - `smart_crop_applied` tetap ada; bernilai `false` bila `crop_mode` = `"manual"`.
- Test: `tests/test_crop_x_eval_r1.py`. Jangan ubah nama/arti field ini tanpa mengubah UI dan test sekaligus.

## Konvensi kode yang sudah ada (ikuti, jangan diubah gayanya)

- **Bahasa:** pesan untuk pengguna, docstring, dan komentar dalam Bahasa Indonesia santai ("...dulu ya").
  Error yang ditampilkan ke user harus bisa ditindaklanjuti (lihat `friendly_error` di `main.py`).
- **Stdlib-first:** HTTP pakai `urllib`, `.env` di-parse manual. Jangan menambah dependency baru
  tanpa persetujuan (requirements wajib hanya fastapi, uvicorn, python-multipart, yt-dlp, numpy).
- **Job pattern:** endpoint sinkron → `jid = new_job(type)` → `executor.submit(do_x, jid, ...)` → return
  `{"job_id": jid}`. Di dalam job: `setp(jid, pct, msg, stage=...)`, akhiri dengan
  `jobs[jid].update(status="done", stage="done", progress=100, result={...})` atau `fail(jid, msg)`.
  Seluruh body `do_*` dibungkus `try/except Exception → fail(jid, friendly_error(e, "..."))`.
- **Validasi request:** model Pydantic di `main.py`; validasi awal di endpoint → `HTTPException(400, "pesan")`.
- **File:** selalu lewat `pipeline.DATA`; nama file berbasis `vid` (`{vid}.wav`, `{vid}.cap.{lang}.{ext}`,
  `{vid}_{h}p.mp4`, `{vid}_clipN_...mp4`). Upload tambahan di `data/uploads/` dengan id `aud_/vis_/scr_` + hex.
  Hapus file hanya lewat `_safe_unlink_in_data`.
- **FFmpeg/subprocess:** selalu list argumen lewat `pipeline.sh([...])` — **tidak pernah** `shell=True`.
  Path di dalam filtergraph di-escape dengan `_ff_path`, teks dengan `_ff_text` atau `textfile=`.
- **Settings:** key baru tidak boleh ditambah (scope freeze). Semua patch lewat `config.validate_settings_patch`.
- **DB:** perubahan skema hanya aditif lewat `ALTER TABLE ... ADD COLUMN` di `db.init_db()`.
- **Frontend:** `$()` = `getElementById`; semua data server yang masuk `innerHTML` **wajib** lewat `esc()`;
  panggilan API lewat `api(method, path, body)`; progress job lewat `pollJob(...)`. Tidak ada framework/bundler.
- **Test:** gaya `unittest`, file `tests/test_*.py`, menambahkan root repo ke `sys.path`, lalu
  `from tests import _isolation` sebelum import `app`.
- **Path data:** hanya lewat `config.DATA` (alias `pipeline.DATA`); jangan menghitung `BASE / "data"` sendiri.

## Jangan diubah / jangan dilakukan

- **Jangan pernah membaca, mencetak, mengedit, atau meng-commit `.env`, `data/settings.json`,
  `data/cookies.txt`, atau API key apa pun.** Untuk uji, pakai key/cookie dummy di salinan repo.
- Jangan mengirim API key ke frontend: `/api/settings` harus tetap mengembalikan `youtube_api_key: ""`.
- Jangan menghapus atau mengosongkan `data/` milik pemilik repo (berisi ±3,6 GB cache & riwayat).
  Jangan memanggil `/api/cleanup` terhadap `data/` asli; test hanya lewat `tests/_isolation.py`.
- Jangan mengubah path/shape endpoint `/api/*` yang dipakai `static/app.js` tanpa mengubah keduanya sekaligus.
- Jangan mengubah formula skor (`0.40 LLM + 0.25 heatmap + 0.20 audio + 0.15 hook`), `eval/dataset.json`,
  atau `data/eval.json` — angka README bergantung padanya. Bila logika `analyzer.find_clips` tersentuh,
  jalankan `eval/run_eval.py` dan pastikan angkanya tidak turun.
- Jangan mengubah bind default `run.bat`/`run.sh` dari `127.0.0.1` (ada test-nya).
- Jangan menghapus `fonts/` (dipakai ASS & drawtext) atau `data/eval.json` (di-track git).
- Hati-hati dengan `auto_sync_github.ps1`: bila berjalan, ia `git add -A` + `git push` otomatis setiap
  perubahan. Pastikan skrip ini **mati** sebelum mengedit file apa pun.
