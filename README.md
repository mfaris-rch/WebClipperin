# ✂️ ClipKu AI v3.0

**Clipper video pendek yang berjalan di komputermu sendiri.** Masukkan video panjang (link YouTube atau file
MP4/MOV), dapatkan rekomendasi momen beserta alasannya, lalu render jadi klip vertikal 9:16 bersubtitle.

`v3.0` · FastAPI + FFmpeg + yt-dlp · Vanilla JS · Lisensi MIT · [Changelog](CHANGELOG.md)

> ⚠️ **Hak cipta:** potong dan unggah hanya video **milikmu sendiri** atau yang **sudah kamu dapat izinnya**.
> Video publik di YouTube/TikTok/Instagram bukan berarti bebas dipakai ulang.

![Beranda ClipKu](docs/screenshots/01-beranda.png)

---

## 1. Masalah yang Diselesaikan

Mengubah rekaman panjang (podcast, kelas, live gaming) menjadi Shorts/Reels/TikTok berarti menonton ulang
untuk mencari momen, memotong, membingkai ulang ke 9:16, lalu mengetik subtitle. ClipKu mengotomatiskan
langkah-langkah itu:

- **Momen diusulkan otomatis**, dengan rincian skor yang bisa dibaca, bukan satu angka tanpa penjelasan.
- **Pemrosesan video di mesin sendiri**: unduhan, render, dan riwayat tersimpan lokal. Bila mode Gemini
  aktif, **potongan transkrip** kandidat klip dikirim ke Google untuk dinilai. Videonya tidak dikirim.
- **Tetap jalan tanpa API key** (mode LITE).

## 2. Screenshot

Diambil dari server lokal dalam Mode Demo (video contoh sintetis, mode LITE).

| Rekomendasi klip | Editor |
|---|---|
| ![Rekomendasi klip dengan rincian skor](docs/screenshots/02-rekomendasi-klip.png) | ![Editor dengan timeline dan gaya subtitle](docs/screenshots/03-editor.png) |

Peringatan saat Gemini gagal dan klip dinilai mode cadangan (disimulasikan dengan server Gemini tiruan yang selalu
menjawab 503): [`04-fallback-lite.png`](docs/screenshots/04-fallback-lite.png).

## 3. Fitur Utama

- **Input:** link YouTube / TikTok / Instagram, upload MP4/MOV (maks 2 GB, bisa dengan `.srt`/`.vtt`), atau Mode Demo 1-klik.
- **Rekomendasi klip** dengan skor 4 faktor, alasan 1 kalimat, batas klip mengikuti batas kalimat, dan grafik heatmap bila tersedia.
- **Klip manual** dari rentang waktu atau klik di timeline, dengan pratinjau transkrip.
- **Smart Crop** (OpenCV): bingkai per bidikan mengikuti bukti terkuat, yaitu wajah (model YuNet, dibundel di `app/models/`), badan, gerak kepala, saliency, lalu tengah frame. Posisi crop juga bisa ditentukan manual lewat API (`crop_x`). Hasilnya masih bisa meleset (lihat Batasan).
- **Subtitle** dibakar ke video (7 gaya, zona aman TikTok/Reels/Shorts) plus ekspor `.srt` dan `.ass`.
- **Render** 9:16, 1:1, 16:9 hingga 1080p; split-screen, latar blur, potong jeda hening, musik latar, watermark.
- **Render Top 3** sekaligus dengan progres langsung.
- **Alat tambahan:** kompilasi Short, album musik, dan halaman Trending/Fakta.

## 4. Cara Kerja Pipeline

