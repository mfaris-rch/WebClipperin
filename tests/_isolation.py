"""Isolasi test suite dari data/ asli (AUDIT-F05).

WAJIB di-import di setiap file test SEBELUM `from app import ...`:

    sys.path.insert(0, str(ROOT))
    from tests import _isolation  # noqa: E402,F401

Efek: CLIPKU_DATA_DIR diarahkan ke folder sementara (berisi salinan data/eval.json),
sehingga clipku.db, settings.json, unduhan, render, dan /api/cleanup di test tidak pernah
menyentuh data/ milik pengguna. Bila app sudah ter-import dengan data/ asli -> gagal keras.
"""
import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REAL_DATA = (ROOT / "data").resolve()


def _fail(msg):
    raise RuntimeError(f"[AUDIT-F05] {msg} Test dihentikan agar data/ asli aman.")


def _cleanup(path):
    import gc
    gc.collect()  # tutup koneksi sqlite yang masih menggantung agar clipku.db bisa dihapus (Windows)
    shutil.rmtree(path, ignore_errors=True)


# Kredensial dari .env tidak boleh terpakai saat test (kuota/biaya API & data terkirim keluar).
# load_dotenv() tidak menimpa env yang sudah ada, jadi nilai kosong di sini menetralkan .env.
CREDENTIAL_VARS = (
    "GEMINI_API_KEY", "AI_API_KEY", "YOUTUBE_API_KEY", "X_BEARER_TOKEN", "TWITTER_BEARER_TOKEN",
    "PEXELS_API_KEY", "PIXABAY_API_KEY", "GOOGLE_CSE_KEY", "GOOGLE_CSE_CX",
)
for _k in CREDENTIAL_VARS:
    os.environ[_k] = ""

if "app.config" in sys.modules:
    if Path(sys.modules["app.config"].DATA).resolve() == REAL_DATA:
        _fail("Modul app sudah ter-import dengan data/ asli sebelum tests._isolation.")
elif not os.environ.get("CLIPKU_DATA_DIR"):
    _tmp = Path(tempfile.mkdtemp(prefix="clipku_test_data_"))
    os.environ["CLIPKU_DATA_DIR"] = str(_tmp)
    if (REAL_DATA / "eval.json").is_file():  # file ter-track git, dibaca untuk test /api/eval
        shutil.copy2(REAL_DATA / "eval.json", _tmp / "eval.json")
    atexit.register(_cleanup, _tmp)

if Path(os.environ.get("CLIPKU_DATA_DIR", "")).resolve() == REAL_DATA:
    _fail("CLIPKU_DATA_DIR menunjuk ke data/ asli.")

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from app import config  # noqa: E402

if config.DATA.resolve() == REAL_DATA:
    _fail("config.DATA masih menunjuk ke data/ asli.")

TEST_DATA = config.DATA
