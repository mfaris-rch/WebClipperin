# Audit ClipKu AI v3.0 (pra-rilis portofolio)

> **Status: DITUTUP 2026-12-15.** 22 dari 25 temuan diperbaiki penuh, F17 diperbaiki sebagian, F16 dan F24
> ditunda dengan alasan. Status akhir tiap temuan dan hasil regresi clone bersih ada di **§7**.
> Tabel §3 dan bukti §4 di bawah adalah kondisi **saat audit** (commit `a5b2816`), bukan kondisi sekarang.

- **Tanggal audit:** 2026-12-14
- **Commit yang diaudit:** `a5b2816` (branch `main`, working tree bersih)
- **Cakupan:** `app/`, `static/`, `tests/`, `eval/`, `run.bat`, `run.sh`, Docker, skrip repo
- **Aturan yang dipatuhi:** kode aplikasi tidak diubah. `.env` tidak dibaca. Semua uji yang bisa merusak data dijalankan di **salinan bersih repo** (`git archive HEAD`) di folder scratchpad, bukan di `data/` milikmu.

Label status yang dipakai di laporan ini:

- **[RUN]**: terverifikasi karena aku menjalankannya sendiri.
- **[KODE]**: terverifikasi dari kode, alurnya jelas dan pasti.
- **[REPRO?]**: masih dugaan. Perlu reproduksi, caranya ditulis di kolom reproduksi.

---

## 1. Ringkasan arsitektur

**Entry point.** `run.bat` / `run.sh` / Docker memanggil `uvicorn app.main:app`. `app/main.py` memuat semua endpoint REST (±45 endpoint), job runner, dan me-mount `static/` di `/`.

**Modul utama**

| Modul | Peran |
|---|---|
| `app/main.py` | Endpoint FastAPI, model request, fungsi job (`do_analyze`, `do_analyze_upload`, `do_analyze_demo`, `do_render`, `do_render_top3`, `do_compilation`, `do_album`, `do_fact_video`), SSE |
| `app/pipeline.py` | yt-dlp (info, audio, video, rentang, caption), ffprobe/ffmpeg (trim, render, silence cut, musik, NLE, album, video fakta, kompilasi), smart crop OpenCV |
| `app/stt.py` | Transkrip dengan urutan caption YouTube, lalu faster-whisper (opsional), lalu fallback `audio+heatmap` |
| `app/analyzer.py` | Pemilihan kandidat klip, sentence snapping, skor 4 faktor, judul/hook/deskripsi Lite |
| `app/ai.py` | Gemini via `urllib` (key di header `X-goog-api-key`), fallback OpenAI-compatible. Gagal berarti `None` dan kembali ke Lite |
| `app/subtitles.py` | Generator ASS/SRT (7 gaya, karaoke, zona aman) |
| `app/db.py` | SQLite `data/clipku.db`: tabel `projects` dan `renders` |
| `app/config.py` | Loader `.env` (stdlib), `data/settings.json`, status layanan |
| `app/trending.py` | Radar trending, Threads, footage, ekstrak fakta artikel (fitur M8) |
| `static/app.js` | SPA Vanilla JS (4.132 baris), memakai `fetch` + `EventSource` |

**Alur inti (link YouTube sampai file klip)**

```
[UI] POST /api/info (opsional preview) -> POST /api/analyze {url} -> {job_id}
  do_analyze (ThreadPoolExecutor, max 2 worker):
    fetch_info (yt-dlp -> stealth -> HTTP polos -> cookies browser)
    download_audio -> data/{vid}.audio.* -> ffmpeg -> data/{vid}.wav (16k mono)
    stt.get_transcript: caption (data/{vid}.cap.*.json3|vtt|srt) / whisper / audio+heatmap
    pipeline.audio_energy + analyzer.find_clips (+ heatmap) -> [ai.rerank_clips bila FULL]
    db.save_project -> jobs[jid].result = {project_id, clips, ...}
[UI] GET /api/jobs/{id}/events (SSE, poll 0,45 dtk; fallback GET /api/jobs/{id} tiap 1,2 dtk)
[UI] POST /api/content (judul/hook/hashtag)  |  POST /api/render {project_id, clip_index, gaya...}
  do_render: download_video_range (video >180 dtk) / download_video -> trim_clip_accurate
    -> [silence cut] -> subtitle .ass/.srt -> [smart crop OpenCV] -> render_clip (ffmpeg)
    -> data/{vid}_{clipN}_{start}s_{fmt}.mp4 -> db.save_render
[UI] GET /api/download/{name}  (FileResponse dari data/)
```

**State.** Ada tiga lapis:

1. Status job disimpan **hanya di memori** (`jobs = {}`, `main.py:38`) dan hilang saat server restart.
2. Project dan riwayat render disimpan di SQLite.
3. Semua media (unduhan, wav, caption, hasil render, upload, cookies, settings) ditaruh rata di `data/`, kecuali `data/uploads/` dan `data/models/`.

**Frontend ke backend.** JSON REST + SSE, origin sama, tanpa auth, tanpa CORS. Upload memakai `multipart` lewat XHR agar ada progress.

---

## 2. Perintah yang dijalankan dan hasilnya (apa adanya)

