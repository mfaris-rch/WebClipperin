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

**Temuan dari render ini** (status terbaru di bagian "Perbaikan render EVAL-10 R1–R3" di bawah):

1. **Smart Crop meleset pada podcast #1.** Hampir sepanjang klip, bingkai 9:16 berisi dinding kosong dan pembicara
   hanya tampak separuh di tepi kanan. Log: `[SmartCrop] orig=1920x1080 norm=(0.2800,0.4000) crop=607x1080 x=234`.
   - Dugaan awal "wajah bertopi/serong tidak terdeteksi" ternyata **bukan penyebab utama**; lihat R1.
2. **Sumber TED terunduh 1280×720.** Smart Crop memperbesar potongan 313×558 menjadi 1080×1920, jadi gambar terlihat
   agak lembut. Ini bukan error.
3. **Koreksi:** laporan sebelumnya menyebut crop berita #3 dan TED #7 baik berdasarkan satu frame. Contact sheet 1 fps
   menunjukkan sebaliknya:
   - **Berita #3:** bingkai berisi **pendengar** (pria berkumis), bukan pembicara yang memegang mikrofon, selama
     ±36 dari 47 detik.
   - **TED #7:** kepala terpotong di sebagian besar frame (zoom 1,32 dari titik gerak yang salah).

## Perbaikan render EVAL-10 R1–R3 (2026-12-15)

Ketiga klip di atas dirender ulang lewat `main.do_render` dengan payload yang sama (9:16, 1080p, bold ukuran M,
preset TikTok, Smart Crop aktif) di salinan data uji. Podcast juga dirender dengan gaya pill dan hormozi.

**Hasil yang sama persis dengan render lama** (pembanding di 3 klip):
- Durasi: 41,943 / 42,543 / 46,823 dtk.
- Jumlah frame: 1048 / 1063 / 1170.
- MD5 audio PCM hasil dekode **identik**, jadi sinkron audio-video tidak berubah.

### R1. Smart Crop

**Penyebab sebenarnya:**
- `run.bat` dan Docker memasang `opencv-python-headless` tanpa versi, jadi yang terpasang OpenCV 5.1.
- OpenCV 5 sudah **tidak punya Haar (`CascadeClassifier`) maupun HOG**, dan model YuNet tidak dibundel.
- Akibatnya **tidak ada detektor wajah sama sekali**, sehingga semua klip jatuh ke titik buta 0,28.
- Selain itu:
  - batas bidikan hanya sehalus jarak sampel 0,5 dtk, bukan tepat di cut kamera;
  - timeline lebih dari 16 segmen dipotong diam-diam.

**Perbaikan** (`app/pipeline.py`):
- Klip dianalisis per frame (25 fps, 480 px) lewat satu pipa FFmpeg. Cut kamera dideteksi tepat per frame dan cocok
  dengan `scene>0.25` FFmpeg di ketiga klip.
- Tiap bidikan memakai bukti terkuat, berurutan:
  1. wajah (MediaPipe/YuNet/Haar bila ada);
  2. badan (Haar upper body/HOG);
  3. gerak kepala/mulut di pita atas frame;
  4. gerak umum;
  5. saliency spektral (numpy);
  6. **tengah frame**.
- Titik buta 0,28 dihapus. Alasan tiap segmen ditulis ke log, mis.
  `[SmartCrop] 0.50- 6.30s x=0.547 ... alasan=gerak kepala (konsentrasi 3.14x)`.
- Lebih dari 16 bidikan digabung (bukan dipotong).
- Zoom crop memakai zoom terkecil antar-bidikan, supaya kepala di bidikan lain tidak terpotong.
- Dengan 2+ wajah, pembicara dipilih dari orang yang kepalanya paling banyak bergerak sepanjang bidikan, bukan dari
  wajah yang paling mudah terdeteksi.

**Bukti, contact sheet 1 fps sebelum/sesudah (OpenCV 5.1, instalasi bawaan):**