```text
Link / upload
  │  yt-dlp: info, audio, caption, lalu video (hanya rentang yang perlu untuk video > 3 menit)
  ▼
Transkrip   1) caption YouTube (bahasa asli video didahulukan) atau file .srt/.vtt
            2) faster-whisper  (opsional, harus dipasang dan diaktifkan)
            3) tanpa transkrip: audio + heatmap saja
  ▼
Skor viral  0,40 × LLM + 0,25 × heatmap + 0,20 × energi audio + 0,15 × hook kalimat pertama
            Komponen LLM dari Gemini (mode FULL). Tanpa key, atau Gemini tetap gagal setelah 1x coba ulang:
            heuristik (mode LITE), dan halaman project menampilkan peringatan "mode cadangan".
  ▼
Smart Crop  cut kamera per frame; tiap bidikan: wajah (YuNet) → badan → gerak kepala → saliency → tengah
            (alasan tiap posisi ditulis ke log [SmartCrop]; crop_x di request = posisi manual)
  ▼
Subtitle    .ass/.srt. Highlight per kata presisi butuh faster-whisper;
            tanpanya waktu kata diperkirakan dengan membagi rata durasi baris.
  ▼
Render      FFmpeg → MP4 di data/
```

## 5. Cara Menjalankan

### A. Windows (sekali klik)

Butuh **Python 3.10+** dan **FFmpeg** di PATH (`winget install Gyan.FFmpeg`). Sangat dianjurkan juga
**Deno** (`winget install DenoLand.Deno`): yt-dlp memakainya untuk menjawab tantangan JavaScript YouTube.
Tanpa Deno aplikasi tetap jalan, tetapi yt-dlp memperingatkan bahwa sebagian format bisa hilang, dan
`run.bat` menampilkan `[PERINGATAN]`.

