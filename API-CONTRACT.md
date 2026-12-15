# API-CONTRACT — endpoint yang dipakai UI ClipKu AI (v3.0.1)

Dokumen ini disusun dari `app/main.py` dan `static/app.js`. Tidak ada nilai rahasia di dalamnya.
Server: FastAPI di `http://127.0.0.1:8000`. Semua body JSON kecuali disebut lain. Error validasi: HTTP 4xx dengan
`{"detail": "pesan Indonesia yang bisa ditindaklanjuti"}`; tampilkan `detail` apa adanya.
Frontend memanggil lewat `api(method, path, body)`; data server yang masuk `innerHTML` wajib lewat `esc()`.

## 1. Pola job (dipakai hampir semua proses panjang)

Endpoint pemicu mengembalikan `{"job_id": "<12 hex>"}`. Progres diikuti lewat SSE, dengan polling sebagai cadangan.

**Objek job** (`GET /api/jobs/{id}` dan payload SSE):

| Field | Isi |
|---|---|
| `id`, `type` | id job; `analyze`, `upload`, `demo`, `render`, `render_nle`, `render_top3`, `compilation`, `album`, `fact_video` |
| `status` | `queued` → `running` → `done` atau `error` |
| `stage` | `queued`, `downloading`, `transcribing`, `scoring`, `rendering`, `running`, `done`, `failed` |
| `progress` | 0–100 |
| `message` | teks status untuk pengguna |
| `items` | untuk batch (Top 3): `[{status, ...}]` |
| `result` | objek hasil bila `status=done`, selain itu `null` |
| `error` | pesan bila `status=error` |

- `GET /api/jobs/{id}` → objek job lengkap. 404 `detail` = "Job tidak ditemukan..." (job hanya di memori, dibuang 6 jam setelah selesai atau saat server restart).
- `GET /api/jobs/{id}/events` → **SSE** (`text/event-stream`).
  - Tiap event: `data: {json}\n\n` dengan field `id, type, status, stage, progress, message, items, result, error`.
  - Event dikirim hanya saat ada perubahan. Heartbeat `: keep-alive` tiap ±15 dtk.
  - Stream ditutup oleh server saat `status` = `done` atau `error`.
  - Bila SSE putus, UI jatuh ke polling `GET /api/jobs/{id}` (`pollJob`).

## 2. Endpoint

### Analisis dan project
| Method Path | Request | Response |
|---|---|---|
| `POST /api/info` | `{url}` | `{info:{...metadata video}}`; 400 bila URL tidak valid atau video tidak bisa diakses |
| `POST /api/analyze` | `{url}` | `{job_id}` |
| `POST /api/upload` | `multipart/form-data`: `file` (MP4/MOV, maks 2 GB), `subtitle` (opsional `.srt`/`.vtt`), `consent` (wajib `true`) | `{job_id}`; 400 bila `consent` kosong, 413 bila terlalu besar |
| `POST /api/demo` | tanpa body | `{job_id}` (tidak butuh internet) |
| `GET /api/projects` | – | `{projects:[...]}` |
| `GET /api/projects/{pid}` | – | `{project_id, project_type, info, transcript_source, transcript_note, ai_mode, ai_provider, ai_note, clips[], renders[]}` |
| `DELETE /api/projects/{pid}` | – | `{ok, deleted_files}` |
| `GET /api/projects/{pid}/excerpt?start=&end=` | query | `{clip:{...klip manual}}`; 400 bila rentang < 1 dtk |
| `GET /api/projects/{pid}/media` | – | stream video lokal (HTTP Range) untuk pemutar pratinjau; 404 bila tidak ada file lokal |
| `POST /api/content` | `{project_id, clip_index (-1 = manual), start?, end?}` | `{titles[], recommended, hook, caption, hashtags[], mode:"full"\|"lite"}` |

**Hasil job analisis** (`do_analyze`, `do_analyze_upload`, `do_analyze_demo`): `result = {project_id, info, transcript_source, transcript_note?, ai_mode, ai_provider, ai_note, clips[], n_segments}`.

