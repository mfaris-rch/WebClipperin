# Uji 10 Video YouTube Nyata

**Hasil awal: 9 dari 10 video berhasil dianalisis (90%).** Penilaian Gemini benar-benar terpakai pada 7 di antaranya.
Setelah empat perbaikan, video yang gagal dan dua video bermasalah diuji ulang, dan tiga klip dirender sampai MP4.
Hasilnya ada di [Uji ulang setelah perbaikan](#uji-ulang-setelah-perbaikan) dan [Uji render](#uji-render-3-video).
Bagian di bawah ini adalah catatan uji awal, dibiarkan apa adanya.

## Cara uji

- **Tanggal:** 2026-12-15, kode pada commit `bc22a33` (`v3.0-rc1`), di salinan repo dengan folder data sementara yang kosong.
- **Lingkungan:** Windows 11, Python 3.12, FFmpeg 9.0.2, yt-dlp 2026.12.12, OpenCV aktif, **faster-whisper tidak terpasang**.
- **AI:** mode FULL, model `gemini-3.5-flash-lite` (sesuai konfigurasi saat uji), tanpa cookies YouTube.
- **Pemilihan video:** hasil pencarian YouTube pertama yang durasinya cocok dengan kategori. Daftar dikunci sebelum dijalankan. Tidak ada video yang diganti atau diulang.
- **Yang diukur:** analisis (`POST /api/analyze`) sampai daftar klip jadi. **Render tidak diuji di sini.**
- **Waktu proses:** dari permintaan sampai selesai, termasuk unduh audio. Bergantung pada jaringan.

## Hasil per video

| # | Kategori (bahasa) | Judul | Durasi | Hasil | Waktu | Klip | Skor teratas | Transkrip / mode |
|---|---|---|---|---|---|---|---|---|
| 1 | Podcast (ID) | [Ketika Dokter Tirta, Aloy, dan Niko Bertemu](https://www.youtube.com/watch?v=6QyRGE6Cg8E) | 53:33 | ❌ Gagal | 4,0 dtk | – | – | – |
| 2 | Gaming (ID) | [CARA BERMAIN DAN MENAMATKAN MINECRAFT!!](https://www.youtube.com/watch?v=xgBkk32c2so) | 14:32 | ✅ | 14,2 dtk | 6 | 57 | caption / FULL |
| 3 | Berita (ID) | [Raffi soal Tuduhan ke Dirinya usai Gibran Berhenti Jadi Wapres…](https://www.youtube.com/watch?v=oHkGd5I_vT8) | 4:34 | ✅ | 10,1 dtk | 5 | 56 | caption / FULL |
| 4 | Tutorial (ID) | [Belajar Excel dari Nol episode 1](https://www.youtube.com/watch?v=6WgvzCU3TI8) | 10:04 | ✅ | 12,2 dtk | 6 | 58 | caption / FULL |
| 5 | Musik (ID) | [TULUS - Jatuh Suka (Official Music Video)](https://www.youtube.com/watch?v=NRGDT2UUlsk) | 3:58 | ✅ | 10,3 dtk | 5 | 59 | caption / FULL |
| 6 | Vlog (ID) | [AKHIRNYA KE JEPANG! Part 1](https://www.youtube.com/watch?v=cp2v7Q27ryo) | 37:16 | ✅ | 20,4 dtk | 6 | 47 | caption / **LITE** (Gemini 503) |
| 7 | Ceramah (EN) | [How to Speak So That People Want to Listen (TED)](https://www.youtube.com/watch?v=eIho2S0ZahI) | 9:58 | ✅ | 12,1 dtk | 6 | 66 | caption **bahasa Indonesia** / FULL |
| 8 | Berita (EN) | [Climate Change: Your carbon footprint explained (BBC)](https://www.youtube.com/watch?v=a9yO-K8mwL0) | 3:42 | ✅ | 8,2 dtk | 6 | 65 | caption / FULL |
| 9 | Pendek (EN) | [Science Facts For Kids](https://www.youtube.com/watch?v=lrATKNo_5M8) | 1:06 | ✅ | 8,1 dtk | 2 | 42 | audio+heatmap / **LITE** (tanpa caption) |
| 10 | Panjang (EN) | [Threat of Superintelligent AI (Lex Fridman #506)](https://www.youtube.com/watch?v=69lmLakvDdE) | 3:40:01 | ✅ | 121,4 dtk | 6 | 61 | caption / FULL |

## Kegagalan

**#1**, berhenti di tahap unduh audio (progres 10%). Error persisnya:

```text
Analisis gagal: ERROR: unable to download video data: HTTP Error 403: Forbidden
```

YouTube menolak unduhan. Penyebab pastinya tidak diselidiki, dan video tidak dicoba ulang.

## Masalah yang terlihat pada video yang "berhasil"

1. **Turun ke LITE tanpa pemberitahuan yang jelas (#6).** Gemini menjawab `HTTP 503: Service Unavailable`, analisis tetap selesai memakai heuristik.
2. **Momen teratas tidak relevan (#3).** Klip nomor satu (253,9–274 dtk) adalah promo cara memasang aplikasi Kompas TV di akhir video, bukan isi berita.
3. **Bahasa transkrip tidak sesuai audio (#7).** Video berbahasa Inggris, tetapi yang diambil teks bahasa Indonesia. Subtitle hasil render akan berbahasa Indonesia.
4. **Tanpa caption, hasilnya terbatas (#9).** Hanya 2 klip, tanpa teks, jadi tanpa subtitle otomatis.
5. **Peringatan yt-dlp:** `No supported JavaScript runtime could be found` (Deno tidak terpasang). yt-dlp menyatakan sebagian format bisa hilang. Belum dibuktikan apakah ini terkait kegagalan #1.

## Batas pengujian ini

- Hanya 10 video, satu kali jalan, satu mesin, satu jaringan. Angka 90% bukan jaminan tingkat keberhasilan umum.
- "Berhasil" berarti daftar klip keluar. **Mutu momen tidak dinilai secara sistematis**, temuan #2 hanya dari membaca cuplikan klip teratas.
- Skor hanya untuk mengurutkan klip di dalam satu video, bukan untuk membandingkan antarvideo.
- TikTok, Instagram, upload file, render, dan faster-whisper tidak termasuk.

## Uji ulang setelah perbaikan

- **Tanggal:** 2026-12-15, kode pada commit `8603b28`, clone baru dengan folder data sementara yang kosong.
- **Beda lingkungan dari uji awal:** Deno 2.9.9 ada di PATH dan `yt-dlp-ejs` 0.9.0 terpasang (sekarang ada di
  `requirements.txt`). Model Gemini sama, tanpa cookies YouTube.

| Masalah awal | Perbaikan (commit) | Uji ulang | Status |
|---|---|---|---|
| #1 gagal unduh, HTTP 403 | `run.bat`/`run.sh` memeriksa Deno, `yt-dlp-ejs` ikut terpasang, README menyebut Deno (`dd8e70b`) | ✅ 56,6 dtk, caption / FULL, 6 klip, skor teratas 56 | Pulih, **penyebab 403 tidak terbukti** (lihat catatan) |
| #7 video Inggris dapat transkrip Indonesia | Caption bahasa asli video didahulukan dari terjemahan (`e7933ca`) | ✅ 46,4 dtk, caption **`en`** (221 segmen) / FULL, 6 klip, skor teratas 67 | Pulih |
| #6 turun ke LITE tanpa pemberitahuan | Gemini dicoba ulang 1x setelah jeda 2 dtk; kalau tetap gagal, UI menampilkan peringatan (`82cde65`) | Dibuktikan dengan simulasi, bukan kuota asli (lihat di bawah) | Pulih |
| #3 promo aplikasi jadi klip teratas | Aturan di prompt Gemini: iklan/sponsor/promosi kanal diberi skor LLM maks 20 (`8603b28`) | ✅ 30,4 dtk, 5 klip; promo turun ke **peringkat 5 dari 5** | Pulih untuk mode FULL saja |

**#1, catatan jujur.** Sebelum memasang Deno, unduhan audio video #1 dicoba langsung lewat `pipeline.download_audio`
sebanyak 3 kali **tanpa Deno**, dan ketiganya berhasil (WAV 102,8 MB, 21–24 dtk). Jadi 403 di uji awal kemungkinan
bersifat sementara dari sisi YouTube. Deno tetap dianjurkan karena peringatan yt-dlp hilang dan semua format tersedia,
tetapi belum terbukti bahwa Deno yang mencegah 403.

**#7, cuplikan transkrip.** Video TED punya 48 subtitle manual, termasuk terjemahan Indonesia buatan relawan TED.
Kode lama selalu mendahulukan `id`.

```text
Sebelum (cap.id): Translator: Dewi Barnas Reviewer: Bagus D Ramadhan / Suara manusia: / adalah instrumen yang kita semua gunakan.
Sesudah (cap.en): The human voice: / It's the instrument we all play. / It's the most powerful sound in the world, probably.
```

Sebagai kontrol, video berita BBC (#8) tetap mendapat `en` dan video Kompas (#3) tetap `id`. Belum ada pilihan bahasa
transkrip di UI, dan tidak ditambahkan karena scope freeze.

**#6, bukti tanpa kuota asli.**

- `tests/test_ai_fallback_eval6.py` memalsukan `urlopen`. Satu kali 503 lalu sukses menghasilkan mode FULL dengan
  2 request. Dua kali 503 turun ke LITE, dan hasil job maupun `GET /api/projects/{id}` membawa
  `ai_mode: "lite"` + `ai_note`. Error 400/401/403/404 tidak dicoba ulang.
- Uji UI dilakukan dengan server Gemini tiruan lokal yang selalu menjawab 503. Server tiruan menerima tepat 2 request.
  Halaman project menampilkan `mode: lite (cadangan)` dan peringatan kuning:
  *"Gemini gagal menilai klip (HTTP 503: Service Unavailable), jadi klip dinilai mode cadangan (LITE), bukan Gemini.
  Analisis ulang nanti untuk mencoba lagi."* Peringatan tetap ada setelah project dibuka ulang dari riwayat
  ([screenshot](docs/screenshots/04-fallback-lite.png)).
- Sebelumnya label mode di halaman project dihitung dari Pengaturan saat ini, sehingga project yang turun ke LITE tetap
  tertulis "full". Sekarang label dihitung dari cara klip benar-benar dinilai.
- Kebetulan, saat uji ulang #3 di bawah, Gemini asli sempat menjawab 503. Log menunjukkan percobaan ulang terjadi
  (`coba ulang 1x dalam 2 dtk`) sebelum menyerah.

**#3, bukti.** Klip yang **sudah tersimpan** dari uji awal dinilai ulang oleh Gemini dengan prompt lama dan prompt baru,
lalu skor akhirnya dihitung dengan formula yang sama (tidak diubah). Total 10 permintaan rerank.

| | LLM klip promo | Skor akhir promo | Peringkat promo |
|---|---|---|---|
| Prompt lama | 82 | 57 | 1 dari 5 |
| Prompt baru | 15 | 30 | 5 dari 5 |

- **Efek samping:** dengan prompt baru, klip teratas 6 video lain (#2, #4, #5, #7, #8, #10) tidak berubah, dan tidak ada
  klip mereka yang ikut mendapat skor LLM ≤ 20.
- **Eval sintetis LITE** (salinan, bukan `data/eval.json`): tetap Top-1 50,0%, Top-3 95,0%, IoU 0,843.
- **Batasan:** aturan ini hanya bekerja di mode FULL. Di mode LITE (tanpa key, atau Gemini gagal), segmen promo bisa
  tetap naik karena energi audionya tinggi (88 pada #3). Penalti kata kunci di mode LITE tidak dibuat karena berisiko
  menghukum tutorial sungguhan dan mengubah perilaku skor.

## Uji render 3 video

Klip teratas dari hasil uji ulang dirender **lewat UI**: buka project, klik "Edit & Render" pada klip #1, klik
"Export Clip", lalu unduh dari tombol "Download MP4" di halaman hasil. Pengaturan bawaan editor dipakai: 9:16, 1080p,
subtitle gaya bold, Smart Crop aktif.

| Video | Klip | Durasi file / klip | Video | Audio | Subtitle | Unduhan dari UI | Waktu render |
|---|---|---|---|---|---|---|---|
| #1 Podcast (ID) | 2873,8–2915,7 dtk | 41,94 / 41,9 dtk | h264 1080×1920 | AAC stereo 44,1 kHz, rata-rata −20,0 dB | ✅ terbakar, bahasa Indonesia, terbaca | ✅ HTTP 200 `video/mp4`, 15,7 MB | 108 dtk |
| #7 TED (EN) | 18,5–61,0 dtk | 42,54 / 42,5 dtk | h264 1080×1920 | AAC stereo 44,1 kHz, −20,6 dB | ✅ terbakar, **bahasa Inggris** (31 baris), terbaca | ✅ HTTP 200, 23,0 MB | 94 dtk |
| #3 Berita (ID) | 126,9–173,7 dtk | 46,82 / 46,8 dtk | h264 1080×1920 | AAC stereo 44,1 kHz, −26,6 dB | ✅ terbakar, bahasa Indonesia, terbaca | ✅ HTTP 200, 22,1 MB | 122 dtk |

- **Bisa diputar:** ketiga file didekode penuh oleh FFmpeg tanpa satu error pun.
- **Selisih durasi:** paling besar 0,04 dtk.
- **Unduhan:** dilayani sebagai lampiran (`Content-Disposition: attachment`) dengan nama file yang sama seperti di tombol.
- **Pemeriksaan subtitle:** dilakukan dengan melihat frame yang diambil dari file hasil.

**Temuan baru dari render (belum diperbaiki):**

1. **Smart Crop meleset pada podcast #1.** Hampir sepanjang klip, bingkai 9:16 berisi dinding kosong dan pembicara
   hanya tampak separuh di tepi kanan. Log: `[SmartCrop] orig=1920x1080 norm=(0.2800,0.4000) crop=607x1080 x=234`.
   - **Penyebab:** tidak ada wajah yang terdeteksi di seluruh klip (pembicara memakai topi dan kacamata, menghadap
     serong). Smart Crop lalu memakai titik cadangan tetap 0,28 dari kiri (`app/pipeline.py`, fallback "tanpa wajah"),
     padahal pembicara ada di sekitar 0,4–0,6.
   - **Status:** tidak diperbaiki karena di luar lingkup perbaikan yang disetujui; mengubah algoritma Smart Crop butuh
     persetujuan terpisah.
   - **Kemungkinan solusi sementara (belum diuji):** matikan Smart Crop di editor supaya crop di tengah.
2. **Sumber TED terunduh 1280×720.** Smart Crop memperbesar potongan 313×558 menjadi 1080×1920, jadi gambar terlihat
   agak lembut, walau wajah tetap di dalam bingkai. Ini bukan error.

## Yang masih terbuka

- **Smart Crop tanpa wajah terdeteksi** bisa memotong pembicara (temuan render #1 di atas).
- **Promo dan iklan di mode LITE** masih bisa jadi klip teratas.
- **Cache caption lama tetap dipakai.** Project yang dulu sudah menyimpan `<id>.cap.id.*` untuk video berbahasa
  Inggris akan memakai file itu lagi. Perbaikan bahasa hanya berlaku untuk video yang belum punya cache caption.
- **Image Docker belum memasang Deno.**
- Video tanpa caption (#9) tetap terbatas tanpa faster-whisper.