| # | Perintah | Hasil |
|---|---|---|
| 1 | `git archive HEAD` lalu ekstrak ke `scratchpad\clone` | OK. Salinan bersih untuk semua uji |
| 2 | `.venv\Scripts\python -m unittest tests.<modul>` ×6 (di clone) | **19/19 lulus**: cleanup_and_delete 3 OK (6,5 dtk), m1_scoring 7 OK, m2_upload 2 OK (20 dtk), m3_m5_v3 3 OK (9,6 dtk), settings_validation 2 OK, titles_and_hooks 2 OK. Log m1 mencetak `Gemini API failed (OSError) model=gemini-4-hydrogen` (diharapkan, tanpa key) |
| 3 | `python eval/run_eval.py` (clone) | `Top-1 10/20 (50.0%)`, `Top-3 19/20 (95.0%)`, `Mean Best IoU 0.843 (overlap 34.7s)`. **Cocok dengan README** |
| 4 | `cmd /c run.bat` dari clone bersih (tanpa `.venv`) | Membuat venv, pip install, lalu `Uvicorn running on http://127.0.0.1:8000` dalam **±24 dtk**. `GET /` menghasilkan 200. `/api/settings` mengembalikan `ffmpeg_ok=True cv2_available=False smart_crop_setting=True smart_crop_effective=False`. Server lalu kumatikan (PID 9952) |
| 5 | `verify_audit.py` (skrip uji milikku, server in-process di clone, key/cookie **dummy**) | Lihat F01–F04, F11. Ringkas: kebocoran `settings.json`/`cookies.txt` terbukti, SSRF terbukti, alur demo, analisis, render, dan download **berhasil** (analisis demo 1,0 dtk, render 9:16 720p 16,6 dtk, unduhan 517 KB), render ulang menimpa file |
| 6 | `POST /api/render` dengan body salah (clip) | `422`, `detail` berupa **list** (lihat F11) |

Yang **tidak** dijalankan:

- Analisis link YouTube sungguhan. Alasannya: butuh jaringan ke YouTube dan menambah data. Alur yang sama sudah diuji lewat Mode Demo dan upload (test m2).
- Mode Gemini, karena butuh key.
- faster-whisper, karena tidak terpasang di venv.
- `docker compose up`.

---

## 3. Tabel temuan

Ringkasan: **1 × P0, 9 × P1, 14 × P2** (audit awal), ditambah F25 (P1) yang ditemukan saat perbaikan Hari 3. Bukti kode tiap ID ada di §4.