### Render klip
| Method Path | Request | Response |
|---|---|---|
| `POST /api/render` | `RenderReq` (di bawah) | `{job_id}` |
| `POST /api/render-nle` | `RenderReq` yang sama (tidak dipakai UI sekarang) | `{job_id}` |
| `POST /api/jobs/{job_id_atau_project_id}/render-top3` | `BatchRenderReq` opsional | `{job_id, project_id}`; 404 bila tidak ditemukan |
| `GET /api/download/{name}` | – | file (hanya hasil render sah); 404 bila tidak ada |
| `DELETE /api/renders/{rid}` | – | `{ok:true}` |

**`RenderReq`** (field dengan default boleh dihilangkan):

| Field | Tipe / default | Catatan |
|---|---|---|
| `project_id` | string, wajib | |
| `clip_index` | int, wajib | |
| `title` | `""` | |
| `start`, `end` | float atau null | detik; rentang manual, minimal 1 dtk |
| `format` | `"9:16"` | `9:16`, `1:1`, `16:9` |
| `video_quality` | null | `720p` atau `1080p`; null = ikut Pengaturan |
| `crop_position` | `"center"` | `left`, `center`, `right` |
| **`crop_x`** | float atau null | **0.0–1.0 titik tengah jendela crop manual** (lihat §3) |
| `subtitle_enabled` | true | |
| `subtitle_style` | `"bold"` | `clean`, `bold`, `highlight`, `pill`, `hormozi`, `mega_impact`, `minimal` |
| `subtitle_size` | `"M"` | `S`, `M`, `L` |
| `subtitle_position` | `"bottom"` | `top`, `center`, `bottom` |
| `subtitle_offset_ms` / `subtitle_offset_sec` | null | kalibrasi |
| `hashtags` | `[]` | |
| `smart_crop`, `silence_cut`, `music` | null | null = ikut Pengaturan |
| `highlight_color` | `"yellow"` | `blue, yellow, green, cyan, pink, orange, red, white` |
| `social_preset` | `"tiktok"` | `tiktok`, `reels`, `shorts` |
| `split` | null | `left`, `right`, `podcast` (khusus 9:16) |
| `bg_blur` | false | khusus 9:16 |
| `watermark_text`, `watermark_pos` | `""`, `"top-right"` | 4 sudut |
| `watermark_image_data` | null | data URL base64 png/jpg/webp/gif |
| `timeline`, `timeline_state` | null | objek editor NLE (bentuk di bawah) |

**Bentuk `timeline_state`** (dari `buildEditorTimelineState()`): `{aspect_ratio, fps, ripple_enabled, total_duration, video_segments[{id,sourceStart,sourceEnd,timelineStart,timelineEnd}], overlays[{id,file_id,media_type,name,start,end,x,y,scale,rotation,opacity}], text_layers[{id,text,font,size,color,strokeW,strokeColor,bg,align,start,end,x,y,scale,rotation,opacity}], subtitle_config{enabled,style,size,position,highlight_color,social_preset,offset_ms}, framing_config{crop_position,layout,bg_blur,smart_crop,video_quality,silence_cut,music,watermark_text,watermark_pos}}`.
Satu segmen tanpa overlay/teks memakai jalur render biasa; selebihnya jalur NLE.

**Hasil job render** (`result`): `{file:"/api/download/<nama>.mp4", filename, title, description, duration, format, start, end, smart_crop_applied, crop_mode:"manual"|"smart"|"auto", crop_x, duo_detected, silences_cut, music, srt?, ass?}`.
Output selalu CFR dengan fps sama dengan sumber (maks 60).

**`BatchRenderReq`** (Top 3): `{format:"9:16", video_quality, subtitle_enabled:true, subtitle_style:"pill", subtitle_size:"M", subtitle_position:"bottom", subtitle_offset_ms, subtitle_offset_sec, highlight_color:"blue", social_preset:"tiktok", smart_crop, silence_cut, music}`.
Hasil: `result = {project_id, completed, total, items[], renders[]}`.

