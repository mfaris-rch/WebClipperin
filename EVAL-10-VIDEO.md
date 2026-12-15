# Uji 10 Video YouTube Nyata

**Hasil: 9 dari 10 video berhasil dianalisis (90%).** Penilaian Gemini benar-benar terpakai pada 7 di antaranya.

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
