"""
cloud_sync.py
Modul untuk sinkronisasi otomatis foto dan strip photobox ke Supabase Storage.
Berjalan secara asinkron (background thread) agar tidak menghambat kiosk.
"""
import mimetypes
import os
import threading
import time
import requests

# Konfigurasi Supabase & Vercel
# Nilai ini bisa diisi via Environment Variables atau langsung di sini
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")  # Anon Key atau Service Role Key
SUPABASE_BUCKET = os.environ.get("SUPABASE_BUCKET", "photos")
VERCEL_APP_URL = os.environ.get("VERCEL_APP_URL", "").rstrip("/")


def is_cloud_enabled() -> bool:
    """Cek apakah konfigurasi Supabase sudah lengkap."""
    return bool(SUPABASE_URL and SUPABASE_KEY and SUPABASE_BUCKET)


def upload_file_to_supabase(local_path: str, remote_path: str) -> str | None:
    """
    Upload satu file ke Supabase Storage via REST API.
    Return URL publik file jika sukses, atau None jika gagal.
    """
    if not is_cloud_enabled() or not os.path.exists(local_path):
        return None

    url = f"{SUPABASE_URL}/storage/v1/object/{SUPABASE_BUCKET}/{remote_path}"
    content_type = mimetypes.guess_type(local_path)[0] or "image/jpeg"

    headers = {
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "apikey": SUPABASE_KEY,
        "Content-Type": content_type,
        "x-upsert": "true",  # Timpa jika nama file sama
    }

    try:
        with open(local_path, "rb") as f:
            data = f.read()

        res = requests.post(url, headers=headers, data=data, timeout=15)
        if res.status_code in (200, 201):
            public_url = f"{SUPABASE_URL}/storage/v1/object/public/{SUPABASE_BUCKET}/{remote_path}"
            return public_url
        else:
            print(f"[!] Upload gagal ({res.status_code}): {res.text}")
            return None
    except Exception as e:
        print(f"[!] Error upload ke Supabase: {e}")
        return None


def upload_session_worker(session_id: str, strip_path: str, raw_photo_paths: list):
    """
    Worker yang berjalan di thread terpisah untuk upload strip dan raw photos.
    """
    t0 = time.time()
    print(f"[CloudSync] Mulai upload sesi {session_id} ke Supabase...")

    # 1. Upload Strip
    strip_remote = f"{session_id}/strip_{session_id}.jpg"
    strip_public_url = upload_file_to_supabase(strip_path, strip_remote)
    if strip_public_url:
        print(f"[CloudSync] Strip terupload: {strip_public_url}")

    # 2. Upload Raw Photos
    for idx, raw_path in enumerate(raw_photo_paths):
        if raw_path and os.path.exists(raw_path):
            filename = os.path.basename(raw_path)
            raw_remote = f"{session_id}/raw/{filename}"
            upload_file_to_supabase(raw_path, raw_remote)

    elapsed = round(time.time() - t0, 2)
    print(f"[CloudSync] Selesai upload sesi {session_id} dalam {elapsed}s.")


def sync_session_to_cloud(session_id: str, strip_path: str, raw_photo_paths: list):
    """
    Trigger upload sesi di background thread tanpa memblokir kiosk UI.
    """
    if not is_cloud_enabled():
        print("[CloudSync] Supabase belum dikonfigurasi. Upload cloud dilewati.")
        return

    thread = threading.Thread(
        target=upload_session_worker,
        args=(session_id, strip_path, raw_photo_paths),
        daemon=True,
    )
    thread.start()


def get_download_url(session_id: str, local_ip: str = "127.0.0.1", custom_base: str = "") -> str:
    """
    Mendapatkan URL download fleksibel untuk QR Code:
    1. custom_base jika dikirim dari frontend Next.js (misal: window.location.origin)
    2. Vercel URL jika VERCEL_APP_URL diatur (misal: https://namaphotobox.vercel.app/download/{sid})
    3. Fallback ke Supabase / ngrok / LAN IP jika belum ada Vercel.
    """
    if custom_base:
        return f"{custom_base.rstrip('/')}/download/{session_id}"

    if VERCEL_APP_URL:
        return f"{VERCEL_APP_URL}/download/{session_id}"
    
    # Cek environment ngrok
    ngrok_url = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
    if ngrok_url:
        return f"{ngrok_url}/download/{session_id}"

    return f"http://{local_ip}:5000/download/{session_id}"
