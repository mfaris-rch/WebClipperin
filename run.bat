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

echo.
echo ============================================================
echo  ClipKu jalan! Buka di browser:  http://localhost:8000
echo  Tutup jendela ini untuk berhenti.
echo ============================================================
echo.
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