| Klip | Sebelum | Sesudah |
|---|---|---|
| Podcast #1 | 1 posisi x=0,28: dinding/lengan/separuh badan hampir sepanjang klip | 12 segmen mengikuti cut; pembicara di dalam bingkai hampir di setiap detik |
| TED #7 | Kepala terpotong di sebagian besar frame | Kepala utuh; bidikan slide memakai saliency |
| Berita #3 | Pendengar ±36 dari 47 dtk | Pembicara bermikrofon di ±45 dari 47 dtk |

- Analisis Smart Crop 1,0–1,3 dtk per klip ±42 dtk.
- Freeze yang terdeteksi `freezedetect` di hasil render ikut turun (podcast 63 → 6 rentang, berita 27 → 0), karena
  bingkai tidak lagi berisi dinding atau pendengar yang diam.

**Batasan yang masih ada** (saat R1; status terbaru di R4 di bawah):
- **Tanpa detektor wajah di OpenCV 5.** Posisi ditebak dari gerak kepala, bukan wajah. Ini terbukti pada 3 klip ini
  saja, bukan jaminan untuk semua video. Sejak R4, model YuNet dibundel.
- **Dua orang berdekatan dalam satu bidikan** (podcast detik 26–28): crop jatuh di antara keduanya.
- **Posisi statis per bidikan.** Bila pembicara bergeser di tengah bidikan panjang (berita detik 39–41), kepala bisa
  mendekati tepi.
- **Uji pembanding OpenCV 4.14** (di venv terpisah, tidak dipasang di repo): Haar mendeteksi wajah pada podcast dan TED
  dan hasilnya paling rapi. Pada berita, bingkai masih jatuh di antara pendengar dan pembicara (x=0,39), dengan
  pembicara di tepi kanan.
- Untuk menggeser crop secara manual, backend kini menerima `crop_x` 0.0–1.0 (lihat kontrak API di `CLAUDE.md`). UI
  untuk menggesernya belum ada.

### R2. Frame pacing

**Yang diukur:** fps, jarak PTS, frame identik (framemd5), frame nyaris-ganda (beda antar-frame ≈ 0 saat ada
gerak), dan `freezedetect`.

**Jalur render biasa (tombol Export Clip):**
- Sudah CFR = fps sumber: 25 fps, jarak PTS 0,04 rata, 0 frame ganda.
- Hipotesis "fps dinaikkan ke 50" **tidak terbukti** di jalur ini.
- Angka "50 fps" yang terlihat di Windows Explorer atau sebagian pemutar berasal dari header H.264 (VUI) x264:
  `time_scale=50`, `num_units_in_tick=1`, yaitu satuan setengah frame. Container dan stream-nya tetap 25 fps.

**Jalur NLE** (`render_nle_timeline`, dipakai bila timeline editor punya lebih dari 1 segmen, overlay, atau teks)
**memaksa 30 fps**:

| Podcast 25 fps lewat jalur NLE | fps | Frame | Frame nyaris-ganda |
|---|---|---|---|
| Sebelum | 30 | 1259 | **198 (15,7%), pola tiap 6 frame**, terlihat patah-patah |
| Sesudah | 25 | 1049 | 5 (0,5%), sama dengan sumber |

**Perbaikan:**
- Semua render klip kini CFR dengan fps = sumber, tidak pernah dinaikkan, dibulatkan ke rate standar, maksimal 60.
- Sumber VFR dijadikan CFR pada rate dasarnya.
- Kompilasi, album, dan video fakta tetap 30 fps, karena sengaja menggabung banyak sumber.

### R3. Subtitle

**Diukur dengan render libass nyata** (25 fps) dan dari file `.ass` klip uji.

| | Sebelum | Sesudah |
|---|---|---|
| Event dua baris (bold, 3 klip) | 20 / 23 / 23 | 0 / 0 / 0 |
| Kedip kosong di antara kata (pill/hormozi, uji 12 dtk) | 11 frame | 0 |
| Geser kata saat highlight pindah (hormozi) | sampai 13 px | 0 px |
| Geser kata saat highlight pindah (pill) | 2 px | ≤1 px (anti-alias tepi box) |

