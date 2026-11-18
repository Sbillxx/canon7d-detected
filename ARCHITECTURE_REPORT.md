# Laporan Analisis Arsitektur Sistem — Photobox Studio

**Workspace:** `a:\vscode\canon7d-detected`  
**Tanggal Analisis:** 18 November 2026  
**Target Environment:** Windows Kiosk Touchscreen (Python 3.12 + Canon EOS 7D / Sony Alpha + HDMI Capture Card `ezcap Game Link RAW`)

---

## Ringkasan Eksekutif

Proyek **Photobox Studio** merupakan aplikasi kiosk layar sentuh berbasis **Python + Flask** dengan frontend **HTML/CSS/Vanilla JS (SPA)** bertema Neo-Brutalist Swiss Grid. Sistem sudah mendukung alur end-to-end pemotretan (*live preview* HDMI 60 FPS, sesi 3 menit, *selective retake*, kompilasi photo strip 300 DPI, cetak printer Windows, dan QR Code unduhan publik via ngrok/cloud).

Namun, **integrasi pembayaran (Midtrans QRIS)** dan **komunikasi real-time push (SSE/WebSocket)** belum diimplementasikan. Laporan ini merinci kondisi sistem saat ini serta blueprint perbaikan untuk mencapai alur pembayaran hingga jepret kamera dengan latensi serendah mungkin.

---

## 1. Tech Stack Backend & Struktur Proyek

### 1.1 Tech Stack Utama
* **Bahasa & Runtime:** Python 3.12 (Windows)
* **Web Framework:** **Flask** (`app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)`) — bukan FastAPI maupun Django.
* **Image & QR Engine:** `Pillow (PIL)` untuk kompilasi photo strip & filter warna, `qrcode` untuk generate QR Code PNG.
* **HTTP & System Utilities:** `requests` (dengan `HTTPAdapter` connection pooling), `psutil` (deteksi proses), `pyautogui` & `ctypes` Win32 API (otomasi Sony Remote).
* **Frontend Kiosk:** Server-rendered SPA (`templates/index.html`) menggunakan **HTML5, CSS3, Vanilla JavaScript, WebRTC (`getUserMedia`)**, dan **Web Audio API**.

### 1.2 Status Dependensi Python
| Paket | Status | Fungsi |
|---|---|---|
| `flask` | ✅ Terpasang | Web server & REST API backend |
| `requests` | ✅ Terpasang | HTTP client ke digiCamControl, Supabase, & (nantinya) Midtrans Core API |
| `Pillow` (`PIL`) | ✅ Terpasang | Crop, filter, dan kompilasi strip cetak 300 DPI |
| `qrcode` | ✅ Terpasang | Pembuatan gambar QR Code |
| `psutil` | ✅ Terpasang | Deteksi status proses aplikasi kamera (`Remote.exe`) |
| `pyautogui` | ✅ Terpasang | Simulasi input keyboard/mouse untuk Sony Imaging Edge |
| `watchdog` | ❌ Belum terpasang | *Disarankan* untuk mengganti polling folder menjadi event-driven OS |
| `python-dotenv` | ❌ Belum terpasang | *Disarankan* untuk manajemen kredensial `.env` (Midtrans & Supabase) |
| `midtransclient` | ❌ Belum terpasang | Opsional (Midtrans Core API bisa juga dipanggil langsung via `requests`) |
| `flask-socketio` | ❌ Belum terpasang | Tidak wajib jika menggunakan SSE native Flask |

### 1.3 Struktur Folder & File Saat Ini
Arsitektur saat ini berbentuk **flat monolith** (belum dipisah ke sub-folder `routes/`, `services/`, `config/`):

