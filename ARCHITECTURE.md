# Blueprint Arsitektur Sistem — Sumpah Boot Photobox

**Sistem:** Touchscreen Photobox Studio Kiosk & Cloud Distribution  
**Versi:** v2.0 (Hybrid Microservices: Next.js Brain + Python Muscle + Google Drive Storage)  
**Terakhir Diperbarui:** 19 November 2026  
**Live Production URL:** [https://kiosk-web-two.vercel.app](https://kiosk-web-two.vercel.app)  

---

## 1. Ringkasan Eksekutif & Filosofi Arsitektur

Sumpah Boot Photobox menggunakan arsitektur **Microservices Hibrida (Decoupled Architecture)** yang memisahkan antara **"Otak Kiosk & Layar Pengunjung"** dengan **"Otot Kontrol Perangkat Keras Lokal"**:

1. **Next.js 15 (The Brain & Kiosk UI):**
   * Berjalan di cloud (Vercel) dan layar touchscreen Kiosk.
   * Menangani *State Machine* 7 layar, validasi pembayaran Midtrans QRIS via Server-Sent Events (SSE), serta menyajikan portal unduhan web mobile yang cepat dan responsif bagi pelanggan.
2. **Python Flask + digiCamControl (The Muscle & Hardware Engine):**
   * Berjalan di PC lokal studio (`http://127.0.0.1:5000`).
   * Mengontrol shutter fisik kamera Canon EOS 7D / Sony Alpha, menangani video capture card HDMI 60 FPS (`ezcap Game Link RAW`), menyusun strip cetak 300 DPI via Pillow, dan mengeksekusi print driver Windows.
3. **Google Drive via Google Apps Script (The Cloud Database & Storage):**
   * Berfungsi sebagai basis data foto tanpa biaya bulanan (*serverless cloud storage*).
   * Menerima upload asinkron per-pose dan menyediakan direct CDN link (`lh3.googleusercontent.com`) berkecepatan tinggi untuk pelanggan HP.

---

## 2. Diagram Alur Sistem (System Architecture Diagram)

```mermaid
flowchart TD
    subgraph KIOSK_PC["PC Lokal Studio (Windows 10/11)"]
        TOUCH["Layar Touchscreen Kiosk (Next.js Frontend)"]
        CAM["Kamera Canon EOS 7D / Sony Alpha"]
        HDMI["HDMI Capture Card (ezcap 60 FPS)"]
        DCC["digiCamControl / RemoteCmd Engine"]
        FLASK["Python Backend (app.py :5000)"]
        PRINTER["Printer Sublimasi / Thermal Windows"]
    end

    subgraph CLOUD_VERCEL["Cloud Hosting (Vercel Serverless)"]
        NEXT_APP["Next.js 15 App Router (kiosk-web-two.vercel.app)"]
        PAY_API["Midtrans Payment & SSE Event Router"]
        DL_PORTAL["Halaman Unduh Mobile (/download/[sessionId])"]
    end

    subgraph CLOUD_STORAGE["Cloud Infrastructure & Database"]
        MIDTRANS["Midtrans QRIS Gateway"]
        GAS["Google Apps Script Web App (AKfycbx.../exec)"]
        GDRIVE["Google Drive Root Folder: 'download' (1Us25aha...)"]
    end

    subgraph CUSTOMER_PHONE["Smartphone Pengunjung"]
        HP["Mobile Browser (Scan QR Code)"]
    end

    %% Interaksi
    TOUCH -->|"1. Pilih Paket & Bayar"| PAY_API
    PAY_API <-->|"QRIS & SSE Callback"| MIDTRANS
    TOUCH -->|"2. Sesi Dimulai (ID: 00000000x)"| FLASK
    HDMI -.->|"Live Preview 60 FPS (WebRTC)"| TOUCH
    FLASK -->|"Trigger Shutter"| DCC --> CAM
    CAM -->|"File JPG Mentah (5.6 MB)"| FLASK
    FLASK -->|"Upload Asinkron Real-Time Per-Pose"| GAS --> GDRIVE
    FLASK -->|"Render Photo Strip HD"| PRINTER
    FLASK -->|"Upload Strip Selesai"| GAS --> GDRIVE
    TOUCH -->|"3. Tampilkan QR Download"| HP
    HP -->|"4. Akses Link Unduh"| DL_PORTAL
    DL_PORTAL <-->|"Tarik File Strip & Raw"| GAS
    GAS -->|"Stream Gambar HD via CDN lh3"| HP
```

---

## 3. Pembagian Modul & Direktori Proyek

### 3.1 Python Hardware Controller (`a:\vscode\canon7d-detected`)
Repositori hardware muscle lokal yang terhubung langsung ke kamera fisik dan printer:
* `app.py`: Server Flask utama, endpoint REST kamera Canon EOS 7D, routing session, trigger shutter, dan sinkronisasi GDrive.
* `app_sony.py`: Varian khusus untuk kamera Sony Alpha via Sony Imaging Edge Remote.
* `photostrip.py`: Engine grafis Pillow untuk memotong (center-crop), menerapkan filter (*original, b&w, vintage, cool*), menyusun foto strip 2x6 inch (300 DPI), dan menyematkan QR code serta teks studio.
* `gdrive_sync.py`: Modul sinkronisasi Google Drive dengan *atomic counter 9 digit* (`session_counter.json`), upload background thread non-blocking, serta sistem deduplikasi berkas.
* `google_apps_script_code.js`: Source code backend Google Apps Script yang ter-deploy di Google Drive pemilik studio.
* `captures/`: Direktori penyimpanan berkas lokal:
  * `raw/<session_id>/`: Foto mentah asli hasil jepretan kamera.
  * `strips/`: Berkas cetak strip akhir (`strip_<session_id>.jpg`).
  * `qr/`: File QR code hasil generate lokal.
  * `session_counter.json`: Menyimpan counter sesi persisten (misal: `last_id: 3`).

### 3.2 Kiosk Web & Customer Brain (`a:\vscode\kiosk-web`)
Repositori Next.js 15 bertema *Neo-Brutalist Swiss Grid*:
* `src/app/page.tsx`: Kiosk Touchscreen Single Page Application (SPA) dengan 7 tahapan alur interaktif:
  1. **Main Screen:** Tombol sentuh untuk memulai pemotretan.
  2. **Payment QRIS Screen:** Tampilan QRIS dinamis dengan listener real-time SSE.
  3. **Setup Screen:** Pemilihan layout (Strip 3 / Strip 4 / Grid 2x2) dan warna frame.
  4. **Shoot Screen:** Live viewfinder kamera (WebRTC HDMI), hitung mundur, audio beep, dan trigger jepret.
  5. **Review Screen:** Tinjauan foto per-slot dengan opsi *retake* pose tertentu.
  6. **Process Screen:** Animasi rendering strip foto berputar.
  7. **Result Screen:** Tampilan hasil strip, tombol cetak printer, dan QR Code besar untuk pelanggan.
* `src/app/download/[sessionId]/page.tsx`: Halaman unduh mobile responsif yang langsung menarik data dari Google Drive via direct CDN link, dilengkapi fitur unduh Strip HD dan foto mentah individual.
* `src/app/api/payment/`: Endpoint pembayaran Midtrans (pembuatan order, simulasi sandbox, dan streaming event SSE).

---

## 4. Alur Kerja Sesi & Mesin Counter 9-Digit

Setiap sesi pemotretan memiliki identitas unik berupa **angka 9 digit berurutan** (`000000001`, `000000002`, `000000003`, dst):

```mermaid
sequenceDiagram
    autonumber
    actor Customer as Pengunjung Kiosk
    participant UI as Next.js Kiosk UI
    participant Muscle as Python Flask Local
    participant Counter as session_counter.json
    participant Drive as Google Drive

    Customer->>UI: Klik "Mulai Sesi" & Bayar QRIS
    UI->>Muscle: POST /api/start-session
    Muscle->>Counter: Baca & Increment (+1)
    Counter-->>Muscle: ID Baru: 000000003
    Muscle-->>UI: 200 OK (session_id: "000000003")

    loop Tiap Pose Jepret (Pose 1 s.d. 3)
        Customer->>UI: Hitung Mundur & Jepret
        UI->>Muscle: POST /api/capture
        Muscle->>Muscle: Shutter Kamera & Simpan ke RAW_DIR
        Muscle-)Drive: Background Thread: Upload Pose ke Drive (Asinkron)
        Muscle-->>UI: 200 OK (Slot Terisi)
    end

    Customer->>UI: Klik "Selesai / Cetak"
    UI->>Muscle: POST /api/generate-strip
    Muscle->>Muscle: Kompilasi Strip 300 DPI via Pillow
    Muscle-)Drive: Background Thread: Upload strip_000000003.jpg
    Muscle-->>UI: 200 OK (strip_url, qr_url, download_url)
    UI->>Customer: Tampilkan Photo Strip & QR Download di Layar
```

---

## 5. Integrasi Cloud Storage (Google Apps Script)

Untuk mengeliminasi biaya server dan database bulanan, sistem memanfaatkan Google Apps Script Web App yang terhubung langsung ke akun Google Drive studio:

* **Folder Induk:** `download` (ID: `1Us25aha47J6sJJ0eDJXKIuwOBpIAAcEt`).
* **Endpoint Eksekusi:** `https://script.google.com/macros/s/AKfycbxonisKAGWggAWFNKo2oEm0-EFTM81TxAsFRZowANSwpI3AbYvS5kvB6XPZt8LVokkg/exec`
* **Metode Operasi:**
  * **Upload Berkas (`doPost`):** Menerima muatan JSON `{ action: "upload", session_id, file_name, base64, mime_type }`. Otomatis membuat folder sesi 9-digit dan mengatur *file permission* publik.
  * **Ambil Data Sesi (`doGet`):** Dipanggil oleh portal download HP via `?action=get_session&session_id=00000000x`. Mengembalikan URL foto strip dan seluruh foto mentah melalui CDN Google (`https://lh3.googleusercontent.com/d/{fileId}`) dan direct download endpoint.

### Karakteristik Kecepatan Sinkronisasi:
1. **Photo Strip (~380 KB):** Selesai diunggah dalam **~5 - 7 detik**.
2. **Foto Mentah / Raw (~5.6 MB per berkas):** Memakan waktu **~10 - 15 detik per foto**.
3. **Non-Blocking Kiosk:** Semua proses upload berjalan di *background thread* (`threading.Thread(daemon=True)`). Layar touchscreen Kiosk sama sekali tidak pernah beku (*stuck/lag*).

---

## 6. Desain Portal Unduh Mobile (Customer Experience)

Halaman unduh mobile (`/download/[sessionId]`) dirancang khusus untuk pengalaman ponsel pintar:
* **Mobile Viewport Unlocked:** Menghapus batasan `overflow: hidden` kiosk sehingga layar HP dapat di-scroll secara alami (*smooth touch scrolling*).
* **Neo-Brutalist Floating Strip:** Menampilkan photo strip beresolusi tinggi dengan bayangan tegas dan tombol unduh primer mencolok berwarna oranye (`#FF5C35`).
* **Fitur Native Save:** Menyediakan petunjuk *"Tekan & tahan gambar 1 detik untuk simpan langsung ke Galeri iPhone / Android"*.
* **Grid Foto Mentah (Raw Showcase):** 3 pose foto asli ditampilkan dalam kisi 3 kolom lengkap dengan tombol unduh masing-masing berkas mentah.
* **Smart Polling:** Jika pelanggan memindai QR code sebelum proses upload cloud selesai, halaman akan menampilkan animasi pemrosesan brutalist dan melakukan *auto-reload* secara otomatis tiap 3.5 detik.

---

## 7. Roadmap: PNG Overlay Frame Engine

Pengembangan berikutnya untuk memperkaya variasi bingkai foto studio ala Pinterest / Life Four Cuts:

```
[ LAYER ATAS ]  --->  Frame Desain PNG Transparan (Stiker, Teks, Doodle)
                          [ Jendela Bolong 1 ]  [ Jendela Bolong 2 ] ...
                              ⬇                     ⬇
[ LAYER BAWAH ] --->       Foto Pose 1           Foto Pose 2       ...
=======================================================================
[ HASIL AKHIR ] --->  Foto otomatis terbingkai rapi (Image.alpha_composite)
```

* **Spesifikasi Kanvas:** Format PNG 32-bit dengan saluran transparansi (Alpha Channel) berukuran `800 x 2400 px` (Strip 2x6 inch) dan `1200 x 1800 px` (Grid 4R).
* **Folder Template:** `templates/frames/*.png`.
* **Katalog Frame Kiosk:** UI pemilihan tema visual di Kiosk Next.js (*Y2K Retro, Cute Doodle, Minimalist Typography, Seasonal Holiday*).

---

## 8. Panduan Operasional Harian Kiosk (SOP Studio)

1. **Menyalakan Hardware:**
   * Nyalakan kamera Canon EOS 7D, pastikan kabel USB terhubung ke PC dan kabel HDMI terhubung ke capture card `ezcap`.
   * Buka aplikasi **digiCamControl** di PC, pastikan kamera terdeteksi dan fungsi *Web Server* aktif pada port `5513`.
2. **Menjalankan Backend Lokal:**
   * Buka terminal di folder `a:\vscode\canon7d-detected`, jalankan:
     ```powershell
     python app.py
     ```
   * Pastikan muncul pesan: `* Running on all addresses (0.0.0.0:5000)`.
3. **Membuka Layar Kiosk:**
   * Buka browser (Chrome / Edge) pada PC kiosk, buka:
     `https://kiosk-web-two.vercel.app` (atau `http://localhost:3000` jika dijalankan lokal).
   * Tekan tombol **F11** untuk masuk ke mode *Kiosk Fullscreen*.
   * Sistem siap melayani pelanggan.
