"""
app_sony.py
Server backend Photobox Studio khusus untuk SONY ALPHA (Sony a6000 / ILCE-6000, a6400, a7, dll).
Mengintegrasikan Sony Imaging Edge Desktop (Remote.exe) + HDMI 60 FPS (ezcap).
"""
import glob
import os
import shutil
import socket
import subprocess
import time
import uuid
import ctypes
from ctypes import wintypes

from flask import Flask, Response, jsonify, render_template, request, send_from_directory
import psutil
import pyautogui
import qrcode
import requests

from photostrip import create_photostrip
from cloud_sync import sync_session_to_cloud, get_download_url
from gdrive_sync import get_next_session_id, sync_session_to_gdrive, upload_raw_photo_async, GDRIVE_SCRIPT_URL

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

# Direktori Proyek
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CAPTURES_DIR = os.path.join(BASE_DIR, "captures")
RAW_DIR = os.path.join(CAPTURES_DIR, "raw")
STRIPS_DIR = os.path.join(CAPTURES_DIR, "strips")
QR_DIR = os.path.join(CAPTURES_DIR, "qr")

# Folder yang dipantau untuk hasil foto dari Sony Imaging Edge Remote
USER_PICTURES = os.path.join(os.path.expanduser("~"), "Pictures")
ONEDRIVE_PICTURES = os.path.join(os.path.expanduser("~"), "OneDrive", "Pictures")

WATCH_FOLDERS = [
    RAW_DIR,
    ONEDRIVE_PICTURES,
    USER_PICTURES,
    os.path.join(ONEDRIVE_PICTURES, "Sony"),
    os.path.join(USER_PICTURES, "Sony"),
]

for d in [RAW_DIR, STRIPS_DIR, QR_DIR]:
    os.makedirs(d, exist_ok=True)

SONY_EXE_PATH = r"C:\Program Files\Sony\Imaging Edge\Remote.exe"
PUBLIC_BASE_URL = os.environ.get(
    "PUBLIC_BASE_URL", "https://always-overcome-demanding.ngrok-free.dev"
)

# State sesi aktif
session_state = {
    "session_id": None,
    "session_folder": None,
    "slots": [],  # List path foto per kotak grid
    "photos": [],
    "layout": "strip_3",
    "frame_color": "white",
    "filter": "original",
    "title": "PHOTOBOX STUDIO",
    "strip_path": None,
}