```text
canon7d-detected/
├── app.py                   # Entry point, config, state in-memory & REST API (Canon EOS 7D)
├── app_sony.py              # Entry point & REST API khusus Sony Alpha (Imaging Edge Remote)
├── photostrip.py            # Service kompilasi photo strip 300 DPI (layout, frame, filter, QR)
├── cloud_sync.py            # Service upload asinkron ke Supabase Storage (background thread)
├── detect_camera.py         # Utilitas diagnostik kamera (legacy gphoto2 / digiCamControl)
├── templates/
│   ├── index.html           # Kiosk SPA utama (6 layar: Main, Setup, Shoot, Review, Proses, Result)
│   └── download.html        # Halaman mobile pelanggan setelah scan QR download foto
├── static/
│   ├── css/style.css        # Stylesheet Neo-Brutalist Swiss Grid (full-viewport touchscreen)
│   ├── js/app.js            # Client state machine, timer 3 menit, WebRTC HDMI, audio & REST calls
│   └── img/placeholder.jpg  # Fallback gambar live view
├── captures/
│   ├── raw/<session_id>/    # Foto mentah hasil transfer kamera per sesi
│   ├── strips/              # Hasil akhir strip cetak (strip_<session_id>.jpg)
│   └── qr/                  # File PNG QR Code download (qr_<session_id>.png)
└── desain/                  # 6 file referensi desain HTML (*.dc.html)
```

> **Catatan Kebersihan Repositori:** Belum tersedia `requirements.txt` dan `.env`. Terdapat juga file non-kode berukuran besar di root (`canon7d-detected.zip` ~450 MB dan `test` ~11 MB) yang sebaiknya dipindahkan atau dimasukkan ke `.gitignore`.

---

## 2. Integrasi Pembayaran (Midtrans QRIS)

### 2.1 Status Saat Ini
**Belum tersedia.** Hasil pemindaian seluruh repositori menunjukkan belum ada modul Midtrans, endpoint pembuatan QRIS dinamis, penyimpanan riwayat order, maupun handler *webhook/callback notification*. Modul `qrcode` di `app.py` saat ini murni digunakan untuk membuat QR Code link unduhan foto pelanggan.

### 2.2 Rencana Lokasi Penambahan Modul
Untuk menambahkan pembayaran Midtrans QRIS dinamis secara bersih dan aman:

1. **Buat `config.py` + `.env`** (di root proyek)
   * Menyimpan `MIDTRANS_SERVER_KEY`, `MIDTRANS_CLIENT_KEY`, `MIDTRANS_IS_PRODUCTION`, `SESSION_PRICE`, dan `BYPASS_PAYMENT` (untuk mode testing studio).
2. **Buat `payment_service.py`** (sejajar dengan `cloud_sync.py`)
   * `create_qris_charge(order_id, amount)`: Memanggil Midtrans Core API `POST /v2/charge` dengan `payment_type: "qris"` (Basic Auth menggunakan `MIDTRANS_SERVER_KEY`), lalu mengembalikan `qr_url` / `qr_string` dan `expiry_time`.
   * `verify_signature(order_id, status_code, gross_amount, signature_key)`: Memverifikasi hash `SHA-512` dari payload webhook Midtrans agar callback tidak dapat dipalsukan.
   * `notify_order_paid(order_id)`: Mengubah status order di SQLite menjadi `settlement` dan memicu `threading.Event` / `queue.Queue` agar stream SSE langsung mengirim sinyal ke browser kiosk.
3. **Tambahkan Endpoint di `app.py`** (dan nantinya disatukan dengan driver Sony):
   * `POST /api/payment/create` — Membuat transaksi QRIS baru dan mengembalikan data QR ke kiosk.
   * `POST /api/payment/webhook` — Menerima *HTTP Notification* dari server Midtrans (didaftarkan di Dashboard Midtrans melalui domain publik ngrok, mis. `https://always-overcome-demanding.ngrok-free.dev/api/payment/webhook`).
   * `GET /api/payment/events/<order_id>` — Endpoint **Server-Sent Events (SSE)** untuk mendorong status lunas ke kiosk secara instan.
   * `GET /api/payment/status/<order_id>` — Fallback REST status check (mengecek DB lokal atau *active check* ke Midtrans `GET /v2/<order_id>/status`).
4. **Update Frontend (`templates/index.html`, `static/css/style.css`, `static/js/app.js`)**
   * Menambahkan layar `#screen-payment` (tampilan QRIS dinamis + nominal + countdown expired + status menunggu) di antara `#screen-welcome` dan `#screen-setup`.
   * Mengirim `order_id` yang sudah lunas pada `POST /api/start-session` agar sesi tidak bisa di-bypass tanpa pembayaran valid.

---

## 3. Automasi Kamera & Hardware

Aplikasi memakai arsitektur **Hybrid Dual-Channel** agar pratinjau layar sentuh berjalan mulus 60 FPS sekaligus mempertahankan kualitas foto resolusi penuh (18–24 MP):

