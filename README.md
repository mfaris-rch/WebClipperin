# ✂️ ClipKu AI v3.0 — Local-First AI Shorts Clipper

> Ubah video panjang (podcast, edukasi, live gaming) menjadi klip vertikal 9:16 siap upload ke TikTok / Reels / YouTube Shorts — dengan **skor viral 4 faktor yang bisa dijelaskan (Gemini 4 Hydrogen)**, **Smart Crop pembicara aktif**, **subtitle karaoke Box Kata ala CapCut**, **upload MP4/MOV sendiri**, **Batch Render Top-3 + live SSE**, dan **eval harness terukur**. 100% lokal, gratis, tanpa watermark paksa.

<!-- Ganti path di bawah dengan rekaman demo GIF 30 detik setelah direkam -->
<!-- ![ClipKu AI v3 Demo](docs/demo-30s.gif) -->

---

## 1. Masalah yang Diselesaikan

Kreator video panjang (podcast 1–5 jam, kuliah, VOD live gaming) sering harus membayar \$12–\$16/bulan untuk clipper SaaS (OpusClip, Vizard, Submagic) hanya untuk mencari momen terbaik, memotong 9:16, dan menambah subtitle karaoke — itu pun sering ada watermark di paket gratis dan file kedaluwarsa dalam 3 hari.

**ClipKu AI v3.0** menyelesaikan ini secara **local-first**:
- **Gratis & privat:** semua download/upload, ekstraksi audio, deteksi pembicara aktif, dan render FFmpeg berjalan di mesin lokal atau Docker.
- **Skor yang bisa dijelaskan (bukan kotak hitam):** setiap clip menampilkan rincian skor 4 faktor (`40% LLM + 25% Heatmap + 20% Audio + 15% Hook kalimat pertama`) + alasan 1 kalimat berbahasa Indonesia.
- **Bebas blokir YouTube:** mendukung **Upload MP4/MOV langsung (maks 2 GB)** selain link YouTube, plus **Mode Demo 1-Klik**.

---

## 2. Arsitektur

```text
Browser (static/index.html + app.js + style.css — Vanilla JS, tanpa framework)
  │  REST API + SSE (EventSource /api/jobs/{id}/events)
  ▼
FastAPI Server (app/main.py)
  ├─ In-process Job Queue (ThreadPoolExecutor) + SQLite History (app/db.py)
  ├─ Media Pipeline (app/pipeline.py)
  │    ├─ Input: Upload MP4/MOV (POST /api/upload) | Link YouTube (yt-dlp + 1080p range) | Demo 1-Klik
  │    ├─ STT (app/stt.py): Subtitle lokal / Caption YouTube / faster-whisper opsional / Audio+Heatmap fallback
  │    ├─ Smart Crop Active Speaker (OpenCV 4/5 motion-centroid + dynamic FFmpeg crop)
  │    └─ Render FFmpeg 1080p: 9:16 / 1:1 / 16:9, split-screen gaming, blur bg, silence cut, musik ducking, watermark
  ├─ Scoring Engine (app/analyzer.py + app/ai.py)
  │    ├─ Sentence-aware boundary snapping (mulai & akhir kalimat utuh, tidak memotong tengah kalimat)
  │    ├─ Gemini 4 Hydrogen (Google AI Studio via GEMINI_API_KEY, stdlib urllib) + fallback LITE otomatis
  │    └─ Formula: viral_score = 0.40*LLM + 0.25*heatmap + 0.20*audio_energy + 0.15*hook_kalimat_pertama
  └─ Subtitle Engine (app/subtitles.py)
       └─ ASS & SRT export — 6 gaya termasuk Box Kata (CapCut), Pop Viral (Hormozi), Highlight karaoke, 8 warna
```

---

## 3. Fitur Utama (v3.0 + Seluruh Fitur v2.3.4 Pro)