| ID | Sev | Lokasi | Masalah | Dampak ke pengguna | Cara reproduksi | Est |
|---|---|---|---|---|---|---|
| F01 | **P0** | `app/main.py:2008-2019`, `app/config.py:117-130`, `docker-compose.yml:6`, `Dockerfile:34` | `/api/download/{name}` menyajikan **file apa pun** di `data/`, termasuk `settings.json` (berisi `youtube_api_key` plaintext), `cookies.txt` (sesi login YouTube), dan `clipku.db`. Docker bind ke `0.0.0.0` dan port dipublish ke semua interface | Siapa pun yang bisa menjangkau port 8000 bisa mencuri cookie sesi YouTube dan API key tanpa login. Di Docker (opsi "tanpa install" di README), itu berarti semua perangkat di Wi-Fi yang sama, misalnya saat demo. Lewat `run.bat` (127.0.0.1) risikonya terbatas ke proses lokal | **[RUN]** `GET /api/download/settings.json` menghasilkan 200 dan body memuat key dummy. `GET /api/download/cookies.txt` menghasilkan 200 dan body memuat cookie dummy. `clipku.db` juga 200 | S |
| F02 | P1 | `app/trending.py:999-1010`, `app/main.py:1779-1788`, `app/pipeline.py:2124-2142` | SSRF: `extract-facts` mengambil URL `http*` apa pun dari server dan **mengembalikan isinya** (title, og:description, paragraf). `_download_asset` (render Video Fakta) mengambil `footage_url` dan `og_image_url` apa pun tanpa batas ukuran (`r.read()`) | Server bisa dipakai membaca layanan internal (router, `169.254.169.254`, port lokal). Menjadi P0 bila server terekspos ke LAN (lihat F01) | **[RUN]** HTTP server lokal di port acak, lalu `POST /api/trending/extract-facts {"url":"http://127.0.0.1:<port>/admin"}` menghasilkan `title='INTERNAL-ADMIN-PANEL'`, 2 fakta, dan server internal menerima hit `/admin` | S |
| F03 | P1 | `app/main.py:269-275`, `app/pipeline.py:170-178` | Validasi URL hanya **substring**: string apa pun yang memuat `youtube.com`/`tiktok.com`/`instagram.com` di mana saja dianggap valid, lalu diteruskan ke yt-dlp (generic extractor) | Input aneh lolos ke yt-dlp: SSRF lewat `/api/info` dan `/api/analyze`, plus `vid` yang tidak tervalidasi dipakai sebagai nama file di `data/` | **[RUN]** `valid_video_url('http://127.0.0.1:9/?youtube.com')`, `'http://169.254.169.254/latest#tiktok.com'`, dan `'file:///C:/Windows/win.ini?youtube.com'` **ketiganya lolos**. **[REPRO?]** perilaku yt-dlp setelahnya: jalankan `POST /api/info` dengan URL pertama sambil ada `python -m http.server 9` dan amati apakah ada hit | S |
| F04 | P1 | `app/main.py:799`, `app/main.py:755`, `app/main.py:1993-2004` | Nama output render bersifat **deterministik** (`{vid}_{clip}_{int(s)}s_{fmt}.mp4`, subtitle `{vid}_{clip}_{fmt}.ass/.srt` tanpa start). Render ulang klip yang sama, misalnya untuk membandingkan gaya, **menimpa** file lama, sementara DB menyimpan 2 baris yang menunjuk file yang sama | Hasil render lama hilang diam-diam. Menghapus satu entri riwayat ikut menghapus file entri lain, sehingga tombol download entri itu berakhir 404. Klip manual dengan rentang berbeda saling menimpa `.srt`/`.ass` | **[RUN]** Demo, lalu render clip 0 gaya `bold`, lalu render lagi gaya `pill`. Keduanya menghasilkan `up_demo_clipku_clip0_46s_9x16.mp4` dan DB berisi 2 baris dengan file sama. Setelah `DELETE` render terbaru, render lama masih di DB tetapi **filenya sudah tidak ada** | S |
| F05 | P1 | `tests/test_cleanup_and_delete.py:101`, `tests/test_settings_validation.py:14`, `tests/test_m2_upload.py:62-64` | Test suite memakai `data/` **asli**. `test_cleanup...` memanggil `POST /api/cleanup {"confirm":true}` yang menghapus **semua** file yang tidak direferensikan project. Test settings menulis ulang `settings.json`, dan test lain menambah baris DB serta file | Developer yang menjalankan test sesuai README kehilangan cache unduhan, upload yang belum dianalisis, dan watermark. Isi `data/` milikmu saat ini 3,66 GB | **[KODE]** Lihat bukti. Sengaja **tidak** kujalankan di repo asli. Di clone, test lulus dan memang menghapus file | M |
| F06 | P1 | `app/pipeline.py:405-410`, `app/main.py:2175` | File perantara unduhan audio `data/{vid}.audio.*` **tidak pernah dihapus** setelah dikonversi ke WAV. Tombol Cleanup juga melewatkan semua file berprefiks `vid` milik project aktif, sehingga file ini tidak pernah bisa dibersihkan selama project ada | Disk penuh pelan-pelan. Di `data/` milikmu ada 5 file `*.audio.*` sebesar ±1,23 GB (satu file `.audio.mp4` 1.069 MB) plus 939 MB `.wav` | **[RUN]** Listing `data/` (nama dan ukuran saja). **[KODE]** tidak ada `src.unlink()` setelah `sh(ffmpeg ... wav)` | S |
| F07 | P1 | `app/main.py:741-744`, `app/stt.py:5-8, 59, 91, 139` | Di render, Whisper **dipaksa aktif** bila faster-whisper terpasang (`available() or ...`), sehingga toggle Karaoke/Whisper di Pengaturan diabaikan. Model `small` diunduh otomatis saat render pertama, padahal docstring berjanji "tidak mengunduh model diam-diam". Model juga dimuat ulang tiap job karena `SpeechToTextService` dibuat baru per job | Setelah user `pip install faster-whisper` (disarankan README §5D), **setiap** render bertambah lama beberapa menit di CPU dan progress diam di 36%. Mematikan toggle tidak membantu | **[KODE]**. **[REPRO?]** `pip install faster-whisper`, set `whisper_karaoke=false`, render 1 klip, lalu amati pesan "Menyelaraskan timestamp kata (Whisper)..." dan durasi render | S |
| F08 | P1 | `app/pipeline.py:59-63`, `app/main.py:798-811`, `app/main.py:37` | `sh()` memanggil `subprocess.run` **tanpa timeout**, dan tidak ada progress ffmpeg selama render (progress berhenti di 60% "Merender clip" sampai selesai). Hanya ada 2 worker | Render 1080p/smart crop yang lama terlihat macet. Bila ffmpeg atau yt-dlp hang, satu worker terkunci selamanya, dan setelah 2 kejadian semua job baru terjebak di "Menunggu..." sampai server di-restart | **[KODE]** progress statis. **[REPRO?]** hang: render dari file video rusak atau input jaringan yang menggantung, lalu cek `GET /api/jobs/{id}` tidak pernah berubah | M |
| F09 | P1 | `run.bat:45-61`, `requirements.txt:13-15`, `app/config.py:31`, `README.md:72-79` | Di Windows, `run.bat` **tidak memeriksa FFmpeg** atau versi Python, dan **tidak memasang OpenCV**. Akibatnya Smart Crop, yang aktif secara default dan jadi fitur andalan di README, **mati diam-diam** di clone bersih. Instruksi Linux justru memasang opencv | Demo dari clone bersih tidak menampilkan Smart Crop. Tanpa FFmpeg, server tetap jalan tetapi analisis gagal dengan pesan mentah dari `friendly_error` (`"{prefix}: {msg}"`, `main.py:266`) | **[RUN]** clone dan `run.bat` menghasilkan `cv2_available=False smart_crop_effective=False`. **[REPRO?]** tanpa FFmpeg: rename sementara `ffmpeg.exe` di PATH, klik Mode Demo, lalu catat pesan error | S |
| F10 | P1 | `app/pipeline.py:446-469`, `app/main.py:713,755` | Dua job yang menyentuh video yang sama secara bersamaan (2 worker, misalnya Render Top 3 + render manual) memakai nama sementara yang sama (`{vid}_{h}p.video.*`, `{vid}_{clip}_cut.mp4`, `.ass` yang sama). `Path.rename` di Windows gagal bila target sudah ada | Salah satu render gagal ("Render gagal: [WinError 183]...") atau subtitle tertukar | **[REPRO?]** Analisis video YouTube >3 menit yang belum diunduh, lalu klik Render Top 3 dan segera render clip #1 secara manual. Amati error atau isi `.ass` | M |
| F11 | P2 | `static/app.js:145-152` | `api()` melempar `new Error(j.detail)`. Untuk error validasi FastAPI (422), `detail` adalah **list objek**, sehingga pesan yang tampil menjadi `"[object Object]"` | Pengguna awam melihat pesan yang tidak bisa dipahami | **[RUN]** `POST /api/render {"clip_index":"abc"}` menghasilkan `422`, `type(detail)=list`. **[KODE]** konversi ke string di `api()` | S |
| F12 | P2 | `app/main.py:38, 181-188, 1898-1903` | Status job hanya ada di memori, tidak pernah dibersihkan, dan hilang saat restart | Restart di tengah job membuat UI hanya menampilkan "Job tidak ditemukan." tanpa arahan. Memori bertambah sedikit demi sedikit | **[RUN]** `GET /api/jobs/doesnotexist` menghasilkan 404 "Job tidak ditemukan.". `len(jobs)` terus naik | M |
| F13 | P2 | `app/main.py:410-411, 507-508, 1092-1093, 1214-1215`, `app/trending.py:1039-1040, 289-290`, `app/pipeline.py:1778-1779` | `except Exception: pass` tanpa log di jalur AI rerank, konten, dan pencarian | Bila Gemini gagal karena bug parsing, pengguna diam-diam mendapat mode Lite dan developer tidak punya jejak. Debugging saat demo sulit | **[KODE]**. **[REPRO?]** Paksa `ai.rerank_clips` melempar `KeyError`: hasil `ai_mode=lite` tanpa log apa pun | S |
| F14 | P2 | `static/app.js:168-176`, `app/config.py:29` | Fallback polling punya timeout 10 menit, padahal video sampai 10 jam diizinkan | Bila SSE terputus (proxy/antivirus), job panjang dilaporkan "Timeout. Coba lagi." padahal masih berjalan, lalu user mengulang dan job jadi dobel | **[KODE]** | S |
| F15 | P2 | `requirements.txt:1-5`, `Dockerfile:21-22` | Semua dependency `>=` tanpa batas atas atau lock. Yang terpasang saat ini: fastapi 0.165.1, starlette 1.10.0, numpy 2.5.5, yt-dlp 2026.11.23, opencv 5.1 | Clone di masa depan bisa rusak karena breaking change | **[RUN]** `pip list` | S |
| F16 | P2 | `app/main.py:390-411 / 487-508 / 1074-1093`, `app/main.py:635-641 / 735-740`, `app/config.py:191` & `app/pipeline.py:942` | Duplikasi: blok rerank Gemini ×3, logika offset subtitle ×2, `cv2_available` ×2 | Perbaikan di satu tempat mudah terlewat di tempat lain | **[KODE]** | M |
| F17 | P2 | `app/pipeline.py:1359`, `app/stt.py:118-133, 160-164`, `app/subtitles.py:441`, `app/trending.py:453`, `app/main.py:278, 1255-1259` | Dead code (dicek dengan `git grep`): `face_track`, `get_words`/`transcribe_words` (memakai file bersama `tmp_clip.wav`), `words_to_ass`, `_fetch_youtube_trending`, alias `valid_youtube_url`, endpoint `/api/render-nle` (tidak dipanggil frontend) | Menambah beban baca bagi reviewer portofolio | **[KODE]** jumlah referensi = 1 (definisi saja) | S |
| F18 | P2 | `app/main.py:1142` | `consent: bool = Form(True)`: izin pemrosesan bernilai *default* true di server | Klaim "centang izin wajib" di README §9 tidak ditegakkan di backend | **[KODE]** `curl -F file=@a.mp4 /api/upload` tanpa field consent tetap diterima | S |
| F19 | P2 | `.gitignore:1`, `auto_sync_github.ps1:48-50` | `.gitignore` hanya `.env` (tidak mencakup `.env.local`, `.env.*`), sementara `auto_sync_github.ps1` menjalankan `git add -A` lalu `git push` otomatis tiap 10 dtk | Rahasia di file seperti `.env.local` atau cookies di root bisa ter-push ke GitHub publik tanpa review | **[RUN]** `git check-ignore .env.local` tidak menghasilkan apa-apa (tidak diabaikan). `.env` sendiri sudah diabaikan dan **tidak pernah** ada di riwayat git | S |
| F20 | P2 | `app/main.py:622-630`, `app/pipeline.py:2470-2478, 2535-2554` | NLE: `overlays[].file_path` dari klien dipakai langsung sebagai input ffmpeg (path lokal apa pun). `color`/`stroke_color`/`bg_color` disisipkan **tanpa escape** ke filtergraph | Nilai warna yang aneh (misalnya mengandung `:` atau `,`) membuat render gagal. Secara teori ada filtergraph injection dan file lokal bisa ikut terbaca ke video. Risikonya rendah karena tool lokal | **[KODE]**. **[REPRO?]** `POST /api/render` dengan `timeline.text_layers=[{"text":"x","color":"white:x=0,foo"}]`, lalu render gagal | S |
| F21 | P2 | `static/app.js:3942` (juga 3843, 4029, 4069) | Link artikel/trending dari feed eksternal memakai `esc(url)` tetapi skemanya tidak dicek | URL `javascript:` dari feed berbahaya bisa dieksekusi saat diklik | **[REPRO?]** Mock respons `/api/trending` dengan `related_articles[0].url="javascript:alert(1)"`, lalu klik link | S |
| F22 | P2 | `.dockerignore` | `data/uploads/`, `data/models/`, `data/*.json3`, `data/*.mp3`/`.flac` tidak dikecualikan | Build context Docker membengkak (upload audio dan lain-lain), build jadi lambat | **[KODE]** | S |
| F23 | P2 | `README.md:136-140`, `README.md:72-74` | README hanya mendaftar 3 dari 6 file test, tidak memperingatkan bahwa test menulis ke `data/`, dan langkah Windows tidak menyebut OpenCV | Reviewer menjalankan test yang tidak lengkap atau merusak data | **[KODE]** | S |
| F24 | P2 | `app/main.py:1156-1166` (juga album/visual upload) | Endpoint `async def` menulis file dengan `open()/write()` sinkron per 1 MB | Selama upload besar (≤2 GB), event loop terblokir per chunk sehingga SSE job lain tersendat | **[REPRO?]** Upload file 1–2 GB sambil memantau SSE job render lain, lalu ukur jeda antar event | S |
| F25 | P1 | `app/pipeline.py:1586` (`cut_silences`) | *Ditemukan saat Hari 3 (F10), ditambahkan setelah audit awal dengan persetujuan pemilik.* Daftar concat untuk potong jeda hening ditulis dengan `_ff_path()`, yaitu escaping untuk **filtergraph** (`C\:/Users/...`). Demuxer concat tidak memahaminya, jadi ffmpeg gagal membuka daftar. Tempat lain (`render_nle_timeline`, kompilasi) sudah memakai `as_posix()` dengan escaping kutip yang benar | Di Windows, render dengan **Potong jeda hening** aktif **selalu gagal** setiap kali ada jeda yang terdeteksi ("Render gagal: ... Error opening input ... _list.txt"). Fitur default OFF, jadi hanya kena saat pengguna menyalakannya | **[RUN]** `cut_silences(demo.mp4, 0, 20, [(2.0,3.5),(6.0,7.5)], dst)` menghasilkan `Error opening input file ..._list.txt. Invalid argument`. Isi baris daftar: `file 'C\:/Users/.../x_p0.mp4'` | S |