| Komponen Hardware | Mekanisme di Codebase | File Terkait |
|---|---|---|
| **Live Preview (HDMI Capture Card `ezcap`)** | Browser membaca stream UVC DirectShow langsung via **HTML5 WebRTC (`navigator.mediaDevices.getUserMedia`)** dengan auto-deteksi label perangkat (`ezcap`, `game link`, `hdmi`, `capture`). Tidak melewati OpenCV atau backend Python. | `static/js/app.js` |
| **Kamera Canon EOS 7D** | Mengontrol aplikasi eksternal **digiCamControl** melalui **HTTP REST API** (`http://localhost:5513/?CMD=Capture`) menggunakan persistent `requests.Session()`. Pengaturan folder sesi memakai CLI `CameraControlRemoteCmd.exe`. Jendela LiveView digiCamControl ditutup (`LiveViewWnd_Hide`) agar tidak berebut bandwidth USB. | `app.py` |
| **Kamera Sony Alpha (a6000 / a6400)** | Mengontrol **Sony Imaging Edge Desktop (`Remote.exe`)** via **Win32 API (`ctypes.windll.user32`)** + `pyautogui`: un-minimize (`ShowWindow`), fokus window, kirim `keybd_event('1')` + `WM_COMMAND 35000` (Menu Photo). | `app_sony.py` |
| **Transfer File Foto** | **Watched-Folder Polling manual** menggunakan loop `glob.glob("*.jpg")` setiap `0.35s–0.4s` diikuti pengecekan stabilitas ukuran file (`size1 == size2` setelah `0.3s`). | `app.py`, `app_sony.py` |
| **Printer Fisik** | Mengirim file JPEG hasil strip ke printer default Windows melalui native shell verb `os.startfile(strip_path, "print")`. | `app.py`, `app_sony.py` |

---

## 4. Alur Real-time & Komunikasi Frontend–Backend

### 4.1 Daftar Endpoint REST API Saat Ini
| Method & Endpoint | Peran | Pola Komunikasi |
|---|---|---|
| `GET /` | Render Kiosk SPA (`index.html`) | Standard HTTP |
| `GET /api/status` | Cek status koneksi kamera/digiCamControl/Sony | **Polling setiap 4 detik** (`setInterval`) |
| `GET /api/liveview.jpg` | Proxy 1 frame Live View USB (fallback non-HDMI) | Sequential image polling |
| `POST /api/start-session` | Inisialisasi `session_id`, folder sesi, & slot grid | Request–Response (`fetch`) |
| `POST /api/capture` | Trigger shutter + tunggu file foto baru (timeout 7s–16s) | Long-running blocking HTTP (`fetch`) |
| `POST /api/generate-strip` | Generate QR download + compile strip Pillow 300 DPI | Request–Response (`fetch`) |
| `POST /api/print` | Trigger cetak ke Windows Print Spooler | Request–Response (`fetch`) |
| `GET /download/<session_id>` | Halaman download mobile pelanggan | Standard HTTP |

### 4.2 Evaluasi Kesiapan Real-time
* Saat ini **belum ada WebSockets maupun Server-Sent Events (SSE)**.
* Seluruh interaksi bersifat sinkron (*request-response*) dan *client-side polling*. Untuk deteksi pembayaran Midtrans QRIS secara instan, pola polling berkala akan menimbulkan jeda 2–4 detik dan pemborosan request, sehingga sangat direkomendasikan mengadopsi **SSE**.

---

## 5. Rekomendasi Perbaikan Arsitektur (Low-Latency End-to-End)

### 5.1 Alur Target Bebas Latency

