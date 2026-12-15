#!/bin/bash
# Jalankan ClipKu: buka http://localhost:8000 di browser
cd "$(dirname "$0")"
# Pakai system CA bundle (dibutuhkan bila jaringan memakai TLS proxy)
export SSL_CERT_FILE="${SSL_CERT_FILE:-/etc/ssl/certs/ca-certificates.crt}"
export REQUESTS_CA_BUNDLE="${REQUESTS_CA_BUNDLE:-/etc/ssl/certs/ca-certificates.crt}"
# yt-dlp memakai Deno untuk tantangan JavaScript YouTube; tanpa Deno = peringatan, bukan gagal.
if ! command -v deno >/dev/null 2>&1; then
  echo "[PERINGATAN] Deno belum terpasang; sebagian video YouTube bisa gagal diunduh."
  echo "  Pasang: curl -fsSL https://deno.land/install.sh | sh   (lalu buka terminal baru)"
fi
exec .venv/bin/python -m uvicorn app.main:app --host "${HOST:-127.0.0.1}" --port "${PORT:-8000}"