- **Gemini 4 Hydrogen Viral Scoring:** skor 0–100 dari 4 faktor transparan + alasan 1 kalimat + hook kalimat pertama + fallback otomatis ke **LITE Mode** bila `GEMINI_API_KEY` kosong atau gagal.
- **Upload MP4/MOV Sendiri (`POST /api/upload`):** dukung file hingga 2 GB + lampiran opsional `.srt`/`.vtt` + centang izin pemrosesan.
- **Batch Render Top-3 + Live SSE Progress:** tombol **⚡ Render Top 3** merender 3 clip terbaik secara berurutan dengan live stage (`queued → transcribing → scoring → rendering → done / failed`) via `GET /api/jobs/{job_id}/events`.
- **Klip Manual + Klik Heatmap:** potong rentang menit/detik sendiri (`MM:SS` / `HH:MM:SS`) atau klik langsung grafik heatmap YouTube, lengkap dengan pratinjau transkrip.
- **Subtitle Ala CapCut (6 Gaya, 8 Warna):** **🟦 Box Kata (CapCut)**, **⚡ Pop Viral (Hormozi)**, Highlight karaoke per-kata, Bold, Clean, Minimal + zona aman TikTok / Reels / Shorts + export `.srt` & `.ass`.
- **Smart Crop Pembicara Aktif:** melacak pembicara yang sedang aktif bergerak/berbicara (mendukung podcast 2 orang tampak samping) secara dinamis sepanjang klip.
- **Fitur Pro Lainnya:** HD 1080p (download rentang cepat untuk video >30 menit), batas durasi hingga 10 jam / tanpa batas, split-screen gaming, latar blur 9:16, potong jeda hening >1,2 dtk sinkron A/V, musik latar + auto-ducking, watermark teks/logo, saran B-Roll Pexels, dan Mode Demo 1-Klik.

---

## 4. Tech Stack

| Layer | Teknologi |
|---|---|
| Backend API & SSE | Python 3.10+, FastAPI, Uvicorn, Pydantic |
| Media & Rendering | FFmpeg / FFprobe, `yt-dlp`, OpenCV headless (Smart Crop) |
| AI & Transkrip | Google Gemini 4 Hydrogen (`generativelanguage.googleapis.com` via `urllib`), `faster-whisper` (opsional) |
| Storage | SQLite (`data/clipku.db`), filesystem lokal (`data/`) |
| Frontend | HTML5, CSS3 (Dark Editorial), Vanilla JavaScript (`EventSource`) |
| Packaging | Docker + Docker Compose, `run.bat` (Windows), `run.sh` (Linux/Mac) |

---

## 5. Cara Menjalankan

### A. Windows (1-Klik)
Pastikan **Python 3.10+** dan **FFmpeg** sudah terinstall di PATH:
1. *(Opsional untuk mode Gemini)* Salin `.env.example` menjadi `.env`, isi `GEMINI_API_KEY=...` dari Google AI Studio. Tanpa `.env`, aplikasi tetap berjalan normal di **LITE Mode**.
2. Double-click **`run.bat`** → buka **http://localhost:8000**.

`run.bat` membuat `.venv`, memasang `requirements.txt`, lalu memasang **OpenCV** (`opencv-python-headless`)
untuk **Smart Crop** (aktif secara default). Kalau pemasangan OpenCV gagal (misalnya offline), jendela
`run.bat` menampilkan `[PERINGATAN]`, server tetap jalan, dan video di-crop ke tengah. Untuk memperbaikinya, jalankan
`.venv\Scripts\pip install opencv-python-headless` lalu buka ulang `run.bat`. Peringatan serupa
muncul bila FFmpeg tidak ada di PATH (`winget install Gyan.FFmpeg`).

### B. Linux / macOS
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt opencv-python-headless
./run.sh
```

### C. Docker (tanpa install Python / FFmpeg manual)
```bash
docker compose up --build
```
Lalu buka **http://localhost:8000**. File hasil render dan database tersimpan di `./data`.

Secara default port hanya di-bind ke `127.0.0.1`, jadi aplikasi **hanya bisa dibuka dari komputer ini**.
ClipKu tidak punya login: siapa pun yang bisa membuka port ini bisa memakai API key, mengubah Pengaturan,
merender, dan menghapus riwayat. Kalau memang sengaja ingin membukanya ke perangkat lain di jaringan
lokal (misalnya HP di Wi-Fi yang sama), ubah baris port di `docker-compose.yml`:

```yaml
    ports:
      - "8000:8000"          # semua antarmuka (LAN); atau "192.168.1.10:8000:8000" untuk satu IP saja
