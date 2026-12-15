# Changelog

## v3.0.2 (2026-12-15)

Deteksi wajah untuk Smart Crop dihidupkan lagi (OpenCV 5 tidak punya detektor wajah bawaan). Bukti di
[`EVAL-10-VIDEO.md`](EVAL-10-VIDEO.md) bagian R4. Tidak ada fitur baru.

- **Model YuNet ter-bundel** di `app/models/` (`face_detection_yunet_2023mar.onnx`, dari `opencv/opencv_zoo`,
  lisensi MIT). Smart Crop memakainya sebagai bukti wajah; bila model hilang atau rusak, rantai lama jalan
  tanpa error.
- **Podcast membaik:** pembicara ada di bingkai di semua detik, termasuk saat dua orang berdekatan.
- **TED dan berita sama:** hasilnya tidak berubah dibanding v3.0.1. Durasi, jumlah frame, CFR, dan audio identik.
- **Batasan yang masih terbuka:** terbukti pada 3 klip saja. YuNet bisa gagal pada wajah berkacamata atau tertutup
  mikrofon, pembicara yang bergeser di tengah bidikan panjang masih bisa mendekati tepi, dan pemilihan pembicara
  di antara dua wajah masih dari gerak kepala, bukan suara.

## v3.0.1 (2026-12-15)

Perbaikan dari render ulang 3 klip nyata (bukti di [`EVAL-10-VIDEO.md`](EVAL-10-VIDEO.md)). Tidak ada fitur baru.

- **Smart Crop:** OpenCV 5 tidak punya detektor wajah Haar/HOG, sehingga crop jatuh ke titik buta 0,28. Sekarang
  cut kamera dideteksi per frame dan tiap bidikan memakai bukti terkuat (wajah, badan, gerak kepala, saliency,
  tengah frame). Masih bisa meleset pada dua orang berdekatan atau pembicara yang bergeser di tengah bidikan.
- **API `crop_x` (0.0–1.0)** di `/api/render` dan `/api/render-nle` untuk posisi crop manual; kontraknya di `CLAUDE.md`.
- **Frame pacing:** jalur NLE tidak lagi memaksa 30 fps; semua render memakai CFR sama dengan fps sumber.
- **Subtitle:** satu baris per event, highlight hormozi tanpa mengubah ukuran huruf, tanpa kedip antar kata.

## v3.0 (2026-12-15)

Rilis portofolio. Audit pra-rilis ditutup (22 dari 25 temuan diperbaiki, lihat `v3.0-rc1` di bawah), lalu
diuji pada 10 video YouTube nyata dan 3 klip dirender sampai MP4. Hasilnya di [`EVAL-10-VIDEO.md`](EVAL-10-VIDEO.md):
uji awal 9/10 berhasil, dan masalah yang ditemukan diperbaiki seperti berikut. Tidak ada fitur baru.

- `run.bat` dan `run.sh` memberi peringatan beserta cara memasang bila **Deno** belum ada. Aplikasi tetap jalan.
  `yt-dlp-ejs` ikut terpasang dari `requirements.txt`. Keduanya dipakai yt-dlp untuk menjawab tantangan
  JavaScript YouTube.
- Caption YouTube mengambil **bahasa asli video** lebih dulu. Sebelumnya video berbahasa Inggris bisa mendapat
  terjemahan Indonesia, sehingga subtitle-nya ikut berbahasa Indonesia.
- Gemini yang gagal sementara (sibuk, kuota, timeout) **dicoba ulang satu kali** sebelum beralih ke mode LITE.
- Bila analisis tetap beralih ke **mode LITE**, halaman project menampilkan peringatan beserta alasannya.
- Label mode di halaman project kini mengikuti cara klip benar-benar dinilai, bukan Pengaturan saat ini.
- Penilaian Gemini memberi skor rendah untuk segmen **iklan, sponsor, atau promosi kanal**.

Uji render 3 video (podcast, berita, ceramah Inggris): ketiganya jadi MP4 1080×1920 dengan audio, subtitle
terbakar, dan durasi sesuai klip; unduhan dari UI berfungsi.

Masih terbuka: Smart Crop bisa meleset bila wajah tidak terdeteksi (terlihat pada podcast), di mode LITE promo
masih bisa jadi klip teratas, cache caption lama tetap dipakai, dan image Docker belum memasang Deno.

## v3.0-rc1 (2026-12-15)

Rilis kandidat setelah audit pra-rilis. Tidak ada fitur baru, semuanya perbaikan. Dari 25 temuan audit,
22 diperbaiki penuh, 1 sebagian, dan 2 ditunda. Rincian teknis ada di [`AUDIT-CLAUDE.md`](AUDIT-CLAUDE.md).

### Keamanan

- Tombol download hanya bisa mengambil hasil render. Sebelumnya file pengaturan, cookies, dan database
  juga bisa diunduh lewat alamat yang ditebak.
- Fitur ambil fakta dari artikel tidak bisa lagi dipakai membuka alamat jaringan internal.
- Link video diperiksa dari nama situsnya, bukan sekadar mengandung kata "youtube.com".
- Versi Docker hanya bisa dibuka dari komputer sendiri (kecuali sengaja kamu ubah).
- Upload ditolak bila izin pemrosesan tidak dicentang, juga di sisi server.
- Link dari daftar trending hanya boleh `http`/`https`.
- File `.env.local` dan variannya tidak ikut ter-commit ke git.
- Image Docker tidak lagi membawa isi folder `data/` (termasuk `settings.json`).
- Warna teks dan file overlay di editor timeline diperiksa sebelum diteruskan ke FFmpeg.

### Keandalan

- Render ulang klip yang sama tidak lagi menimpa hasil lama, dan menghapus satu riwayat tidak merusak yang lain.
- File audio perantara dibersihkan setelah dipakai, jadi disk tidak cepat penuh.
- FFmpeg yang macet dihentikan dengan pesan yang jelas.
- Whisper hanya dipakai bila kamu mengaktifkannya di Pengaturan.
- Dua proses untuk video yang sama tidak lagi saling mengganggu.
- "Potong jeda hening" sekarang jalan di Windows (sebelumnya selalu gagal bila ada jeda).
- Daftar job lama dibersihkan dari memori.
- Versi library dibatasi supaya instalasi di masa depan tidak rusak mendadak.
- Test otomatis berjalan di folder sementara: tidak menyentuh datamu dan tidak memakai API key-mu.

### Pengalaman pengguna

- `run.bat` memasang OpenCV agar Smart Crop benar-benar aktif, dan memberi peringatan bila gagal atau FFmpeg belum ada.
- Progres render ditampilkan dalam persen.
- Pesan error berupa kalimat yang bisa dibaca, bukan `[object Object]`.
- Proses panjang tidak lagi dianggap gagal setelah 10 menit.
- Bila server di-restart saat memproses, muncul penjelasan apa yang harus dilakukan.
- Bila AI atau pencarian gagal dan aplikasi beralih ke cara cadangan, penyebabnya tercatat di log.

### Dokumentasi

- Laporan audit pra-rilis beserta status akhir tiap temuan.
- Panduan menjalankan seluruh test dan peringatan bahwa evaluasi menimpa `data/eval.json`.

### Belum dikerjakan

- Merapikan kode yang terduplikasi di jalur analisis.
- Upload file sangat besar masih ditulis secara sinkron (dampaknya belum diukur).
- Endpoint `/api/render-nle` yang tidak dipakai tampilan masih ada.