**Perbaikan:**
- Satu baris per event. Chunk yang tidak muat dipecah berdasarkan lebar layar dan dibagi rata.
- Kata tunggal yang terlalu panjang dikecilkan seragam satu baris.
- Highlight hormozi hanya mengganti warna (tidak lagi `\fscx114`).
- Event yang menyambung berbagi batas waktu yang sama, jadi tidak pernah ada dua event sekaligus dan tidak ada
  frame kosong.
- `mega_impact` tetap blok 2–3 baris; itu desain gayanya.

**Batasan:** lebar baris memakai perkiraan lebar huruf DejaVu Sans. Di uji ukuran S/M/L, tinta teks berada di
x=184–892 dari 1080, di dalam margin 72 px.

## R4. Deteksi wajah YuNet (2026-12-15)

Keputusan pemilik repo: deteksi wajah dihidupkan lagi dengan model YuNet, **bukan** dengan pin OpenCV di bawah 5.

**Model** (dibundel di `app/models/`, ikut git dan Docker; rincian di `app/models/README.md`):
- `face_detection_yunet_2023mar.onnx`, 232.589 byte.
- SHA-256 `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`. Cocok dengan pointer Git LFS di
  repo resmi `opencv/opencv_zoo` (`models/face_detection_yunet/`), diunduh dari `media.githubusercontent.com` milik
  repo itu.
- Lisensi MIT, Copyright (c) 2020 Shiqi Yu, salinannya di `app/models/LICENSE-face_detection_yunet`.

**Cara pakai di Smart Crop** (`app/pipeline.py`):
- Urutan bukti tetap: wajah → badan → gerak kepala → saliency → tengah. YuNet mengisi tingkat "wajah", yang sejak
  OpenCV 5 kosong.
- Wajah dipakai bila skornya ≥ 0,6 dan lebarnya ≥ 4,5% lebar frame. Wajah penonton yang kecil dibuang.
- **Wajah terdeteksi belum tentu pembicara.** Wajah dilewati bila gerak kepala di kepala lain ≥ 2× lebih padat
  dan berjarak ≥ 1 lebar wajah. Aturan ini dibuat untuk klip berita, lihat di bawah.
- Model hilang, rusak, atau OpenCV tanpa `FaceDetectorYN`: satu peringatan di log, lalu rantai lama jalan tanpa error.
- Log mencatat siapa yang menentukan posisi:
  - `alasan=wajah YuNet (12 deteksi)` per segmen;
  - ringkasan `YuNet menentukan posisi di 16/16 segmen`.