def get_local_ip():
    """Mendapatkan IP address lokal untuk link download QR code."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# ================= SONY IMAGING EDGE CONTROLLER =================

def is_sony_remote_running():
    """Cek apakah aplikasi Sony Imaging Edge (Remote.exe) sedang berjalan."""
    for p in psutil.process_iter(["name"]):
        try:
            if p.info["name"] and p.info["name"].lower() == "remote.exe":
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return False


def find_sony_remote_hwnd():
    """Mencari handle jendela (HWND) dari aplikasi Sony Remote."""
    user32 = ctypes.windll.user32
    # Pastikan thread terhubung ke desktop Default
    try:
        hdesk = user32.OpenDesktopW("Default", 0, False, 0x01FF)
        if hdesk:
            user32.SetThreadDesktop(hdesk)
    except Exception:
        hdesk = None

    hwnd = user32.FindWindowW(None, "Remote")
    if hwnd:
        return hwnd

    found = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def enum_cb(h, _):
        if user32.IsWindowVisible(h):
            length = user32.GetWindowTextLengthW(h)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(h, buf, length + 1)
                if "Remote" in buf.value:
                    found.append(h)
        return 1

    try:
        if hdesk:
            user32.EnumDesktopWindows(hdesk, WNDENUMPROC(enum_cb), 0)
        else:
            user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
    except Exception:
        pass

    return found[0] if found else None


def find_sony_shutter_button(parent_hwnd):
    """Mencari tombol shutter bulat (~57x57) di dalam jendela Sony Remote."""
    if not parent_hwnd:
        return None
    user32 = ctypes.windll.user32
    shutter_btn = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(h, _):
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(h, cls, 256)
        if cls.value == "Button" and user32.IsWindowVisible(h):
            rect = wintypes.RECT()
            user32.GetWindowRect(h, ctypes.byref(rect))
            w = rect.right - rect.left
            h_dim = rect.bottom - rect.top
            # Tombol shutter kamera biasanya berdimensi 48x48 sampai 65x65 px
            if 48 <= w <= 65 and 48 <= h_dim <= 65:
                shutter_btn.append(h)
                return 0
        return 1

    try:
        user32.EnumChildWindows(parent_hwnd, WNDENUMPROC(cb), 0)
    except Exception:
        pass

    return shutter_btn[0] if shutter_btn else None


def get_sony_remote_save_dir(parent_hwnd):
    """Membaca folder tujuan simpan yang sedang aktif di ComboBox 'Save in' Sony Remote."""
    if not parent_hwnd:
        return None
    user32 = ctypes.windll.user32
    combos = []
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(h, _):
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(h, cls, 256)
        if cls.value == "ComboBox" and user32.IsWindowVisible(h):
            buf = ctypes.create_unicode_buffer(512)
            user32.SendMessageW(h, 0x000D, 512, buf)  # WM_GETTEXT
            val = buf.value.strip()
            if val and os.path.isdir(val):
                combos.append(val)
                return 0
        return 1

    try:
        user32.EnumChildWindows(parent_hwnd, WNDENUMPROC(cb), 0)
    except Exception:
        pass

    return combos[0] if combos else None


def trigger_sony_shutter():
    """
    Memicu tombol jepret (shutter) di Sony Imaging Edge Desktop Remote.
    1. Pastikan jendela Remote tidak diminimize (un-minimize jika perlu).
    2. Fokuskan ke jendela Remote dan kirim tombol '1' via hardware keybd_event & pyautogui.
    3. Kirim menu command 35000 (Photo) dan PostMessage 0x31.
    """
    user32 = ctypes.windll.user32
    hwnd = find_sony_remote_hwnd()
    print(f"[Trigger] Menemukan HWND Sony Remote: {hwnd}")

    if hwnd:
        # A. Un-minimize jika jendela sedang diminimize ke taskbar
        try:
            if user32.IsIconic(hwnd):
                print("[Trigger] Jendela Remote sedang diminimize, merestore jendela...")
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                time.sleep(0.1)
        except Exception:
            pass

        # B. Fokuskan jendela Remote ke layar utama
        prev = None
        try:
            prev = user32.GetForegroundWindow()
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.08)
        except Exception:
            pass

        # C. Kirim tombol '1' via Win32 hardware keybd_event & pyautogui
        try:
            # 0x31 = Virtual Key '1'
            user32.keybd_event(0x31, 0, 0, 0)  # Key Down
            time.sleep(0.05)
            user32.keybd_event(0x31, 0, 2, 0)  # Key Up
            pyautogui.press("1")
            print("[Trigger] Tombol shutter '1' berhasil dikirim!")
        except Exception as e:
            print(f"[Trigger] Error saat mengirim tombol: {e}")

        # D. Kirim juga pesan WM_COMMAND 35000 (Photo di Menu Bar)
        try:
            user32.PostMessageW(hwnd, 0x0111, 35000, 0)
        except Exception:
            pass

        # E. Kembalikan fokus ke layar photobox di browser setelah 0.15 detik
        time.sleep(0.15)
        if prev and prev != hwnd:
            try:
                user32.SetForegroundWindow(prev)
            except Exception:
                pass

        return True
    else:
        # Fallback langsung pyautogui jika HWND tidak terdeteksi
        try:
            pyautogui.press("1")
            print("[Trigger] Fallback pyautogui press '1'")
            return True
        except Exception as e:
            print(f"[!] Error trigger Sony shutter: {e}")
            return False




def get_all_existing_photos():
    """Mencari semua file foto .jpg yang ada di semua folder pantauan."""
    folders = list(WATCH_FOLDERS)

    # Cek folder dinamis dari ComboBox Sony Remote jika ada
    hwnd = find_sony_remote_hwnd()
    active_dir = get_sony_remote_save_dir(hwnd)
    if active_dir and active_dir not in folders and os.path.exists(active_dir):
        folders.insert(0, active_dir)

    files = set()
    for folder in folders:
        if os.path.exists(folder):
            files.update(glob.glob(os.path.join(folder, "*.jpg")))
            files.update(glob.glob(os.path.join(folder, "*.JPG")))
            # Cari juga 1 level subfolder (misal subfolder tanggal di Pictures)
            for sub in glob.glob(os.path.join(folder, "*", "*.jpg")):
                files.add(sub)
            for sub in glob.glob(os.path.join(folder, "*", "*.JPG")):
                files.add(sub)
    return files



# ================= ROUTES =================

@app.route("/")
def index():
    """Halaman Kiosk Photobox untuk Layar Sentuh."""
    return render_template("index.html")


@app.route("/api/status")
def api_status():
    """Cek status koneksi Sony Imaging Edge."""
    running = is_sony_remote_running()
    return jsonify({
        "camera_engine": "sony_imaging_edge",
        "camera_name": "Sony Alpha (ILCE-6000)",
        "dcc_running": running,          # Kompatibilitas dengan frontend
        "camera_connected": running,
        "liveview_active": False,        # Liveview via HDMI ezcap
    })


@app.route("/api/start-session", methods=["POST"])
def api_start_session():
    """Mulai sesi photobox baru khusus Sony dengan ID 9 digit (000000001, dst)."""
    data = request.get_json(silent=True) or {}
    sid = get_next_session_id()
    session_folder = os.path.join(RAW_DIR, sid)
    os.makedirs(session_folder, exist_ok=True)

    session_state["session_id"] = sid
    session_state["session_folder"] = session_folder
    layout = data.get("layout", session_state.get("layout", "strip_3"))
    session_state["layout"] = layout
    target_photos = 4 if "4" in layout else 3
    session_state["slots"] = [None] * target_photos
    session_state["photos"] = []

    return jsonify({
        "success": True,
        "session_id": sid,
        "layout": layout,
        "target_photos": target_photos,
    })


@app.route("/api/capture", methods=["POST"])
def api_capture():
    """Memicu kamera Sony untuk menjepret 1 foto dan mengisi slot tertentu."""
    sid = session_state.get("session_id")
    folder = session_state.get("session_folder")
    if not sid or not folder:
        return jsonify({"success": False, "error": "Sesi belum dimulai"}), 400

    data = request.get_json(silent=True) or {}
    requested_slot = data.get("slot_index")
    mirrored = bool(data.get("mirrored", False))
    slots = session_state.get("slots", [])

    if requested_slot is not None:
        slot_index = int(requested_slot)
    else:
        try:
            slot_index = slots.index(None)
        except ValueError:
            slot_index = 0

    print(f"\n[Capture] === Memulai jepret slot {slot_index} ===")
    # 1. Catat semua file foto yang sudah ada sebelum jepret
    existing_files = get_all_existing_photos()
    print(f"[Capture] Foto awal di direktori pantauan: {len(existing_files)} file")

    # 2. Picu jepret ke Sony Imaging Edge Remote
    triggered = trigger_sony_shutter()
    print(f"[Capture] Trigger shutter executed, result: {triggered}")
    if not triggered:
        return jsonify({"success": False, "error": "Gagal trigger shutter Sony Remote"}), 500

    # 3. Tunggu file baru muncul dan selesai ditransfer dari kamera (maksimal 16 detik)
    new_photo = None
    start_t = time.time()
    print("[Capture] Menunggu foto baru muncul dari kamera...")
    while time.time() - start_t < 16.0:
        time.sleep(0.35)
        current_files = get_all_existing_photos()
        added = current_files - existing_files
        if added:
            # Ambil file terbaru yang baru masuk
            candidates = sorted(list(added), key=os.path.getmtime, reverse=True)
            candidate = candidates[0]
            try:
                size1 = os.path.getsize(candidate)
                time.sleep(0.3)
                size2 = os.path.getsize(candidate)
                # Jika ukuran > 50KB dan transfer selesai (ukuran tidak berubah lagi)
                if size1 > 50000 and size1 == size2:
                    new_photo = candidate
                    print(f"[Sony] Foto berhasil ditransfer dari kamera: {candidate} ({round(size1 / 1024 / 1024, 2)} MB)")
                    break
            except Exception:
                continue

    if not new_photo:
        return jsonify({"success": False, "error": "Timeout menunggu transfer foto dari Sony Remote"}), 504

    # 4. Pindahkan/Salin foto ke folder sesi photobox jika belum berada di sana
    dest_photo = os.path.join(folder, os.path.basename(new_photo))
    if os.path.abspath(new_photo) != os.path.abspath(dest_photo):
        try:
            shutil.copy2(new_photo, dest_photo)
            final_photo_path = dest_photo
        except Exception:
            final_photo_path = new_photo
    else:
        final_photo_path = new_photo

    if mirrored:
        try:
            from PIL import Image, ImageOps
            with Image.open(final_photo_path) as im:
                flipped = ImageOps.mirror(ImageOps.exif_transpose(im))
                flipped.save(final_photo_path, quality=95)
        except Exception as e:
            print(f"[!] Warning mirror flip gagal: {e}")

    # 5. Simpan ke slot yang ditargetkan
    if 0 <= slot_index < len(slots):
        slots[slot_index] = final_photo_path
    else:
        slots.append(final_photo_path)

    session_state["slots"] = slots
    session_state["photos"] = [p for p in slots if p]

    # Upload asinkron foto mentah langsung ke Google Drive di background
    upload_raw_photo_async(final_photo_path, sid)

    filename = os.path.basename(final_photo_path)
    photo_url = f"/captures/raw/{sid}/{filename}"
    slot_urls = [
        f"/captures/raw/{sid}/{os.path.basename(p)}" if p else None
        for p in slots
    ]

    return jsonify({
        "success": True,
        "photo_url": photo_url,
        "slot_index": slot_index,
        "all_slots_filled": all(s is not None for s in slots) and len(slots) > 0,
        "slots": slot_urls,
    })


@app.route("/api/generate-strip", methods=["POST"])
def api_generate_strip():
    """Menyusun semua foto sesi menjadi Photo Strip dan membuat QR Code download."""
    data = request.get_json(silent=True) or {}
    sid = session_state.get("session_id")
    photos = [p for p in session_state.get("slots", []) if p]
    if not photos:
        photos = session_state.get("photos", [])

    if not sid or not photos:
        return jsonify({"success": False, "error": "Tidak ada foto untuk disusun"}), 400

    layout = data.get("layout", session_state.get("layout", "strip_3"))
    frame_color = data.get("frame_color", session_state.get("frame_color", "white"))
    filter_name = data.get("filter", session_state.get("filter", "original"))
    title = data.get("title", session_state.get("title", "PHOTOBOX STUDIO"))

    # 1. Generate QR Code untuk download (fleksibel)
    local_ip = get_local_ip()
    custom_base = (data.get("download_base_url") or "").strip()
    download_url = get_download_url(sid, local_ip, custom_base)
    qr_filename = f"qr_{sid}.png"
    qr_path = os.path.join(QR_DIR, qr_filename)

    qr = qrcode.QRCode(box_size=4, border=1)
    qr.add_data(download_url)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white")
    qr_img.save(qr_path)

    # 2. Buat Photo Strip 300 DPI
    strip_filename = f"strip_{sid}.jpg"
    strip_path = os.path.join(STRIPS_DIR, strip_filename)

    try:
        create_photostrip(
            image_paths=photos,
            output_path=strip_path,
            layout=layout,
            frame_color_name=frame_color,
            filter_name=filter_name,
            studio_title=title,
            qr_image_path=qr_path,
        )
    except Exception as e:
        return jsonify({"success": False, "error": f"Gagal membuat strip: {e}"}), 500

    session_state["strip_path"] = strip_path

    # 3. Trigger auto sync ke cloud di background jika diaktifkan
    sync_session_to_cloud(sid, strip_path, photos)
    custom_gdrive_url = (data.get("gdrive_script_url") or "").strip()
    
    all_raw_photos = list(photos)
    session_dir = session_state.get("session_folder")
    if session_dir and os.path.exists(session_dir):
        for raw_file in sorted(glob.glob(os.path.join(session_dir, "*.jpg"))):
            if raw_file not in all_raw_photos:
                all_raw_photos.append(raw_file)

    sync_session_to_gdrive(
        session_id=sid,
        strip_path=strip_path,
        raw_photo_paths=all_raw_photos,
        script_url=custom_gdrive_url or GDRIVE_SCRIPT_URL,
    )

    return jsonify({
        "success": True,
        "strip_url": f"/captures/strips/{strip_filename}",
        "qr_url": f"/captures/qr/{qr_filename}",
        "download_url": download_url,
    })


@app.route("/api/print", methods=["POST"])
def api_print():
    """Mengirim file photo strip ke printer default Windows."""
    strip_path = session_state.get("strip_path")
    if not strip_path or not os.path.exists(strip_path):
        return jsonify({"success": False, "error": "File strip belum dibuat"}), 400

    try:
        os.startfile(strip_path, "print")
        return jsonify({"success": True, "message": "Perintah cetak berhasil dikirim!"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/download/<session_id>")
def mobile_download_page(session_id):
    """Halaman download mobile yang dibuka saat pelanggan scan QR Code."""
    strip_file = f"strip_{session_id}.jpg"
    strip_path = os.path.join(STRIPS_DIR, strip_file)
    strip_exists = os.path.exists(strip_path)

    raw_folder = os.path.join(RAW_DIR, session_id)
    raw_photos = []
    if os.path.exists(raw_folder):
        raw_photos = [
            f"/captures/raw/{session_id}/{os.path.basename(f)}"
            for f in glob.glob(os.path.join(raw_folder, "*.jpg"))
        ]

    return render_template(
        "download.html",
        session_id=session_id,
        strip_url=f"/captures/strips/{strip_file}" if strip_exists else None,
        raw_photos=raw_photos,
    )


@app.route("/captures/<path:filename>")
def serve_capture(filename):
    return send_from_directory(CAPTURES_DIR, filename)


if __name__ == "__main__":
    ip = get_local_ip()
    print("=" * 65)
    print("  PHOTOBOX STUDIO - SONY ALPHA EDITION (ILCE-6000 / a6000)")
    print(f"  Akses Kiosk di PC/Monitor : http://localhost:5000")
    print(f"  Akses Download (Public)   : {PUBLIC_BASE_URL}")
    print(f"  Akses Download (LAN IP)   : http://{ip}:5000")
    print("=" * 65)
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