### Sudah diperiksa, tidak ditemukan masalah

- `.env` ada di `.gitignore` dan tidak pernah ter-commit (`git log --all -- .env` kosong).
- Tidak ada file rahasia yang ter-track.
- `GET /api/settings` mengembalikan `youtube_api_key: ''` **[RUN]**. Key Gemini dikirim lewat header, bukan URL (`ai.py:45`). Log Gemini hanya mencatat model dan kode error (`ai.py:57,70,80`).
- **Command injection:** semua `subprocess.run` memakai list argumen. Tidak ada `shell=True`, `os.system`, atau `os.popen` di `app/` (grep: 0). yt-dlp dipanggil lewat Python API, bukan CLI, sehingga argumen `-...` tidak bisa disisipkan.
- **XSS:** data server di `innerHTML` (`app.js`, 96 tempat) konsisten melewati `esc()`. Interpolasi template tanpa `esc` hanya angka atau nilai style.
- Watermark teks dengan apostrof (`Budi's clip`) dan titik dua (`Jam 10:30`) **ter-render dengan benar** **[RUN]**. Dugaan awalku keliru.
- `/api/download` menolak traversal `..` ke luar `data/`. Prefix check-nya tanpa pemisah path (`main.py:2011`, berbeda dengan `_safe_unlink_in_data` di `main.py:2053`), tetapi itu sudah tercakup oleh perbaikan F01.
- `ai_mode`, `max_duration`, dan setting lain divalidasi ketat (`config.py:88-123`, ada test-nya).