```mermaid
sequenceDiagram
    participant U as Pelanggan (Touchscreen)
    participant FE as Frontend Kiosk (Browser)
    participant BE as Backend Flask (Local PC)
    participant MT as Midtrans Core API
    participant HW as Kamera & HDMI ezcap

    U->>FE: Tap "MULAI SESI" / "BAYAR QRIS"
    FE->>BE: POST /api/payment/create
    BE->>MT: POST /v2/charge (payment_type: qris)
    MT-->>BE: qr_url + order_id (~300ms)
    BE-->>FE: Tampilkan QRIS di layar

    par Pre-Warming (Background saat user scan QR)
        FE->>HW: Pre-warm getUserMedia() stream HDMI 60 FPS
        BE->>HW: Siapkan folder sesi & set_dcc_folder()
    and Listening Status Instan
        FE->>BE: EventSource GET /api/payment/events/{order_id}
    end

    U->>MT: Scan & bayar QRIS di HP
    MT->>BE: POST /api/payment/webhook (settlement)
    BE->>BE: Verifikasi SHA-512 & simpan ke SQLite
    BE-->>FE: Push SSE event "paid" (< 50ms)
    FE->>U: Langsung masuk Setup/Kamera + Countdown 3-2-1 (0ms delay)
    FE->>BE: POST /api/capture
    BE->>HW: HTTP /?CMD=Capture
    HW-->>BE: File JPG masuk (dideteksi watchdog < 50ms)
    BE-->>FE: Instant Preview foto HD
```

### 5.2 Lima Peningkatan Teknis Prioritas

1. **Gunakan Server-Sent Events (SSE) Native Flask untuk Webhook Pembayaran**
   * Komunikasi status pembayaran hanya 1 arah (*Server ➔ Kiosk*). SSE berjalan native di Flask (`threaded=True`, `mimetype="text/event-stream"`) tanpa perlu server WebSocket tambahan.
   * Webhook Midtrans memicu `threading.Event` / `queue.Queue` per `order_id`, sehingga transisi ke sesi foto terjadi dalam **< 50 ms** setelah pembayaran sukses. Pasang fallback polling ringan (tiap 5 detik) hanya jika koneksi SSE terputus.

2. **Pre-Warming HDMI & Folder Kamera di Layar QR Pembayaran**
   * Saat pelanggan membuka aplikasi e-wallet/m-banking (10–30 detik), browser bisa langsung menginisialisasi stream WebRTC HDMI (`ezcap`) dan backend menyiapkan folder sesi lebih awal.
   * Menghilangkan total jeda 1–2 detik dari pemanggilan `subprocess.run(CameraControlRemoteCmd.exe)` dan handshake DirectShow saat sesi dimulai.

3. **Ganti Polling `glob.glob` + `time.sleep` dengan `watchdog` (Kernel Event)**
   * Loop polling saat ini di `app.py` (`sleep(0.4)` + `sleep(0.3)`) menambahkan latensi buatan `0.7s–1.1s` di setiap jepretan.
   * Library `watchdog` memanfaatkan API kernel Windows (`ReadDirectoryChangesW`) untuk mendeteksi file foto baru selesai ditulis dalam **~50 ms**.

4. **Persistensi Transaksi dengan SQLite (`photobox.db`) & Proteksi Anti-Bypass**
   * Simpan setiap transaksi (`order_id`, `amount`, `status`, `session_id`, `created_at`, `paid_at`) ke SQLite lokal agar pencatatan omzet aman saat PC restart.
   * Wajibkan `POST /api/start-session` memvalidasi bahwa `order_id` berstatus `settlement` di database (disediakan flag `BYPASS_PAYMENT=true` di `.env` untuk kebutuhan uji coba).

5. **Refaktor Modular dengan Pola Driver Kamera (`CameraEngine`)**
   * Satukan `app.py` dan `app_sony.py` menjadi satu server utama dengan pemisahan folder bersih agar fitur Midtrans QRIS dan SSE cukup ditulis satu kali untuk semua merek kamera:

```text
canon7d-detected/
├── app.py                     # Entry point Flask tunggal + registrasi routes
├── config.py                  # Loader .env (Midtrans, Supabase, Harga, Mode Kamera)
├── database.py                # SQLite helper (tabel orders & sessions)
├── services/
│   ├── payment_service.py     # Midtrans Core API QRIS + verifikasi SHA-512 + SSE broker
│   ├── photostrip.py          # Generator strip 300 DPI
│   ├── cloud_sync.py          # Upload asinkron ke Supabase Storage
│   └── watcher.py             # File watcher berbasis watchdog (low-latency)
├── drivers/
│   ├── canon_dcc.py           # Driver Canon EOS 7D (digiCamControl HTTP)
│   └── sony_ie.py             # Driver Sony Alpha (Imaging Edge Remote)
├── templates/
└── static/
```
