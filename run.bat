@echo off
REM ============================================================
REM  ClipKu - Jalankan web tool di Windows
REM  Cara pakai: double-click file ini, lalu buka http://localhost:8000
REM ============================================================
cd /d "%~dp0"

echo Mencari Python...
set "PYCMD="
python --version >nul 2>&1
if not errorlevel 1 set "PYCMD=python"
if not defined PYCMD (
  py -3 --version >nul 2>&1
  if not errorlevel 1 set "PYCMD=py -3"
)
if defined PYCMD goto :foundpy

echo.
echo [GAGAL] Python tidak ditemukan di PATH.
echo Lakukan ini dulu, lalu double-click lagi file ini:
echo   1. Tutup semua jendela cmd, buka cmd BARU
echo   2. Ketik: python --version
echo      Kalau masih "not found": winget install Python.Python.3.12
echo      lalu tutup cmd dan buka lagi.
echo.
pause
exit /b 1

:foundpy
echo Ditemukan:
%PYCMD% --version

if exist .venv goto :skipvenv
echo.
echo Membuat virtual environment - hanya sekali saja...
%PYCMD% -m venv .venv
if errorlevel 1 (
  echo [GAGAL] Tidak bisa membuat virtual environment.
  echo Coba install ulang Python dari python.org dan centang "Add python.exe to PATH".
  pause
  exit /b 1
)
:skipvenv

echo.
echo Menginstall dependencies - hanya lama saat pertama kali...
.venv\Scripts\python -m pip install -q -r requirements.txt
if errorlevel 1 (
  echo [GAGAL] Install dependencies gagal. Periksa koneksi internet,
  echo lalu double-click lagi file ini.
  pause
  exit /b 1
)

REM Smart Crop aktif default dan butuh OpenCV. Gagal install = peringatan, bukan diam.
.venv\Scripts\python -c "import cv2" >nul 2>&1
if not errorlevel 1 goto :cv2ok
echo.
echo Menginstall OpenCV untuk Smart Crop - hanya sekali saja...
.venv\Scripts\python -m pip install -q opencv-python-headless
if not errorlevel 1 goto :cv2ok
echo.
echo [PERINGATAN] OpenCV gagal diinstall, jadi Smart Crop - kamera mengikuti
echo wajah/pembicara - TIDAK AKTIF. Video tetap di-crop, tapi selalu ke tengah.
echo Cara memperbaiki: periksa koneksi internet, tutup jendela ini, lalu
echo double-click lagi run.bat. Atau jalankan manual:
echo   .venv\Scripts\python -m pip install opencv-python-headless
:cv2ok

where ffmpeg >nul 2>&1
if not errorlevel 1 goto :ffok
echo.
echo [PERINGATAN] FFmpeg tidak ditemukan di PATH. Analisis dan render video
echo TIDAK akan berhasil sampai FFmpeg terpasang. Cara memasang:
echo   1. Buka cmd lalu ketik: winget install Gyan.FFmpeg
echo   2. Tutup jendela ini, buka cmd BARU, lalu double-click lagi run.bat
:ffok

REM yt-dlp memakai Deno untuk menjawab tantangan JavaScript YouTube. Tanpa Deno = peringatan, bukan gagal.
where deno >nul 2>&1
if not errorlevel 1 goto :denook
echo.
echo [PERINGATAN] Deno belum terpasang. yt-dlp memakainya untuk menjawab tantangan
echo JavaScript dari YouTube; tanpa Deno sebagian format video bisa tidak tersedia
echo dan unduhan lebih mudah gagal. Aplikasi tetap jalan. Cara memasang:
echo   1. Buka cmd lalu ketik: winget install DenoLand.Deno
echo   2. Tutup jendela ini, buka cmd BARU, lalu double-click lagi run.bat
:denook

echo.
echo ============================================================
echo  ClipKu jalan! Buka di browser:  http://localhost:8000
echo  Tutup jendela ini untuk berhenti.
echo ============================================================
echo.
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