---

## 4. Bukti kode per temuan

**F01**: `app/main.py:2008-2019` (tanpa daftar file yang diizinkan):

```python
@app.get("/api/download/{name}")
def api_download(name: str):
    p = (pipeline.DATA / name).resolve()
    if not str(p).startswith(str(pipeline.DATA.resolve())) or not p.exists():
        raise HTTPException(404, "File tidak ditemukan.")
    ...
    return FileResponse(p, filename=name, media_type=media)
```

`app/config.py:130` menulis key ke `data/settings.json`:

```python
SETTINGS_PATH.write_text(json.dumps(cur, indent=2), encoding="utf-8")
```

`docker-compose.yml:6` `- "8000:8000"` dan `Dockerfile:34` `CMD [... "--host", "0.0.0.0" ...]`.

**F02**: `app/trending.py:999-1001`:

```python
if target.startswith("http"):
    try:
        raw_html = _http_get_text(target, timeout=12)
```

`app/pipeline.py:2126-2142`:

```python
if not u.startswith("http"): return None
... with urllib.request.urlopen(req, timeout=18) as r: ... out.write_bytes(r.read())
```

**F03**: `app/pipeline.py:170-173`:

```python
low = (url or "").strip().lower()
if "youtube.com" in low or "youtu.be" in low:
    return "youtube"
```

**F04**: `app/main.py:799`:

```python
out = pipeline.DATA / f"{vid}_{clip_tag}_{int(s)}s_{suffix}.mp4"
```

Bandingkan dengan jalur NLE (`main.py:666`), yang sudah memakai `uuid.uuid4().hex[:6]`. Lalu `main.py:755`:

```python
base = f"{vid}_{clip_tag}_{suffix}"
```

**F05**: `tests/test_cleanup_and_delete.py:101`:

```python
st3, res = self._req("POST", "/api/cleanup", {"confirm": True})
```

Ini berjalan terhadap `pipeline.DATA` asli. `tests/test_settings_validation.py:14`:

```python
config.save_settings(self._orig)
```

**F06**: `app/pipeline.py:405-410`:

```python
src = next((p for p in DATA.glob(f"{vid}.audio.*") if p.suffix != ".wav"), None)
...
sh(["ffmpeg", "-y", "-i", str(src), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)])
return wav   # src tidak pernah di-unlink
```

`app/main.py:2175`:

```python
if any(p.name.startswith(vid) for vid in active_vids if vid): continue
```

**F07**: `app/main.py:741-743`:

```python
use_whisper = stt.WhisperProvider.available() or bool(
    settings.get("whisper_karaoke") or settings.get("whisper_fallback")
)
```