- `duo_detected` kini hanya dihitung dari sampel yang berisi dua wajah berjauhan. Aturan lama ("ada wajah di kiri
  dan di kanan, kapan saja") ikut terpicu oleh foto di slide TED begitu ada detektor wajah.

**Bukti** pada 3 klip yang sama, dirender lewat `main.do_render` dengan payload yang sama seperti R1–R3.
Pembanding: render v3.0.1 (tanpa detektor wajah). Contact sheet 1 fps sebelum/sesudah diperiksa per detik.

| Klip | YuNet menentukan | Sebelum (v3.0.1) | Sesudah (YuNet) | Vonis |
|---|---|---|---|---|
| Podcast #1 | 16/16 segmen | pembicara di bingkai kecuali detik 27–28 | pembicara di bingkai di semua detik | lebih baik |
| TED #7 | 6/7 segmen (bidikan penonton: gerak kepala) | kepala utuh; slide memakai saliency | kepala utuh; bingkai bidikan pembicara bergeser ≤ 0,02 | sama |
| Berita #3 | 0/1 segmen (wajah dilewati) | x=0,488 | x=0,488, identik | sama |

- **Podcast detik 26–28 (dua orang berdekatan):** **lebih baik.**
  - Sebelum: x=0,460, bingkai terbelah di antara dua orang.
  - Sesudah: x=0,571, satu wajah utuh (pria berkacamata) dan mulutnya terlihat bergerak.
  - Pemilihan orangnya masih tipis: gerak kepala 54 vs 38. Tidak ada diarisasi suara, jadi ini belum jaminan
    pembicara yang benar.
- **Berita detik 39–41 (pembicara bergeser):** **sama, belum membaik.**
  - YuNet di klip ini hanya menemukan wajah **pendengar** di x=0,36 (181 deteksi). Wajah pembicara (kacamata,
    mikrofon di depan mulut, sering menoleh) tidak terdeteksi.
  - Tanpa aturan "gerak kepala ≥ 2× di kepala lain", hasilnya justru lebih buruk: bingkai menempel pada pendengar
    sepanjang 47 dtk.
  - Dengan aturan itu, wajah dilewati dan posisi kembali ke gerak kepala (x=0,488), sama dengan v3.0.1.
  - Kepala di detik 39–41 tetap mendekati tepi, karena posisi masih statis per bidikan.
- **Podcast detik 0,0–0,5:** bidikan pendek ini kini digabung dengan bidikan berikutnya (x=0,570, sebelumnya
  0,487). Wajah tetap utuh tetapi agak ke kiri selama setengah detik.
- **TED detik 41–42 (slide foto penuh):** sebelumnya foto wanita (saliency), sekarang foto pria (YuNet). Pembicara
  tidak ada di frame itu, jadi keduanya sama-sama netral.

**Tidak berubah** (sebelum = sesudah, ketiga klip):
- Durasi: 41,943 / 42,543 / 46,823 dtk.
- Jumlah frame: 1048 / 1063 / 1170.
- CFR 25/1, jarak PTS 0,04 rata, dan 0 frame identik berurutan.
- MD5 audio PCM identik, jadi sinkron audio-video tidak berubah.

**Biaya:** analisis Smart Crop naik dari 0,9–1,3 dtk ke 1,4–1,8 dtk per klip ±42 dtk (diukur 2 putaran pada input
yang sama). YuNet sendiri 2,9 ms per frame analisis 480 px.

**Test** (`tests/test_yunet_bundle.py`):
- hash dan ukuran model sama dengan sumber resmi;
- model di-track git sebagai biner dan tidak di-ignore;
- model termuat;
- model hilang/rusak atau OpenCV tanpa `FaceDetectorYN` → `None`, Smart Crop tetap jalan;
- log mencatat YuNet;
- wajah pendengar dilewati.

Suite penuh 151/151 OK. Eval LITE tetap Top-3 95,0% / IoU 0,843, dan `data/eval.json` tidak berubah.

**Batasan:**
- Terbukti pada 3 klip ini saja.
- Smart Crop **belum sembuh total**:
  - pembicara yang bergeser di tengah bidikan panjang (berita 39–41) masih bisa mendekati tepi;
  - YuNet bisa gagal mendeteksi wajah berkacamata atau tertutup mikrofon;
  - pemilihan pembicara di antara dua wajah masih dari gerak kepala, bukan suara.
- Ambang aturan "wajah bukan pembicara" (2× dan 1 lebar wajah) disetel dari 3 klip ini.

## Yang masih terbuka

- **Smart Crop.** YuNet aktif sejak R4, tetapi:
  - pembicara yang bergeser di tengah bidikan panjang masih bisa mendekati tepi (berita 39–41);
  - wajah pembicara yang tidak terdeteksi YuNet (kacamata + mikrofon) jatuh ke gerak kepala;
  - pembicara di antara dua orang dipilih dari gerak kepala, belum dari suara.
- **Promo dan iklan di mode LITE** masih bisa jadi klip teratas.
- **Cache caption lama tetap dipakai.** Project yang dulu sudah menyimpan `<id>.cap.id.*` untuk video berbahasa
  Inggris akan memakai file itu lagi. Perbaikan bahasa hanya berlaku untuk video yang belum punya cache caption.
- **Image Docker belum memasang Deno.**
- Video tanpa caption (#9) tetap terbatas tanpa faster-whisper.
