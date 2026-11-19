/**
 * =====================================================================
 * SUMPAH BOOT — GOOGLE APPS SCRIPT WEB APP CLOUD STORAGE
 * =====================================================================
 * Petunjuk Pemasangan (Cuma 1 Menit):
 * 1. Buka browser: https://script.google.com
 * 2. Klik "New project" (+ Proyek Baru).
 * 3. Hapus semua kode default di Code.gs, lalu PASTE SELURUH KODE INI.
 * 4. Klik tombol "Deploy" (di kanan atas) ➔ "New deployment".
 * 5. Pilih tipe "Web app" (ikon gear/roda gerigi).
 * 6. Setting wajib:
 *    - Description: Sumpah Boot Storage
 *    - Execute as: "Me" (email Google kamu)
 *    - Who has access: "Anyone" (Siapa saja, agar Vercel & HP pelanggan bisa akses)
 * 7. Klik "Deploy" ➔ Beri izin akses akun Google ("Authorize access").
 * 8. COPY URL Web App yang muncul (format: https://script.google.com/macros/s/.../exec).
 * 9. Paste URL tersebut ke .env / konfigurasi Photobox!
 * =====================================================================
 */

// ID Folder Google Drive "download" milik kamu
const ROOT_FOLDER_ID = "1Us25aha47J6sJJ0eDJXKIuwOBpIAAcEt";

function getOrCreateRootFolder() {
  try {
    const folder = DriveApp.getFolderById(ROOT_FOLDER_ID);
    folder.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
    return folder;
  } catch (err) {
    // Fallback jika ID bermasalah
    const folders = DriveApp.getFoldersByName("download");
    if (folders.hasNext()) {
      return folders.next();
    }
    return DriveApp.getRootFolder();
  }
}

function getOrCreateSessionFolder(sessionId) {
  const root = getOrCreateRootFolder();
  const folders = root.getFoldersByName(sessionId);
  if (folders.hasNext()) {
    return folders.next();
  }
  const folder = root.createFolder(sessionId);
  folder.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  return folder;
}

function doPost(e) {
  try {
    const data = JSON.parse(e.postData.contents);
    const action = data.action || "upload";

    if (action === "upload") {
      const sessionId = data.session_id; // 9 digit: "000000001"
      const fileName = data.file_name;
      const base64Data = data.base64;
      const mimeType = data.mime_type || "image/jpeg";

      if (!sessionId || !fileName || !base64Data) {
        return createResponse({
          success: false,
          error: "Missing session_id, file_name, or base64"
        });
      }

      const folder = getOrCreateSessionFolder(sessionId);

      // Upsert: hapus file lama jika nama sama
      const existing = folder.getFilesByName(fileName);
      while (existing.hasNext()) {
        existing.next().setTrashed(true);
      }

      const decoded = Utilities.base64Decode(base64Data);
      const blob = Utilities.newBlob(decoded, mimeType, fileName);
      const file = folder.createFile(blob);
      file.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);

      const fileId = file.getId();
      const directUrl = "https://lh3.googleusercontent.com/d/" + fileId;
      const downloadUrl = "https://drive.google.com/uc?export=download&id=" + fileId;

      return createResponse({
        success: true,
        session_id: sessionId,
        file_name: fileName,
        file_id: fileId,
        direct_url: directUrl,
        download_url: downloadUrl
      });
    }

    return createResponse({ success: false, error: "Unknown action" });
  } catch (err) {
    return createResponse({ success: false, error: err.toString() });
  }
}

function doGet(e) {
  try {
    const action = (e.parameter && e.parameter.action) || "get_session";
    const sessionId = e.parameter && e.parameter.session_id;

    if (action === "get_session") {
      if (!sessionId) {
        return createResponse({ success: false, error: "session_id required" });
      }

      const root = getOrCreateRootFolder();
      const folders = root.getFoldersByName(sessionId);
      if (!folders.hasNext()) {
        return createResponse({
          success: false,
          pending: true,
          message: "Sesi belum diupload atau sedang diproses"
        });
      }

      const sessionFolder = folders.next();
      const files = sessionFolder.getFiles();

      let stripUrl = null;
      let stripDownloadUrl = null;
      const rawPhotos = [];

      while (files.hasNext()) {
        const file = files.next();
        const name = file.getName();
        const id = file.getId();
        const direct = "https://lh3.googleusercontent.com/d/" + id;
        const dl = "https://drive.google.com/uc?export=download&id=" + id;

        if (name.startsWith("strip_")) {
          stripUrl = direct;
          stripDownloadUrl = dl;
        } else {
          rawPhotos.push({
            name: name,
            direct_url: direct,
            download_url: dl
          });
        }
      }

      // Urutkan raw photos berdasarkan nama file
      rawPhotos.sort((a, b) => a.name.localeCompare(b.name));

      return createResponse({
        success: true,
        session_id: sessionId,
        folder_url: sessionFolder.getUrl(),
        strip_url: stripUrl,
        strip_download_url: stripDownloadUrl,
        raw_photos: rawPhotos
      });
    }

    return createResponse({ success: false, error: "Invalid action" });
  } catch (err) {
    return createResponse({ success: false, error: err.toString() });
  }
}

function createResponse(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}