`app/stt.py:91`:

```python
m = self._model("small")
```

`stt.py:59`:

```python
WhisperModel(name, device="cpu", compute_type="int8")
```

**F08**: `app/pipeline.py:59-60`:

```python
def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
```

`app/main.py:798`:

```python
setp(jid, 60, f"Merender clip {fmt}...")
```

Setelah baris ini tidak ada update progress sampai selesai.

**F09**: `run.bat:47`:

```bat
.venv\Scripts\python -m pip install -q -r requirements.txt
```

Tidak ada `where ffmpeg` dan tidak ada opencv. `requirements.txt:13-15` menandai opencv sebagai opsional, sementara `config.py:31` menulis `"smart_crop": True`.

**F10**: `app/pipeline.py:461-468`:

```python
src = next((p for p in DATA.glob(f"{vid}_{h}p.video.*")), None)
...
src.rename(mp4)
```

**F11**: `static/app.js:150-151`:

```js
const j = await r.json().catch(() => ({}));
if (!r.ok) throw new Error(j.detail || ("HTTP " + r.status));
```

**F12**: `app/main.py:38`:

```python
jobs = {}
```

`new_job()` hanya menambah entri. Tidak ada kode yang menghapusnya.

**F13**: `app/main.py:410-411`:

```python
except Exception:
    pass  # fallback lite
```

**F14**: `static/app.js:168`:

```js
async function pollJobFallback(jid, barEl, msgEl, opts = {}, timeoutMs = 600000)
```

**F15**: `requirements.txt:1-5`:

```
fastapi>=0.110
uvicorn>=0.29
python-multipart>=0.0.9
yt-dlp>=2024.8.6
numpy>=1.26
```

**F16**: Blok yang identik:

```python
reranked = ai.rerank_clips(clips) ... analyzer.compute_viral_score(c, llm_score=r["score"], mode=prov)
```

Blok ini muncul di `main.py:395-404`, `492-501`, dan `1078-1087`.

**F17**: Contohnya `app/stt.py:121`:

```python
clip_wav = pipeline.DATA / "tmp_clip.wav"
```

Ini dipakai di `transcribe_words`, yang hanya dipanggil oleh `get_words`, padahal `get_words` sendiri tidak pernah dipanggil.

**F18**: `app/main.py:1142`:

```python
consent: bool = Form(True),
```

**F19**: `auto_sync_github.ps1:48-50`:

```powershell
git add -A
git commit -m "auto-sync: $ts" | Out-Null
git push origin main
```

**F20**: `app/pipeline.py:2535, 2548`:

```python
color = (tl.get("color") or "#FFFFFF").strip()
f"fontsize={fs}:fontcolor={color}@{op:.2f}:"
```

`main.py:624`:

```python
fp = str(ov.get("file_path") or "").strip()
```

**F21**: `static/app.js:3942`:

```js
'<a class="tr-art-link" href="' + esc(a.url || "#") + '" target="_blank" ...
```

**F22**: Di `.dockerignore` tidak ada baris `data/uploads/`, `data/models/`, `data/*.json3`, `data/*.mp3`.

**F23**: `README.md:137-139` hanya memuat `test_m1_scoring.py`, `test_m2_upload.py`, dan `test_m3_m5_v3.py`.

**F24**: `app/main.py:1156-1166`:

```python
with open(dst, "wb") as out:
    while True:
        chunk = await file.read(1024 * 1024)
        ...
        out.write(chunk)
```

**F25**: `app/pipeline.py:1586` (`_ff_path` adalah escaping filtergraph, `pipeline.py:1643`):

```python
lst.write_text("".join(f"file '{_ff_path(p)}'\n" for p in parts),
               encoding="utf-8")
```

---

## 5. Quick wins (estimasi S, dampak besar)

1. **F01**: Batasi `/api/download` hanya untuk ekstensi hasil (`.mp4 .srt .ass .txt .jpg`) dan tolak `settings.json`, `cookies.txt`, `*.db`, `*.wav`. Ubah port compose menjadi `"127.0.0.1:8000:8000"`. Menutup satu-satunya P0.
2. **F04**: Tambahkan sufiks unik (seperti jalur NLE) ke nama output render dan file `.ass`/`.srt`. Riwayat tidak lagi saling menimpa.
3. **F06**: `src.unlink(missing_ok=True)` setelah konversi WAV. Hemat GB per video.
4. **F07**: Hapus `WhisperProvider.available() or` supaya toggle Pengaturan dihormati.
5. **F02 + F03**: Parse URL dengan `urllib.parse`, cocokkan *hostname* dengan allowlist domain (`youtube.com`, `youtu.be`, `tiktok.com`, `instagram.com` beserta subdomain). Untuk `extract-facts`/`_download_asset`: hanya `http(s)`, tolak IP privat/loopback/link-local, dan batasi ukuran unduhan.
6. **F09**: `run.bat` mengecek `where ffmpeg` dan menampilkan langkah install yang jelas. Putuskan apakah opencv masuk `requirements.txt` (rekomendasi: ya, karena Smart Crop default ON dan dijual di README).
7. **F11**: Di `api()`, ubah `detail` yang berbentuk array menjadi kalimat (`detail.map(d => d.msg).join("; ")`).
8. **F18**: `consent: bool = Form(False)`.

---

## 6. Rencana perbaikan 5 hari (berdasarkan severity)

Prinsip: perbaikan per temuan, setiap hari diakhiri dengan regresi (19 test + Mode Demo + 1 link YouTube nyata + 1 upload), dan tidak ada fitur baru.