### Alat tambahan
| Method Path | Request | Response |
|---|---|---|
| `POST /api/search-shorts` | `{q, max_results:12}` | daftar hasil pencarian |
| `POST /api/compilation` | `{items:[{url,start,end?}], title}` | `{job_id}`; result `{project_id,title,file,download_url,duration,width,height,has_audio,n_clips}` |
| `POST /api/album/audio` | multipart audio | `{audio_id, title, duration}` (id `aud_…`) |
| `POST /api/album/visual` | multipart visual | `{file_id, type, duration, filename}` (id `vis_…`) |
| `POST /api/album` | `{visual:{type,file_id?,url?}, tracks:[{audio_id,title?}], title, format:"16:9", crossfade, show_titles}` | `{job_id}`; result `{project_id,title,format,file,tracklist_file,download_url,tracklist_url,duration,width,height,n_tracks,track_starts}` |
| `GET /api/trending?...` · `POST /api/trending` | `{country:"ID", category:"all", refresh:false}` | daftar topik trending |
| `POST /api/trending/preview-stream` | `{url}` | info stream pratinjau |
| `GET/POST /api/trending/threads` | `q` / `{q}` | daftar thread |
| `POST /api/trending/generate-ig` | `{topic, category, articles[]}` | konten IG |
| `POST /api/trending/footage` | `{q, orientation:"portrait"}` | daftar footage |
| `POST /api/trending/extract-facts` | `{url,title,media,date}` | fakta hasil ekstraksi |
| `POST /api/trending/screenshot` | multipart | `{file_id, source_label, filename}` (id `scr_…`; dipakai sebagai `screenshot_file_id`) |
| `POST /api/trending/render-video` | `{title, segments:[{type,text,source_label,duration,og_image_url,screenshot_file_id,footage_url,footage_type,source_platform,license_label}]}` | `{job_id}`; result `{project_id,title,file,download_url,duration,width,height,n_segments}` |

### Pengaturan dan pemeliharaan
| Method Path | Request | Response |
|---|---|---|
| `GET /api/settings` | – | `{settings, ai_configured, ai_provider, ai_mode_effective, ai_model, gemini_ok, gemini_status, youtube_api_configured, youtube_trend_source, whisper_available, whisper_karaoke_effective, cv2_available, smart_crop_effective, ffmpeg_ok, ffmpeg_version, cookies_txt, version}` |
| `POST /api/settings` | `{patch:{<key>:<nilai>}}` | `{settings, youtube_api_configured, youtube_trend_source}`; 400 bila patch tidak valid |
| `POST /api/cookies` | `{content}` (teks cookies.txt tempelan pengguna) | `{ok,size}` |
| `DELETE /api/cookies` | – | `{ok:true}` |
| `POST /api/cleanup` | `{confirm:true}` | `{deleted, freed_mb}`; 400 tanpa `confirm` |
| `GET /api/eval` | – | `{available, ...ringkasan eval}` |

- Key pengaturan yang sah: `ai_mode, subtitle_enabled, subtitle_style, subtitle_size, subtitle_position, subtitle_offset_ms, format, video_quality, crop_position, whisper_karaoke, whisper_fallback, max_duration, smart_crop, silence_cut, music, highlight_color, social_preset, youtube_api_key`.
- `settings.youtube_api_key` **selalu `""`** di respons; API key tidak pernah dikirim ke frontend. Key tidak boleh ditambah (scope freeze).
- `POST /api/cookies` dan `POST /api/cleanup` menyentuh data pengguna; UI wajib meminta konfirmasi.

## 3. Kontrak `crop_x`

Lihat `CLAUDE.md` bagian "Kontrak API untuk rombak UI: titik crop manual". Ringkasnya:
- `0.0` paling kiri, `0.5` tengah, `1.0` paling kanan; titik tengah jendela, dijepit agar tetap di dalam frame.
- Diisi → Smart Crop dilewati, statis untuk seluruh klip. Null/tidak dikirim → otomatis.
- Hanya 9:16 tanpa `split`/`bg_blur`. Di luar 0..1, NaN, atau Infinity → HTTP 400 dengan pesan menyebut `crop_x`.
- Hasil memuat `crop_mode` dan `crop_x`.

## 4. Catatan untuk desain ulang
- Nama field di atas tidak boleh diubah tanpa mengubah backend dan test.
- Bentuk objek `clips[]` (skor, alasan, judul, hook) ada di respons `GET /api/projects/{pid}`; ambil contoh nyata dari Mode Demo (`POST /api/demo`).
- Pesan error berbahasa Indonesia santai dan sudah bisa ditindaklanjuti; tampilkan apa adanya.