```

lalu jalankan ulang `docker compose up -d`. Lakukan ini hanya di jaringan yang kamu percaya (bukan Wi-Fi
publik), dan kembalikan ke `"127.0.0.1:8000:8000"` setelah selesai.

### D. Fitur Opsional Tambahan
- Subtitle karaoke presisi dari audio tanpa caption YouTube: `pip install faster-whisper`

---

## 6. Endpoint API Utama

| Method & Path | Fungsi |
|---|---|
| `POST /api/upload` | Upload MP4/MOV (maks 2 GB) + opsional `.srt`/`.vtt`, return `job_id` |
| `POST /api/analyze` | Analisis link YouTube, return `job_id` |
| `POST /api/demo` | Jalankan Mode Demo 1-Klik (video contoh 74 dtk + subtitle + heatmap) |
| `GET /api/jobs/{job_id}/events` | SSE live progress (`queued → transcribing → scoring → rendering → done/failed`) |
| `POST /api/jobs/{job_id}/render-top3` | Batch render 3 clip terbaik sekaligus |
| `POST /api/render` | Render 1 clip (rekomendasi atau manual `clip_index=-1`) |
| `GET /api/projects/{pid}/excerpt` | Pratinjau transkrip & saran B-Roll untuk rentang klip manual |
| `DELETE /api/renders/{rid}` | Hapus satu hasil render dari riwayat & disk |
| `GET /api/eval` | Ringkasan hasil evaluasi (dibaca langsung dari `data/eval.json`) |

---

## 7. Evaluasi (Benchmark 10 Video Sintetis / 20 Pertanyaan Momen)

> **Catatan Transparansi Dataset:** Pengujian `eval/dataset.json` menggunakan **fixture sintetis** (transkrip dan sinyal audio/heatmap buatan untuk *regression test* logika `find_clips`), **bukan** video YouTube nyata.

Evaluasi dijalankan menggunakan harness reproduktif di [`eval/run_eval.py`](eval/run_eval.py) terhadap 10 fixture video sintetis berdurasi 5,5 menit dengan 20 pertanyaan momen ground-truth (termasuk 4 momen halus tanpa lonjakan heatmap dan segmen pengecoh). Kriteria hit: overlap `>= 10,0 detik` atau `IoU >= 0,30` terhadap Top-3 clip.

| Mode Eval | Video / Query | Top-1 Hit Rate | Top-3 Hit Rate | Mean Best IoU | Mean Overlap |
|---|---|---|---|---|---|
| **LITE (4-factor heuristic)** | 10 / 20 | **50,0%** (10/20)* | **95,0%** (19/20) | **0,843** | **34,7 dtk** |

*\*Setiap video memiliki 2 momen ground-truth, sehingga batas maksimum teoritis Top-1 adalah 10/20 (50,0%) — artinya rekomendasi #1 tepat mengenai salah satu momen target pada 10/10 video, dan 1 momen halus tanpa heatmap luput di mode LITE (area di mana scoring semantik Gemini membantu).*

Menjalankan ulang eval secara lokal:
```bash
# Baseline LITE (tanpa API key)
python eval/run_eval.py

# Dengan Gemini 4 Hydrogen (butuh GEMINI_API_KEY di .env)
python eval/run_eval.py --mode gemini
```
Hasil otomatis disimpan ke `data/eval.json` dan ditampilkan di endpoint `GET /api/eval` serta badge di halaman Beranda.

> **Perhatian:** `data/eval.json` ikut di-track git dan angka di tabel atas berasal dari file itu. Menjalankan
> `run_eval.py` akan **menimpanya** (minimal `generated_at` berubah). Untuk sekadar mencoba, jalankan eval di
> salinan repo, atau kembalikan sesudahnya dengan `git checkout -- data/eval.json`.

---

## 8. Pengujian Otomatis

Jalankan **seluruh** test (semua file `tests/test_*.py`) dari root repo:

```bash
# Windows
.venv\Scripts\python -m unittest discover -s tests -p "test_*.py"
# Linux / macOS
.venv/bin/python -m unittest discover -s tests -p "test_*.py"
```

- **Aman untuk `data/` milikmu:** setiap file test memuat `tests/_isolation.py` sebelum `app`, yang
  mengarahkan `CLIPKU_DATA_DIR` ke folder sementara (berisi salinan `data/eval.json`), mengosongkan API key
  dari environment, dan menghapus folder itu saat selesai. Unduhan, riwayat render, `clipku.db`, dan
  `settings.json` asli tidak disentuh.
- Beberapa test merender video sungguhan, jadi butuh **FFmpeg** di PATH. Test yang memeriksa `static/app.js`
  memakai **Node.js** bila tersedia (kalau tidak ada, test itu dilewati).
- File test baru wajib menulis `from tests import _isolation` sebelum `from app import ...`
  (dijaga oleh `tests/test_isolation.py`).

---

## 9. Batasan & Etika Penggunaan

- **Hanya untuk konten milik sendiri / berizin:** tersedia centang izin wajib sebelum pemrosesan video YouTube maupun upload lokal.
- **YouTube bot-check:** IP cloud atau unduhan beruntun dapat dibatasi sementara oleh YouTube. Gunakan fitur **Upload MP4/MOV sendiri** atau tempel `cookies.txt` milik akun sendiri di menu Pengaturan.
- **Tidak untuk bypass DRM** dan bukan layanan SaaS multi-user (tanpa login/pembayaran — memang dirancang sebagai local-first portfolio tool).