| Hari | Fokus | Temuan | Hasil akhir hari |
|---|---|---|---|
| 1 | **Keamanan (P0, lalu P1 keamanan)** | F01, F02, F03 | `/api/download` memakai allowlist. Compose bind ke localhost. Validasi URL berbasis hostname. SSRF ditutup. Test baru untuk ketiganya |
| 2 | **Integritas data dan test** | F04, F06, F05 | Render tidak saling menimpa. Perantara audio dibersihkan. Test diisolasi ke direktori `data` sementara. Ini butuh override path `DATA` lewat env var khusus test; mohon persetujuan karena menyentuh `config`/`pipeline`/`db` |
| 3 | **Keandalan alur inti** | F08, F07, F10 | Timeout pada `sh()` dan yt-dlp. Progress render dari `ffmpeg -progress`. Whisper mengikuti setting. Nama file sementara unik per job |
| 4 | **UX onboarding dan error state** | F09, F11, F14, F12, F13, F23 | `run.bat` memeriksa FFmpeg. Pesan error manusiawi (422, FFmpeg hilang, job hilang setelah restart). Polling fallback tanpa batas 10 menit untuk job yang masih `running`. Log `logger.warning` di semua `except: pass`. README test dan opencv diperbarui |
| 5 | **Kebersihan repo dan P2 sisa** | F15, F17, F16, F18, F19, F20, F21, F22, F24 | `requirements.txt` dengan versi terkunci atau constraints (yt-dlp tetap bisa di-upgrade terpisah). Dead code dihapus, duplikasi rerank digabung ke satu helper. `.gitignore` `.env.*`. Escape atau validasi warna NLE. Cek skema `href`. `.dockerignore`. Penulisan upload via `run_in_threadpool`. Regresi penuh dan uji `run.bat` dari clone bersih |

Bila waktu habis, F16, F20, F22, dan F24 boleh ditunda setelah rilis karena tidak mengubah perilaku untuk pengguna demo.

---

## 7. Status akhir (penutupan audit, 2026-12-15)

Setiap perbaikan direproduksi dulu, lalu dibuktikan sebelum/sesudah. Satu perbaikan = satu commit
`fix: ... (AUDIT-<id>)`. Regression test ada di `tests/test_*_f<id>.py` (atau di test lama yang disebut).

| ID | Sev | Status | Commit | Catatan singkat |
|---|---|---|---|---|
| F01 | P0 | Diperbaiki | `a4d42e5`, `d7a9715` | `/api/download` hanya menyajikan file hasil render terdaftar. Compose bind ke `127.0.0.1` |
| F02 | P1 | Diperbaiki | `af00022` | Alamat internal/privat ditolak di ekstrak fakta dan unduh aset |
| F03 | P1 | Diperbaiki | `e3ef8b8` | Validasi link berdasarkan hostname, bukan substring |
| F04 | P1 | Diperbaiki | `6e2f668` | Stem file unik per render |
| F05 | P1 | Diperbaiki | `852ce98`, `3bfae69` | `tests/_isolation.py`: data sementara, API key dikosongkan |
| F06 | P1 | Diperbaiki | `fdeddae` | Perantara `*.audio.*` dihapus setelah WAV jadi |
| F07 | P1 | Diperbaiki | `13b1e47` | Whisper hanya bila diaktifkan di Pengaturan |
| F08 | P1 | Diperbaiki | `4552ab3` | Watchdog ffmpeg + progress render |
| F09 | P1 | Diperbaiki | `4a9f09d` | `run.bat` memasang OpenCV, memperingatkan bila gagal/FFmpeg hilang |
| F10 | P1 | Diperbaiki | `cb74c08` | Nama file sementara unik per job |
| F11 | P2 | Diperbaiki | `214b7b6` | Error 422 jadi kalimat, bukan `[object Object]` |
| F12 | P2 | Diperbaiki | `4a24477` | Job lama dibuang dari memori, pesan jelas saat job hilang |
| F13 | P2 | Diperbaiki | `0980c5d` | Fallback AI/trending/pencarian tercatat di log |
| F14 | P2 | Diperbaiki | `898dc98` | Polling cadangan tidak menyerah selama job masih berjalan |
| F15 | P2 | Diperbaiki | `a8a5161` | Batas atas versi mayor untuk dependency wajib. yt-dlp sengaja terbuka. Lockfile penuh **ditunda** (lihat bawah) |
| F16 | P2 | **Ditunda** | – | Lihat alasan di bawah |
| F17 | P2 | Diperbaiki **sebagian** | `87f748d` | 5 fungsi mati dihapus (61 baris). `/api/render-nle` **ditunda**. Koreksi audit: `valid_youtube_url` **bukan** kode mati, karena alias ini dipanggil di 4 tempat |
| F18 | P2 | Diperbaiki | `3acf013` | `consent` default `False`. Upload tanpa field izin = 400. Sebelumnya 200 + job dibuat **[RUN]** |
| F19 | P2 | Diperbaiki | `a433fe4` | `.env.*` diabaikan, `.env.example` tetap di-track. Sebelumnya `.env.local` tidak diabaikan **[RUN]** |
| F20 | P2 | Diperbaiki | `f7656ec` | Warna teks NLE divalidasi (hex 6/8 digit atau nama warna). `file_path` overlay hanya file media di `data/`. Sebelumnya warna `white:x=0,foo` membuat render gagal (`No option name near ...`) **[RUN]** |
| F21 | P2 | Diperbaiki | `6e7b9f7` | `safeUrl()` untuk 7 URL eksternal (`href`, `iframe src`, `window.open`). Sebelumnya `href="javascript:..."` lolos **[RUN]** |
| F22 | P2 | Diperbaiki | `daf56c9` | `.dockerignore` memakai allowlist `data/*` + `!data/eval.json`. Sebelumnya 29 file/13,9 MB dari `data/` ikut ke build context, **termasuk `data/settings.json`** **[RUN, simulasi aturan; daemon Docker mati]** |
| F23 | P2 | Diperbaiki | `51a3950` | README menjalankan semua test dan menjelaskan isolasi |
| F24 | P2 | **Ditunda** | – | Lihat alasan di bawah |
| F25 | P1 | Diperbaiki | `5a2d63d` | Daftar concat potong-jeda memakai escaping yang benar |