1. *(Opsional, mode Gemini)* salin `.env.example` menjadi `.env`, isi `GEMINI_API_KEY` dari [Google AI Studio](https://aistudio.google.com/apikey).
2. Double-click **`run.bat`**, lalu buka **http://localhost:8000**.

`run.bat` membuat `.venv`, memasang `requirements.txt`, lalu memasang **OpenCV** (`opencv-python-headless`)
untuk **Smart Crop** (aktif secara default). Bila pemasangan OpenCV gagal, muncul `[PERINGATAN]`, server tetap
jalan, dan video di-crop ke tengah. Perbaiki dengan `.venv\Scripts\pip install opencv-python-headless`, lalu
buka ulang `run.bat`.

### B. Docker

```bash
docker compose up --build
```

Buka **http://localhost:8000**. Hasil render dan database tersimpan di `./data`.

Port hanya di-bind ke `127.0.0.1`. ClipKu **tidak punya login**: siapa pun yang bisa membuka port ini bisa
memakai API key-mu dan menghapus riwayat. Kalau sengaja ingin membukanya ke jaringan lokal yang kamu
percaya, ubah `ports` di `docker-compose.yml` menjadi `"8000:8000"`, lalu kembalikan setelah selesai.

> Jalur Docker tidak diuji ulang pada regresi `v3.0-rc1`. Jalur yang diuji adalah `run.bat`.
> Image Docker belum memasang Deno.

### C. Linux / macOS

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt opencv-python-headless
curl -fsSL https://deno.land/install.sh | sh   # dianjurkan (lihat bagian Windows)
./run.sh
```

### D. Opsional: subtitle dari audio

`pip install faster-whisper` di dalam `.venv`, lalu aktifkan di Pengaturan.

### Cara Pakai

1. Tempel link atau upload file di Beranda (atau klik **Coba Mode Demo**).
2. Pilih klip dari rekomendasi; cek **Preview** dan **Transkrip**.
3. Klik **Edit & Render**, atur format, subtitle, dan framing.
4. **Export**, lalu unduh MP4 dan file subtitle.

## 6. Arsitektur

```text
Browser (static/: Vanilla JS, tanpa build step)
  │  REST + SSE (/api/jobs/{id}/events)
  ▼
app/main.py       FastAPI + antrean job (ThreadPoolExecutor)
  ├─ pipeline.py  yt-dlp, FFmpeg, Smart Crop, render
  ├─ stt.py       caption → faster-whisper → audio+heatmap
  ├─ analyzer.py  kandidat klip + skor
  ├─ ai.py        Gemini (urllib), fallback OpenAI-compatible
  ├─ subtitles.py ASS / SRT
  └─ db.py        SQLite (data/clipku.db)
```

## 7. Evaluasi

Ada dua pengukuran dengan arti yang berbeda.

**A. Regresi logika pemilihan klip (fixture sintetis)**

[`eval/dataset.json`](eval/dataset.json) berisi 10 video **sintetis** (transkrip, audio, dan heatmap buatan)
dengan 20 momen acuan. Ini menguji bahwa logika `find_clips` tidak mundur. Ini **bukan** bukti akurasi pada
video nyata, dan badge "Top-3 Hit 95%" di aplikasi berasal dari sini. Hit = overlap ≥ 10 dtk atau IoU ≥ 0,30.

| Mode | Top-1 | Top-3 | Mean Best IoU |
|---|---|---|---|
| LITE | 50,0% (10/20, maksimum teoritis) | **95,0%** (19/20) | **0,843** |

```bash
python eval/run_eval.py                 # LITE, tanpa API key
python eval/run_eval.py --mode gemini   # butuh GEMINI_API_KEY
```

> **Perhatian:** `run_eval.py` menimpa `data/eval.json` yang di-track git. Jalankan di salinan repo, atau
> kembalikan sesudahnya dengan `git checkout -- data/eval.json`.

**B. Uji 10 video YouTube nyata**

Mengukur apakah analisis **berhasil jalan** pada beragam video, bukan seberapa bagus momen yang dipilih.

- **Uji awal (2026-12-15): 9/10 berhasil.**
  - Satu video gagal karena YouTube menolak unduhan (HTTP 403).
  - 7 dari 9 yang berhasil memakai penilaian Gemini.
  - Ada tiga masalah mutu: transkrip Indonesia untuk video Inggris, promo jadi klip teratas, dan turun ke
    LITE tanpa pemberitahuan.
- **Uji ulang setelah perbaikan:**
  - Video yang gagal sekarang berhasil. Penyebab 403 tidak terbukti; unduhan langsung juga berhasil tanpa Deno.
  - Video Inggris mendapat transkrip Inggris.
  - Promo turun ke peringkat terakhir (khusus mode FULL).
  - Fallback ke LITE kini tampil sebagai peringatan; dibuktikan dengan simulasi kegagalan Gemini.
- **Render 3 klip** (podcast, berita, ceramah Inggris) lewat UI: ketiganya jadi MP4 1080×1920 yang bisa diputar,
  dengan durasi sesuai klip, audio, subtitle terbakar, dan unduhan berfungsi.
  - Temuan: Smart Crop meleset di ketiga klip (podcast paling parah), karena OpenCV 5 tidak punya detektor wajah.
  - Setelah perbaikan EVAL-10 R1–R3, ketiga klip dirender ulang:
    - pembicara masuk bingkai hampir di setiap detik;
    - subtitle satu baris;
    - jalur NLE tidak lagi 30 fps paksa;
    - durasi, jumlah frame, dan audio identik dengan render lama.
  - Setelah deteksi wajah YuNet dihidupkan (R4): podcast lebih baik (dua orang berdekatan kini satu wajah utuh),
    TED dan berita sama. Durasi, frame, dan audio tetap identik.

Rincian, bukti, dan masalah yang masih terbuka ada di [`EVAL-10-VIDEO.md`](EVAL-10-VIDEO.md).

### Audit pra-rilis

25 temuan: **22 diperbaiki**, 1 sebagian, 2 ditunda. Lihat [`AUDIT-CLAUDE.md`](AUDIT-CLAUDE.md).

## 8. Pengujian Otomatis

**151/151 test lulus** di Windows (2026-12-15). Jalankan **seluruh** test dari root repo:

```bash
# Windows
.venv\Scripts\python -m unittest discover -s tests -p "test_*.py"
# Linux / macOS
.venv/bin/python -m unittest discover -s tests -p "test_*.py"
```

- **Aman untuk `data/` milikmu:** setiap file test memuat `tests/_isolation.py` sebelum `app`, yang
  mengarahkan `CLIPKU_DATA_DIR` ke folder sementara dan mengosongkan API key.
- Sebagian test merender video (butuh **FFmpeg**); test `static/app.js` memakai **Node.js** bila tersedia.

## 9. Batasan

- **Rekomendasi adalah saran.** Skor bukan prediksi viral; tonton klipnya sebelum mengunggah.
- **Mutu bergantung pada transkrip.** Caption otomatis bisa salah eja. Tanpa caption dan tanpa faster-whisper, pemilihan hanya memakai audio dan heatmap.
- **YouTube bisa memblokir unduhan** (bot-check atau HTTP 403). Pasang Deno, coba lagi nanti, gunakan upload file, atau `cookies.txt` akunmu sendiri di Pengaturan.
- **Belum ada pilihan bahasa transkrip.** Caption bahasa asli video didahulukan. Cache caption dari versi lama tetap dipakai untuk video yang sudah pernah dianalisis.
- **Bila Gemini tetap gagal** (mis. HTTP 503) setelah satu kali coba ulang, klip dinilai mode LITE dan halaman project menampilkan peringatan.
- **Di mode LITE, promo atau penutup video bisa jadi klip teratas.** Mode FULL diminta menilai iklan/promosi kanal dengan skor rendah; ini baru dibuktikan pada satu video berita.
- **Smart Crop masih bisa meleset.** OpenCV 5 tidak lagi membawa Haar/HOG, jadi wajah dideteksi dengan model YuNet yang dibundel di `app/models/` (MIT, dari opencv_zoo). Bila model hilang atau rusak, posisi ditebak dari gerak kepala. Baru dibuktikan pada 3 klip (podcast, berita, TED). Yang masih bisa meleset:
  - pembicara yang bergeser di tengah bidikan panjang (posisi statis per bidikan);
  - wajah yang tidak terdeteksi YuNet, misalnya berkacamata dengan mikrofon di depan mulut. Posisinya lalu dari gerak kepala;
  - dua orang berdekatan: pembicara dipilih dari gerak kepala, bukan suara. Di podcast uji hasilnya sudah benar, tetapi selisihnya tipis.

  Periksa hasilnya, atau matikan Smart Crop di editor.
- **Frame rate hasil = frame rate sumber** (CFR, maks 60). Angka "50 fps" yang ditampilkan sebagian pemutar untuk video 25 fps berasal dari header H.264, bukan frame ganda.
- **Render yang terbukti** baru 9:16, 1080p, Smart Crop aktif (3 klip, Windows). Gaya subtitle yang dicek di video nyata: bold, pill, dan hormozi. Format 1:1 dan 16:9, split-screen, musik, dan Render Top 3 tidak diuji pada uji video nyata.
- **Belum diverifikasi pada rilis ini:** TikTok dan Instagram, faster-whisper, Docker, Linux/macOS.
- **Satu pengguna, tanpa login.** Dirancang untuk dijalankan lokal, bukan sebagai layanan publik.
- **Masih terbuka:** duplikasi kode di jalur analisis, upload besar ditulis sinkron, dan endpoint `/api/render-nle` yang tidak dipakai UI.
- Tidak untuk membobol DRM.

## 10. Endpoint Utama

| Method & Path | Fungsi |
|---|---|
| `POST /api/analyze` | Analisis link, mengembalikan `job_id` |
| `POST /api/upload` | Upload MP4/MOV (wajib `consent=true`) |
| `POST /api/demo` | Mode Demo |
| `GET /api/jobs/{job_id}/events` | Progres langsung (SSE) |
| `POST /api/render` | Render satu klip (`clip_index=-1` untuk manual) |
| `POST /api/jobs/{job_id}/render-top3` | Render 3 klip teratas |
| `GET /api/download/{name}` | Unduh hasil render |
| `GET /api/eval` | Hasil evaluasi sintetis |

## Lisensi

MIT, lihat [`LICENSE`](LICENSE). Lisensi ini untuk kode ClipKu, bukan untuk konten video yang kamu olah.
