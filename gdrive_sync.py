"""
gdrive_sync.py
Modul sinkronisasi foto Photobox ke Google Drive via Google Apps Script Web App.
Mendukung 9-digit session counter (000000001, 000000002, dst.)
dan upload asinkron di background thread agar tidak menghambat Kiosk UI.
"""
import base64
import json
import mimetypes
import os
import threading
import time
import requests

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CAPTURES_DIR = os.path.join(BASE_DIR, "captures")
COUNTER_FILE = os.path.join(CAPTURES_DIR, "session_counter.json")


def load_local_env():
    """Membaca file .env lokal secara otomatis tanpa memerlukan paket python-dotenv."""
    env_file = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_file):
        try:
            with open(env_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
        except Exception as e:
            print(f"[!] Error membaca .env: {e}")


load_local_env()

# URL Google Apps Script Web App (bisa diisi via .env atau langsung di sini)
GDRIVE_SCRIPT_URL = os.environ.get(
    "GDRIVE_SCRIPT_URL",
    "https://script.google.com/macros/s/AKfycbxonisKAGWggAWFNKo2oEm0-EFTM81TxAsFRZowANSwpI3AbYvS5kvB6XPZt8LVokkg/exec"
).strip()


def get_next_session_id() -> str:
    """
    Menghasilkan 9 digit ID sesi berurutan:
    000000001, 000000002, 000000003, dst.
    Tersimpan persisten di session_counter.json.
    """
    os.makedirs(CAPTURES_DIR, exist_ok=True)
    counter = 1
    if os.path.exists(COUNTER_FILE):
        try:
            with open(COUNTER_FILE, "r") as f:
                data = json.load(f)
                counter = int(data.get("last_id", 0)) + 1
        except Exception as e:
            print(f"[!] Gagal membaca {COUNTER_FILE}: {e}, reset ke 1")
            counter = 1

    try:
        with open(COUNTER_FILE, "w") as f:
            json.dump({"last_id": counter}, f, indent=2)
    except Exception as e:
        print(f"[!] Gagal menulis {COUNTER_FILE}: {e}")

    session_id = f"{counter:09d}"
    print(f"[*] Sesi Baru Dibuat: {session_id}")
    return session_id


UPLOADED_FILES_REGISTRY = set()


def upload_file_to_gdrive(file_path: str, session_id: str, script_url: str = "", max_retries: int = 2) -> dict | None:
    """
    Upload 1 file gambar ke Google Drive via Google Apps Script Web App.
    Mendukung deduplikasi registry dan retry otomatis jika koneksi terputus.
    """
    url = script_url or GDRIVE_SCRIPT_URL
    if not url or not os.path.exists(file_path):
        return None

    filename = os.path.basename(file_path)
    registry_key = f"{session_id}:{filename}"
    if registry_key in UPLOADED_FILES_REGISTRY:
        print(f"[GDrive] File {filename} sudah pernah di-upload untuk sesi {session_id}, melewati.")
        return {"success": True, "cached": True, "file_name": filename}

    mime_type, _ = mimetypes.guess_type(file_path)
    mime_type = mime_type or "image/jpeg"

    for attempt in range(1, max_retries + 1):
        try:
            with open(file_path, "rb") as f:
                b64_content = base64.b64encode(f.read()).decode("utf-8")

            payload = {
                "action": "upload",
                "session_id": session_id,
                "file_name": filename,
                "mime_type": mime_type,
                "base64": b64_content,
            }

            # Apps Script Web App memerlukan follow redirect (allow_redirects=True)
            res = requests.post(url, json=payload, timeout=50, allow_redirects=True)
            if res.status_code == 200:
                data = res.json()
                if data.get("success"):
                    UPLOADED_FILES_REGISTRY.add(registry_key)
                    print(f"[GDrive] Sukses upload: {filename} ➔ {data.get('direct_url')}")
                    return data
                else:
                    print(f"[GDrive] Upload ditolak: {data.get('error')}")
            else:
                print(f"[GDrive] HTTP Error {res.status_code} (attempt {attempt}/{max_retries}): {res.text[:200]}")
        except Exception as e:
            print(f"[GDrive] Exception upload {filename} (attempt {attempt}/{max_retries}): {e}")

        if attempt < max_retries:
            time.sleep(1.5)

    return None


def upload_raw_photo_async(file_path: str, session_id: str, script_url: str = ""):
    """
    Upload 1 foto mentah secara asinkron di background thread
    segera setelah kamera selesai menjepret, agar tidak menunggu sesi selesai.
    """
    url = script_url or GDRIVE_SCRIPT_URL
    if not url or not file_path or not os.path.exists(file_path):
        return

    def _worker():
        upload_file_to_gdrive(file_path, session_id, url)

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()


def _upload_session_worker(session_id: str, strip_path: str, raw_photo_paths: list, script_url: str):
    """
    Worker thread: upload strip terlebih dahulu (prioritas utama untuk layar download),
    kemudian upload foto mentah satu per satu jika belum ter-upload.
    """
    t0 = time.time()
    print(f"\n[GDrive] Mulai sync sesi {session_id} ke Google Drive...")

    # 1. Upload Strip (Prioritas #1 untuk customer)
    if strip_path and os.path.exists(strip_path):
        upload_file_to_gdrive(strip_path, session_id, script_url)

    # 2. Upload Raw Photos (jika belum ter-upload saat capture)
    for raw_path in raw_photo_paths:
        if raw_path and os.path.exists(raw_path):
            upload_file_to_gdrive(raw_path, session_id, script_url)

    elapsed = round(time.time() - t0, 2)
    print(f"[GDrive] Selesai sync seluruh sesi {session_id} dalam {elapsed}s.\n")


def sync_session_to_gdrive(
    session_id: str,
    strip_path: str,
    raw_photo_paths: list,
    script_url: str = ""
):
    """
    Menjalankan proses upload sesi di background thread terpisah
    agar Kiosk UI sama sekali tidak terhambat / lagging.
    """
    url = script_url or GDRIVE_SCRIPT_URL
    if not url:
        print("[GDrive] GDRIVE_SCRIPT_URL belum disetting. Upload ke Google Drive dilewati.")
        return

    thread = threading.Thread(
        target=_upload_session_worker,
        args=(session_id, strip_path, raw_photo_paths, url),
        daemon=True,
    )
    thread.start()