### Ditunda setelah rilis portofolio (alasan dan estimasi)

| ID | Alasan ditunda | Estimasi |
|---|---|---|
| F16 (duplikasi rerank ×3, offset subtitle ×2, `cv2_available` ×2) | Blok rerank ada di `do_analyze`, `do_analyze_upload`, dan `do_analyze_demo`, offset subtitle ada di `do_render`: semuanya **alur inti**. Jalur FULL (Gemini) tidak bisa diuji end-to-end tanpa API key, sehingga refaktor yang "tidak mengubah perilaku" tidak bisa dibuktikan minggu ini. Bila tersentuh, eval juga wajib diulang. Risiko > manfaat sebelum rilis | M: ½–1 hari (helper `_apply_rerank()` + test mock Gemini untuk 3 pemanggil + eval) |
| F24 (`open()/write()` sinkron di endpoint upload `async`) | Menyentuh **upload** (alur inti) dan dampaknya masih **[REPRO?]**: menulis 1 MB ke disk lokal biasanya ±1 ms, jadi jeda SSE belum terbukti. Membuktikannya butuh upload 1–2 GB sambil mengukur jeda antar-event, dan perbaikannya (`run_in_threadpool`) menyentuh 3 endpoint upload | S: 2–3 jam (ukur dulu, baru perbaiki bila terbukti) |
| F17, bagian `/api/render-nle` | Endpoint publik, walau tidak dipanggil `static/app.js`. Menghapusnya = menghapus fitur/API, dan itu dilarang scope freeze (CLAUDE.md) | S: 30 menit + keputusan pemilik |
| F15, lockfile penuh | Pin versi persis (mis. `constraints.txt`) perlu diuji per platform/versi Python (wheel numpy/OpenCV). Batas atas mayor sudah menutup risiko utama | S–M: ½ hari |

### Regresi penuh dari clone bersih (2026-12-15, HEAD `a8a5161`)

Clone: `git clone --no-hardlinks` ke folder scratchpad baru (tanpa `.venv`, tanpa `.env`, `data/` hanya `eval.json`).
Semua langkah mengikuti README apa adanya. Repo asli dan `data/` asli tidak disentuh (`git status` tetap bersih).

| # | Langkah | Hasil |
|---|---|---|
| 1 | `run.bat` (dijalankan dengan path lengkap, setara double-click) | Membuat `.venv`, memasang requirements, lalu OpenCV. `Uvicorn running on http://127.0.0.1:8000` dalam **62 dtk**. Tidak ada `[GAGAL]`/`[PERINGATAN]` |
| 2 | `GET /` | **200**, title "ClipKu AI — AI Shorts Clipper" |
| 3 | Smart Crop (`GET /api/settings`) | `cv2_available=true`, `smart_crop_effective=true`, `ffmpeg_ok=true` (OpenCV 5.1.0). Terpasang: fastapi 0.168.1, starlette 1.10.0, uvicorn 0.57.0, numpy 2.5.5, yt-dlp 2026.12.12 (versi lebih baru dari venv dev, tetap dalam batas F15) |
| 4 | Analisis YouTube sungguhan (`_sPyXKGjs0c`, 34:40) | `done` dalam **27 dtk**, `transcript_source=caption`, `ai_mode=lite`, 6 klip (teratas 5,2–47,7 dtk, skor 50) |
| 5 | Render klip #1 (9:16, subtitle ON, Smart Crop dari setting) | `done` dalam **94 dtk**. Progress ffmpeg 9%→99% terlihat. `smart_crop_applied=true` |
| 6 | Download MP4 + subtitle | MP4 200 (11,1 MB, h264 1080×1920 + aac, 42,5 dtk), `.srt` 200, `.ass` 200. Subtitle ter-burn (dicek dari frame detik ke-6). `GET /api/download/clipku.db` → 404 |
| 7 | Suite test (`.venv\Scripts\python -m unittest discover -s tests -p "test_*.py"`) | **82 test, OK**, 0 skip, 134 dtk |
| 8 | Eval di clone (`python eval/run_eval.py`, dengan pengaman cwd = clone) | Top-1 **50.0%** (10/20), Top-3 **95.0%** (19/20), Mean Best IoU **0.843** (overlap 34,7 dtk), **sama dengan README**. Juga lulus dengan `python -S` (tanpa paket apa pun). Satu-satunya perubahan di clone: `generated_at` di `data/eval.json`, sesuai peringatan README |

Tidak ada langkah README yang gagal atau membingungkan, jadi tidak ada perbaikan dokumentasi tambahan.
Satu catatan untuk menjalankan dari shell otomatis (bukan bug repo): bila environment memasang
`NoDefaultCurrentDirectoryInExePath=1`, `cmd /c run.bat` gagal dengan "not recognized". Panggil dengan path
lengkap (`cmd /c "<repo>\run.bat"`). Double-click dari Explorer tidak terpengaruh.

Tidak diuji: `docker compose up --build` (daemon Docker tidak berjalan), mode Gemini (butuh key), faster-whisper (tidak terpasang).
