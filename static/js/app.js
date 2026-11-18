/**
 * PHOTOBOX STUDIO — CLIENT SCRIPT (NEO-BRUTALIST SWISS UI)
 * Workflow Sesi 3 Menit Global + Live Setup Preview + Manual Shutter Trigger (HDMI 60FPS)
 * + Selective Retake per Kotak Grid + Time's Up Auto-Lock + Result QR & Print.
 */

// ================= AUDIO SYNTHESIZER =================
let audioCtx = null;

function initAudio() {
  if (!audioCtx) {
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  }
}

function playBeep(freq = 800, duration = 0.1) {
  try {
    initAudio();
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(freq, audioCtx.currentTime);
    gain.gain.setValueAtTime(0.3, audioCtx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + duration);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start();
    osc.stop(audioCtx.currentTime + duration);
  } catch (e) {}
}

function playShutterSound() {
  try {
    initAudio();
    const now = audioCtx.currentTime;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(160, now);
    osc.frequency.exponentialRampToValueAtTime(40, now + 0.15);
    gain.gain.setValueAtTime(0.8, now);
    gain.gain.exponentialRampToValueAtTime(0.01, now + 0.15);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start(now);
    osc.stop(now + 0.15);
  } catch (e) {}
}

function playSuccessChime() {
  try {
    initAudio();
    const now = audioCtx.currentTime;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(523.25, now);
    osc.frequency.setValueAtTime(659.25, now + 0.08);
    osc.frequency.setValueAtTime(783.99, now + 0.16);
    gain.gain.setValueAtTime(0.25, now);
    gain.gain.exponentialRampToValueAtTime(0.01, now + 0.4);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start(now);
    osc.stop(now + 0.4);
  } catch (e) {}
}

function playBuzzerSound() {
  try {
    initAudio();
    const now = audioCtx.currentTime;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.type = "sawtooth";
    osc.frequency.setValueAtTime(220, now);
    osc.frequency.setValueAtTime(160, now + 0.2);
    gain.gain.setValueAtTime(0.4, now);
    gain.gain.exponentialRampToValueAtTime(0.01, now + 0.6);
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    osc.start(now);
    osc.stop(now + 0.6);
  } catch (e) {}
}

// ================= KONSTANTA VISUAL =================
const FRAME_STYLE_MAP = {
  white: { bg: "#ffffff", text: "#16140F" },
  black: { bg: "#181818", text: "#F1ECE2" },
  pink: { bg: "#F7D6D0", text: "#16140F" },
  beige: { bg: "#F4EBD9", text: "#16140F" },
  sage: { bg: "#D8E2DC", text: "#16140F" },
};

const FILTER_CSS_MAP = {
  original: "none",
  bw: "grayscale(1) contrast(1.25)",
  vintage: "sepia(0.45) contrast(1.05) saturate(0.85)",
  cool: "hue-rotate(15deg) saturate(1.1) brightness(1.03)",
};

const SAMPLE_GRADIENTS = [
  "linear-gradient(135deg,#FF5A36,#F2D544)",
  "linear-gradient(135deg,#2B3DE0,#9DA8FF)",
  "linear-gradient(135deg,#16140F,#6B6558)",
  "linear-gradient(135deg,#FF5A36,#2B3DE0)",
];

const STEP_LABELS = {
  welcome: "",
  setup: "02 / 04 — Pilih gaya",
  shoot: "03 / 04 — Jepret",
  review: "03 / 04 — Cek foto",
  processing: "Memproses",
  preview: "04 / 04 — Selesai",
};

// ================= STATE SISTEM =================
const state = {
  currentScreen: "welcome",
  layout: "strip_3",
  frameColor: "white",
  filter: "original",
  title: "PHOTOBOX STUDIO",
  totalSlots: 3,
  slots: [null, null, null],
  activeSlotIndex: 0,
  isRetakeMode: false,
  isCapturing: false,

  // Timer Sesi 3 Menit (180 detik)
  sessionSecondsLeft: 180,
  sessionTimerInterval: null,
  isSessionExpired: false,

  // Processing animation
  prosesAnimInterval: null,

  sessionId: null,
  stripUrl: null,
  qrUrl: null,
  downloadUrl: null,
  preferredVideoId: null,
};

// ================= DOM HELPERS =================
function $(id) {
  return document.getElementById(id);
}

const screens = {
  welcome: $("screen-welcome"),
  setup: $("screen-setup"),
  shoot: $("screen-shoot"),
  review: $("screen-review"),
  processing: $("screen-processing"),
  preview: $("screen-preview"),
};

// ================= NAVIGASI SCREEN =================
function showScreen(name) {
  state.currentScreen = name;
  Object.keys(screens).forEach((key) => {
    const el = screens[key];
    if (el) el.classList.toggle("active", key === name);
  });

  const shell = document.querySelector(".kiosk-shell");
  if (shell) shell.classList.toggle("is-shoot", name === "shoot");

  // Update Header Step & Status vs Timer
  const stepLabel = $("header-step-label");
  const camStatus = $("header-cam-status");
  const timerPill = $("session-timer-pill");

  if (name === "welcome") {
    if (stepLabel) stepLabel.style.display = "none";
    if (camStatus) camStatus.style.display = "flex";
    if (timerPill) timerPill.style.display = "none";
  } else {
    if (stepLabel) {
      stepLabel.textContent = STEP_LABELS[name] || "";
      stepLabel.style.display = "block";
    }
    if (camStatus) camStatus.style.display = "none";
    if (timerPill) timerPill.style.display = "flex";
  }

  // Highlight active button in UI Preview Switcher
  document.querySelectorAll(".preview-nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.screen === name);
  });

  if (name !== "shoot") {
    stopCameraPreview();
  }
  if (name !== "processing") {
    stopProcessingAnimation();
  }
}

// ================= GLOBAL TIMER (3 MENIT) =================
function startGlobalTimer(durationSeconds = 180) {
  stopGlobalTimer(false);
  state.sessionSecondsLeft = durationSeconds;
  state.isSessionExpired = false;

  const pill = $("session-timer-pill");
  if (pill) {
    pill.className = "m header-timer";
    if (state.currentScreen !== "welcome") {
      pill.style.display = "flex";
    }
  }
  updateTimerDisplay();

  state.sessionTimerInterval = setInterval(() => {
    state.sessionSecondsLeft--;
    updateTimerDisplay();

    const p = $("session-timer-pill");
    if (p) {
      if (state.sessionSecondsLeft <= 60 && state.sessionSecondsLeft > 30) {
        p.classList.add("warning");
        p.classList.remove("danger");
      } else if (state.sessionSecondsLeft <= 30 && state.sessionSecondsLeft > 0) {
        p.classList.remove("warning");
        p.classList.add("danger");
      }
    }

    if (state.sessionSecondsLeft <= 0) {
      handleTimesUp();
    }
  }, 1000);
}

function updateTimerDisplay() {
  const m = Math.floor(Math.max(0, state.sessionSecondsLeft) / 60);
  const s = Math.max(0, state.sessionSecondsLeft) % 60;
  const formatted = `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  const timerText = $("session-timer-text");
  if (timerText) timerText.textContent = formatted;
}

function stopGlobalTimer(hidePill = true) {
  if (state.sessionTimerInterval) {
    clearInterval(state.sessionTimerInterval);
    state.sessionTimerInterval = null;
  }
  if (hidePill) {
    const pill = $("session-timer-pill");
    if (pill) pill.style.display = "none";
  }
}

function handleTimesUp() {
  stopGlobalTimer(false);
  state.isSessionExpired = true;
  playBuzzerSound();

  // Kunci semua tombol ulangi foto
  document.querySelectorAll(".btn-retake-slot").forEach((btn) => {
    btn.disabled = true;
    btn.textContent = "🔒 WAKTU HABIS";
  });

  // Tampilkan popup Waktu Habis (kecuali jika sudah di halaman Result/Welcome)
  if (state.currentScreen !== "welcome" && state.currentScreen !== "preview") {
    const modal = $("modal-times-up");
    if (modal) modal.classList.add("active");
  }
}

// ================= CEK STATUS KAMERA =================
async function checkCameraStatus() {
  const camIndicator = $("cam-indicator");
  const camText = $("cam-text");
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    const camName = data.camera_name || "Canon EOS 7D";
    if (data.camera_connected || (data.dcc_running && data.camera_connected)) {
      if (camIndicator) camIndicator.className = "cam-dot ready";
      if (camText) camText.textContent = `Kamera siap — ${camName}`;
    } else if (data.dcc_running) {
      if (camIndicator) camIndicator.className = "cam-dot ready";
      if (camText) camText.textContent = `${camName} aktif`;
    } else {
      if (camIndicator) camIndicator.className = "cam-dot offline";
      if (camText) camText.textContent = `Kamera terputus — ${camName}`;
    }
  } catch (e) {
    if (camIndicator) camIndicator.className = "cam-dot offline";
    if (camText) camText.textContent = "Server offline";
  }
}
setInterval(checkCameraStatus, 4000);
checkCameraStatus();

// ================= SETUP LIVE PREVIEW STRIP =================
function updateSetupPreview() {
  const stripEl = $("setup-preview-strip");
  const slotsBox = $("setup-preview-slots");
  const titleEl = $("setup-preview-title");
  const mockTitleEl = $("result-mock-title");

  if (!stripEl || !slotsBox) return;

  const theme = FRAME_STYLE_MAP[state.frameColor] || FRAME_STYLE_MAP.white;
  stripEl.style.background = theme.bg;
  stripEl.style.color = theme.text;

  const cssFilter = FILTER_CSS_MAP[state.filter] || "none";
  const count = state.layout.includes("4") ? 4 : 3;
  const isGrid = state.layout === "grid_4";

  slotsBox.classList.toggle("is-grid", isGrid);
  slotsBox.innerHTML = "";

  for (let i = 0; i < count; i++) {
    const box = document.createElement("b");
    if (isGrid) {
      box.style.height = "84px";
    } else if (count === 4) {
      box.style.height = "74px";
    } else {
      box.style.height = "102px";
    }
    box.style.background = SAMPLE_GRADIENTS[i % SAMPLE_GRADIENTS.length];
    box.style.filter = cssFilter;
    slotsBox.appendChild(box);
  }

  const cleanTitle = (state.title || "PHOTOBOX STUDIO").trim() || "PHOTOBOX STUDIO";
  if (titleEl) titleEl.textContent = cleanTitle;
  if (mockTitleEl) mockTitleEl.textContent = cleanTitle;
}

// ================= WEBCAM / HDMI STREAM & FALLBACK =================
let activeWebcamStream = null;
let isUsbPollingActive = false;
let isUsbFrameInFlight = false;

async function populateCameraDevices() {
  const videoSourceSelect = $("video-source-select");
  if (!videoSourceSelect || !navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
  try {
    const previousVal = videoSourceSelect.value;

    try {
      const tempStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      tempStream.getTracks().forEach((t) => t.stop());
    } catch (e) {}

    const devices = await navigator.mediaDevices.enumerateDevices();
    const videoDevices = devices.filter((d) => d.kind === "videoinput");

    videoSourceSelect.innerHTML = "";

    const optAuto = document.createElement("option");
    optAuto.value = "auto";
    optAuto.textContent = "Otomatis (HDMI 60 FPS)";
    videoSourceSelect.appendChild(optAuto);

    let foundCaptureCardId = null;

    videoDevices.forEach((dev, idx) => {
      const opt = document.createElement("option");
      opt.value = dev.deviceId;
      const label = dev.label || `Kamera ${idx + 1}`;
      opt.textContent = label;
      videoSourceSelect.appendChild(opt);

      const lower = label.toLowerCase();
      if (
        lower.includes("game link") ||
        lower.includes("ezcap") ||
        lower.includes("capture") ||
        lower.includes("cam link") ||
        lower.includes("hdmi") ||
        lower.includes("usb video")
      ) {
        foundCaptureCardId = dev.deviceId;
      }
    });

    const optUsb = document.createElement("option");
    optUsb.value = "dcc_usb";
    optUsb.textContent = "USB digiCamControl";
    videoSourceSelect.appendChild(optUsb);

    if (foundCaptureCardId) {
      state.preferredVideoId = foundCaptureCardId;
    }

    if (previousVal && [...videoSourceSelect.options].some((o) => o.value === previousVal)) {
      videoSourceSelect.value = previousVal;
    } else if (foundCaptureCardId) {
      videoSourceSelect.value = foundCaptureCardId;
    }
  } catch (err) {
    console.warn("Gagal membaca daftar kamera:", err);
  }
}

async function startCameraPreview() {
  const videoSourceSelect = $("video-source-select");
  const hdmiVideo = $("hdmi-video");
  const liveviewImg = $("liveview-img");
  if (!hdmiVideo || !liveviewImg) return;

  const chosen = videoSourceSelect ? videoSourceSelect.value : "auto";

  if (chosen === "dcc_usb") {
    stopWebcamStream();
    hdmiVideo.style.display = "none";
    liveviewImg.style.display = "block";
    startUsbPolling();
    return;
  }

  stopUsbPolling();
  liveviewImg.style.display = "none";
  hdmiVideo.style.display = "block";

  let targetDeviceId = chosen === "auto" ? state.preferredVideoId : chosen;

  const constraints = {
    video: targetDeviceId
      ? { deviceId: { exact: targetDeviceId }, width: { ideal: 1920 }, height: { ideal: 1080 } }
      : { width: { ideal: 1920 }, height: { ideal: 1080 } },
    audio: false,
  };

  try {
    activeWebcamStream = await navigator.mediaDevices.getUserMedia(constraints);
    hdmiVideo.srcObject = activeWebcamStream;
    await hdmiVideo.play();
  } catch (err) {
    console.warn("HDMI capture tidak tersedia, fallback ke USB/hatched canvas:", err.name);
    hdmiVideo.style.display = "none";
    liveviewImg.style.display = "none";
  }
}

function stopCameraPreview() {
  stopWebcamStream();
  stopUsbPolling();
}

function stopWebcamStream() {
  const hdmiVideo = $("hdmi-video");
  if (activeWebcamStream) {
    activeWebcamStream.getTracks().forEach((track) => track.stop());
    activeWebcamStream = null;
  }
  if (hdmiVideo) hdmiVideo.srcObject = null;
}

function startUsbPolling() {
  stopUsbPolling();
  isUsbPollingActive = true;
  isUsbFrameInFlight = false;
  fetchNextUsbFrame();
}

function stopUsbPolling() {
  isUsbPollingActive = false;
  isUsbFrameInFlight = false;
}

function fetchNextUsbFrame() {
  const liveviewImg = $("liveview-img");
  if (!isUsbPollingActive || isUsbFrameInFlight || !liveviewImg) return;
  isUsbFrameInFlight = true;
  const t0 = performance.now();
  const nextFrame = new Image();

  nextFrame.onload = () => {
    if (!isUsbPollingActive) return;
    liveviewImg.src = nextFrame.src;
    isUsbFrameInFlight = false;
    const elapsed = performance.now() - t0;
    setTimeout(fetchNextUsbFrame, Math.max(15, 45 - elapsed));
  };

  nextFrame.onerror = () => {
    isUsbFrameInFlight = false;
    if (isUsbPollingActive) {
      setTimeout(fetchNextUsbFrame, 250);
    }
  };

  nextFrame.src = `http://127.0.0.1:5513/liveview.jpg?rand=${Math.random()}`;
}

// ================= EFEK FLASH =================
function triggerFlash() {
  const flashOverlay = $("flash-overlay");
  if (!flashOverlay) return;
  flashOverlay.classList.remove("active");
  void flashOverlay.offsetWidth;
  flashOverlay.classList.add("active");
  playShutterSound();
}

// ================= INISIALISASI SESI BARU =================
async function startPhotoSession() {
  try {
    const res = await fetch("/api/start-session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        layout: state.layout,
        frame_color: state.frameColor,
        filter: state.filter,
        title: state.title,
      }),
    });
    const data = await res.json();
    state.sessionId = data.session_id;
    state.totalSlots = data.target_photos || (state.layout.includes("4") ? 4 : 3);
    state.slots = new Array(state.totalSlots).fill(null);
    state.activeSlotIndex = 0;
    state.isRetakeMode = false;
    state.isCapturing = false;
    state.stripUrl = null;
    state.qrUrl = null;
    state.downloadUrl = null;

    // Jika timer belum berjalan (misal langsung start), mulai 3 menit
    if (!state.sessionTimerInterval && !state.isSessionExpired) {
      startGlobalTimer(180);
    }

    goToCameraShoot();
  } catch (e) {
    alert("Gagal memulai sesi: " + e.message);
    showScreen("welcome");
  }
}

function goToCameraShoot() {
  showScreen("shoot");
  startCameraPreview();

  const shotOverlay = $("shot-preview-overlay");
  const cdOverlay = $("countdown-overlay");
  if (shotOverlay) shotOverlay.style.display = "none";
  if (cdOverlay) cdOverlay.style.display = "none";
  state.isCapturing = false;

  updateShootUI();
}

function formatSlotNum(idx) {
  return String(idx + 1).padStart(2, "0");
}

function updateShootUI() {
  const currentNum = formatSlotNum(state.activeSlotIndex);
  const banner = $("retake-banner");
  const targetNum = $("retake-target-num");
  const poseInd = $("pose-indicator");
  const capText = $("btn-capture-text");
  const trigBtn = $("btn-trigger-capture");
  const inlineRetakeBtn = $("btn-retake-slot-inline");
  const inlineRetakeText = $("btn-retake-inline-text");
  const counterLabel = $("slot-counter-label");

  const filledCount = state.slots.filter((s) => s !== null).length;

  if (counterLabel) {
    counterLabel.textContent = `Slot foto · ${filledCount} dari ${state.totalSlots} terisi`;
  }

  if (state.isRetakeMode) {
    if (banner) banner.style.display = "block";
    if (targetNum) targetNum.textContent = currentNum;
    if (poseInd) poseInd.textContent = `● Live view · Ulangi ${currentNum}`;
    if (capText) capText.textContent = `JEPRET ULANG ${currentNum}`;
  } else {
    if (banner) banner.style.display = "none";
    if (poseInd) poseInd.textContent = `● Live view`;
    if (capText) capText.textContent = `JEPRET`;
  }

  if (trigBtn) trigBtn.disabled = false;

  // Tombol sekunder kanan bawah ("ULANGI SLOT XX" atau "CEK FOTO")
  if (inlineRetakeBtn && inlineRetakeText) {
    if (filledCount === state.totalSlots && !state.isRetakeMode) {
      inlineRetakeText.textContent = "KE CEK FOTO ➔";
      inlineRetakeBtn.disabled = false;
    } else if (filledCount > 0) {
      // Cari slot terakhir yang sudah terisi
      let lastFilled = -1;
      for (let i = state.totalSlots - 1; i >= 0; i--) {
        if (state.slots[i]) {
          lastFilled = i;
          break;
        }
      }
      inlineRetakeText.textContent = `ULANGI SLOT ${formatSlotNum(lastFilled !== -1 ? lastFilled : 0)}`;
      inlineRetakeBtn.disabled = state.isSessionExpired;
    } else {
      inlineRetakeText.textContent = `ULANGI SLOT ${currentNum}`;
      inlineRetakeBtn.disabled = true;
    }
  }

  renderSlotsTray();
}

function renderSlotsTray() {
  const tray = $("slots-tray");
  if (!tray) return;
  tray.innerHTML = "";

  for (let i = 0; i < state.totalSlots; i++) {
    const photoUrl = state.slots[i];
    const isActive = i === state.activeSlotIndex;
    const isFilled = Boolean(photoUrl);

    const card = document.createElement("div");
    card.className = "slot-row-card";
    if (isActive) {
      card.classList.add("active");
    } else if (isFilled) {
      card.classList.add("filled");
    }

    const numStr = formatSlotNum(i);
    let statusLabel = "Kosong";
    if (isActive && state.isRetakeMode) {
      statusLabel = "Mengulang…";
    } else if (isActive) {
      statusLabel = "Berikutnya";
    } else if (isFilled) {
      statusLabel = "Tersimpan";
    }

    const thumbHtml = isFilled
      ? `<img src="${photoUrl}" alt="Foto ${numStr}">`
      : "";

    card.innerHTML = `
      <div class="slot-row-thumb">${thumbHtml}</div>
      <div class="slot-row-meta">
        <div class="m slot-num">Foto ${numStr}</div>
        <div class="slot-status">${statusLabel}</div>
      </div>
    `;

    // Klik slot yang sudah terisi untuk memilihnya sebagai target retake
    card.addEventListener("click", () => {
      if (state.isCapturing || state.isSessionExpired) return;
      if (isFilled) {
        state.activeSlotIndex = i;
        state.isRetakeMode = true;
        updateShootUI();
      }
    });

    tray.appendChild(card);
  }
}

// ================= MANUAL SHUTTER TRIGGER & COUNTDOWN =================
function triggerManualCapture() {
  const cdOverlay = $("countdown-overlay");
  const cdNum = $("countdown-num");
  const trigBtn = $("btn-trigger-capture");

  if (state.isCapturing || (cdOverlay && cdOverlay.style.display === "flex")) return;
  if (!screens.shoot || !screens.shoot.classList.contains("active")) return;

  state.isCapturing = true;
  if (trigBtn) trigBtn.disabled = true;

  // Mulai Countdown 3.. 2.. 1..
  if (cdOverlay) cdOverlay.style.display = "flex";
  let count = 3;
  if (cdNum) cdNum.textContent = count;
  playBeep(800, 0.12);

  const timer = setInterval(async () => {
    count--;
    if (count > 0) {
      if (cdNum) cdNum.textContent = count;
      playBeep(count === 1 ? 1100 : 800, 0.12);
    } else {
      clearInterval(timer);
      if (cdOverlay) cdOverlay.style.display = "none";

      triggerFlash();
      await executeSlotCapture();
    }
  }, 1000);
}

async function executeSlotCapture() {
  const trigBtn = $("btn-trigger-capture");
  const shotOverlay = $("shot-preview-overlay");
  const shotImg = $("shot-preview-img");
  const shotNum = $("shot-preview-num");

  try {
    const res = await fetch("/api/capture", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slot_index: state.activeSlotIndex }),
    });
    const data = await res.json();

    if (data.success && data.photo_url) {
      state.slots = data.slots;
      renderSlotsTray();

      if (shotImg) shotImg.src = `${data.photo_url}?t=${Date.now()}`;
      if (shotNum) shotNum.textContent = formatSlotNum(state.activeSlotIndex);
      if (shotOverlay) shotOverlay.style.display = "flex";
      playSuccessChime();

      await new Promise((resolve) => setTimeout(resolve, 1600));
      if (shotOverlay) shotOverlay.style.display = "none";

      state.isCapturing = false;

      if (state.isRetakeMode) {
        state.isRetakeMode = false;
        const allFilled = state.slots.every((s) => s !== null);
        if (allFilled) {
          showReviewHub();
        } else {
          const nextEmpty = state.slots.findIndex((s) => s === null);
          state.activeSlotIndex = nextEmpty !== -1 ? nextEmpty : 0;
          updateShootUI();
        }
      } else if (data.all_slots_filled) {
        showReviewHub();
      } else {
        const nextEmpty = state.slots.findIndex((s) => s === null);
        state.activeSlotIndex = nextEmpty !== -1 ? nextEmpty : state.activeSlotIndex + 1;
        updateShootUI();
      }
    } else {
      alert("Gagal mengambil foto: " + (data.error || "Timeout"));
      state.isCapturing = false;
      if (trigBtn) trigBtn.disabled = false;
    }
  } catch (e) {
    alert("Error capture: " + e.message);
    state.isCapturing = false;
    if (trigBtn) trigBtn.disabled = false;
  }
}

// ================= SCREEN 4: REVIEW & SELECTIVE RETAKE HUB =================
function showReviewHub() {
  showScreen("review");
  renderReviewCards();
}

function renderReviewCards() {
  const grid = $("review-cards-grid");
  const summary = $("review-slot-summary");
  if (!grid) return;

  grid.innerHTML = "";
  const filledCount = state.slots.filter((s) => s !== null).length;
  if (summary) {
    summary.textContent = `${filledCount} dari ${state.totalSlots} slot terisi`;
  }

  for (let idx = 0; idx < state.totalSlots; idx++) {
    const photoUrl = state.slots[idx];
    const numStr = formatSlotNum(idx);

    const card = document.createElement("div");
    card.className = "review-slot-card";

    const bgStyle = !photoUrl
      ? `style="background:${SAMPLE_GRADIENTS[idx % SAMPLE_GRADIENTS.length]}"`
      : "";

    const imgHtml = photoUrl
      ? `<img src="${photoUrl}?t=${Date.now()}" alt="Foto ${numStr}">`
      : "";

    card.innerHTML = `
      <div class="review-photo-frame" ${bgStyle}>
        <div class="m review-slot-tag">Foto ${numStr}</div>
        ${imgHtml}
      </div>
      <button class="c btn-retake-slot full-width" data-slot="${idx}" type="button" ${state.isSessionExpired ? "disabled" : ""}>
        ${state.isSessionExpired ? "🔒 WAKTU HABIS" : `ULANGI FOTO ${numStr}`}
      </button>
    `;

    const retakeBtn = card.querySelector(".btn-retake-slot");
    retakeBtn.addEventListener("click", () => {
      if (state.isSessionExpired) return;
      state.isRetakeMode = true;
      state.activeSlotIndex = idx;
      goToCameraShoot();
    });

    grid.appendChild(card);
  }
}

// ================= SCREEN 5: PROCESSING ANIMATION =================
function startProcessingAnimation() {
  stopProcessingAnimation();
  const blocks = document.querySelectorAll("#proses-bar i");
  const stepText = $("proses-step-text");
  const checklist = document.querySelectorAll("#proses-checklist div");
  let step = 1;

  function renderStep(s) {
    blocks.forEach((b, i) => {
      b.className = "";
      if (i < s - 1) b.classList.add("done");
      else if (i === s - 1) b.classList.add("curr");
    });
    if (stepText) stepText.textContent = `Langkah ${s} dari 8`;

    checklist.forEach((line, i) => {
      const idx = i + 1;
      line.className = "";
      if (s >= idx * 2) {
        line.textContent = line.textContent.replace(/^\[.\]/, "[x]");
      } else if (s >= idx * 2 - 1) {
        line.textContent = line.textContent.replace(/^\[.\]/, "[•]");
        line.className = "active-step";
      } else {
        line.textContent = line.textContent.replace(/^\[.\]/, "[ ]");
        line.className = "g";
      }
    });
  }

  renderStep(1);
  state.prosesAnimInterval = setInterval(() => {
    step = step < 8 ? step + 1 : 5;
    renderStep(step);
  }, 380);
}

function stopProcessingAnimation() {
  if (state.prosesAnimInterval) {
    clearInterval(state.prosesAnimInterval);
    state.prosesAnimInterval = null;
  }
}

// ================= GENERATE STRIP & RESULT =================
async function finishAndGenerateStrip() {
  // Hentikan timer sesi karena user sudah masuk fase cetak/download (tidak dibatasi waktu)
  stopGlobalTimer(false);
  showScreen("processing");
  startProcessingAnimation();

  try {
    const res = await fetch("/api/generate-strip", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        layout: state.layout,
        frame_color: state.frameColor,
        filter: state.filter,
        title: state.title,
      }),
    });
    const data = await res.json();

    if (data.success) {
      state.stripUrl = data.strip_url;
      state.qrUrl = data.qr_url;
      state.downloadUrl = data.download_url;

      applyResultScreenData();
      syncFilterChips(state.filter);
      showScreen("preview");
    } else {
      alert("Gagal membuat photo strip: " + data.error);
      showScreen("review");
    }
  } catch (e) {
    alert("Error generate strip: " + e.message);
    showScreen("review");
  }
}

function applyResultScreenData() {
  const stripImg = $("preview-strip-img");
  const stripPlaceholder = $("result-strip-placeholder");
  const qrImg = $("qr-code-img");
  const qrPlaceholder = $("qr-code-placeholder");
  const urlLabel = $("result-download-url");

  if (state.stripUrl) {
    if (stripImg) {
      stripImg.src = `${state.stripUrl}?t=${Date.now()}`;
      stripImg.style.display = "block";
    }
    if (stripPlaceholder) stripPlaceholder.style.display = "none";
  } else {
    if (stripImg) stripImg.style.display = "none";
    if (stripPlaceholder) stripPlaceholder.style.display = "flex";
  }

  if (state.qrUrl) {
    if (qrImg) {
      qrImg.src = `${state.qrUrl}?t=${Date.now()}`;
      qrImg.style.display = "block";
    }
    if (qrPlaceholder) qrPlaceholder.style.display = "none";
  } else {
    if (qrImg) qrImg.style.display = "none";
    if (qrPlaceholder) qrPlaceholder.style.display = "block";
  }

  if (urlLabel) {
    urlLabel.textContent = state.downloadUrl
      ? state.downloadUrl.replace(/^https?:\/\//, "")
      : "…/download/[ID SESI]";
  }
}

function syncFilterChips(newFilter) {
  document.querySelectorAll("#setup-filter-selector .c, #result-filter-selector .btn-filter").forEach((btn) => {
    btn.classList.toggle("on", btn.dataset.filter === newFilter);
  });
}

async function updateResultFilter(newFilter) {
  state.filter = newFilter;
  syncFilterChips(newFilter);
  updateSetupPreview();

  // Jika belum ada sesi riil (mode preview UI), cukup ubah filter CSS pada mock strip
  if (!state.sessionId || !state.stripUrl) {
    const mockStrip = $("result-strip-placeholder");
    if (mockStrip) {
      mockStrip.querySelectorAll("b").forEach((b) => {
        b.style.filter = FILTER_CSS_MAP[newFilter] || "none";
      });
    }
    return;
  }

  const stripImg = $("preview-strip-img");
  if (stripImg) stripImg.style.opacity = "0.45";

  try {
    const res = await fetch("/api/generate-strip", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        layout: state.layout,
        frame_color: state.frameColor,
        filter: state.filter,
        title: state.title,
      }),
    });
    const data = await res.json();
    if (data.success && stripImg) {
      stripImg.src = `${data.strip_url}?t=${Date.now()}`;
    }
  } catch (e) {
    console.error(e);
  } finally {
    if (stripImg) stripImg.style.opacity = "1";
  }
}

// ================= RESET KE MAIN =================
function resetToWelcome() {
  stopGlobalTimer(true);
  stopCameraPreview();
  stopProcessingAnimation();
  state.sessionId = null;
  state.stripUrl = null;
  state.qrUrl = null;
  state.downloadUrl = null;
  state.isSessionExpired = false;
  state.isRetakeMode = false;
  state.isCapturing = false;
  state.slots = new Array(state.totalSlots).fill(null);
  state.activeSlotIndex = 0;
  showScreen("welcome");
}

// ================= FILL LIVE DATE =================
function fillLiveDates() {
  const now = new Date();
  const dd = String(now.getDate()).padStart(2, "0");
  const mm = String(now.getMonth() + 1).padStart(2, "0");
  const yyyy = now.getFullYear();
  const formatted = `${dd}.${mm}.${yyyy}`;
  document.querySelectorAll(".live-date").forEach((el) => {
    el.textContent = formatted;
  });
}

// ================= EVENT LISTENERS =================
document.addEventListener("DOMContentLoaded", () => {
  fillLiveDates();
  updateSetupPreview();
  populateCameraDevices();

  // Screen 1: Welcome -> Mulai Sesi (Langsung nyalakan timer 3 menit & ke Setup)
  const btnStart = $("btn-start");
  if (btnStart) {
    btnStart.addEventListener("click", () => {
      initAudio();
      populateCameraDevices();
      startGlobalTimer(180);
      showScreen("setup");
    });
  }

  // Screen 2: Setup Batal / Ke Kamera
  const btnBackWelcome = $("btn-back-welcome");
  if (btnBackWelcome) {
    btnBackWelcome.addEventListener("click", () => {
      resetToWelcome();
    });
  }

  const btnReadyShoot = $("btn-ready-shoot");
  if (btnReadyShoot) {
    btnReadyShoot.addEventListener("click", () => {
      startPhotoSession();
    });
  }

  // Setup: Layout Cards
  document.querySelectorAll("#layout-selector .layout-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#layout-selector .layout-card").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.layout = btn.dataset.val;
      state.totalSlots = state.layout.includes("4") ? 4 : 3;
      state.slots = new Array(state.totalSlots).fill(null);
      updateSetupPreview();
    });
  });

  // Setup: Warna Frame Swatches
  document.querySelectorAll("#color-selector .color-swatch").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#color-selector .color-swatch").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.frameColor = btn.dataset.val;
      updateSetupPreview();
    });
  });

  // Setup: Filter Chips
  document.querySelectorAll("#setup-filter-selector .c").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.filter = btn.dataset.filter;
      syncFilterChips(state.filter);
      updateSetupPreview();
    });
  });

  // Setup: Custom Strip Title Input
  const titleInput = $("strip-title-input");
  if (titleInput) {
    titleInput.addEventListener("input", () => {
      state.title = titleInput.value;
      updateSetupPreview();
    });
  }

  // Screen 3: Shoot -> Tombol JEPRET
  const btnTrigger = $("btn-trigger-capture");
  if (btnTrigger) {
    btnTrigger.addEventListener("click", () => {
      triggerManualCapture();
    });
  }

  // Screen 3: Shoot -> Tombol ULANGI SLOT / KE CEK FOTO
  const btnInlineRetake = $("btn-retake-slot-inline");
  if (btnInlineRetake) {
    btnInlineRetake.addEventListener("click", () => {
      if (state.isCapturing) return;
      const filledCount = state.slots.filter((s) => s !== null).length;
      if (filledCount === state.totalSlots && !state.isRetakeMode) {
        showReviewHub();
        return;
      }
      if (state.isSessionExpired) return;
      for (let i = state.totalSlots - 1; i >= 0; i--) {
        if (state.slots[i]) {
          state.activeSlotIndex = i;
          state.isRetakeMode = true;
          updateShootUI();
          break;
        }
      }
    });
  }

  // Screen 3: Flip / Mirror Toggle
  const btnToggleMirror = $("btn-toggle-mirror");
  if (btnToggleMirror) {
    btnToggleMirror.addEventListener("click", () => {
      const wrapper = $("liveview-wrapper");
      if (wrapper) {
        wrapper.classList.toggle("mirrored");
        const isNowMirrored = wrapper.classList.contains("mirrored");
        const btnText = $("mirror-btn-text");
        if (btnText) btnText.textContent = isNowMirrored ? "Mode Cermin" : "Flip Normal";
      }
    });
  }

  // Shortcut Keyboard: Spasi untuk jepret & Alt+P untuk toggle UI Preview Bar
  window.addEventListener("keydown", (e) => {
    if (e.altKey && e.key.toLowerCase() === "p") {
      const bar = $("ui-preview-bar");
      if (bar) bar.classList.toggle("hidden");
      return;
    }

    const activeTag = document.activeElement ? document.activeElement.tagName : "";
    if (activeTag === "INPUT" || activeTag === "TEXTAREA" || activeTag === "SELECT") return;

    if (e.code === "Space" && screens.shoot && screens.shoot.classList.contains("active")) {
      e.preventDefault();
      triggerManualCapture();
    }
  });

  // Screen 4: Review -> BUAT STRIP
  const btnProceed = $("btn-proceed-print");
  if (btnProceed) {
    btnProceed.addEventListener("click", () => {
      const hasAnyPhoto = state.slots.some((s) => s !== null);
      if (!hasAnyPhoto) {
        // Mode Preview UI (belum jepret foto asli) -> simulasi Proses -> Result
        showScreen("processing");
        startProcessingAnimation();
        setTimeout(() => {
          applyResultScreenData();
          showScreen("preview");
        }, 1800);
        return;
      }
      finishAndGenerateStrip();
    });
  }

  // Modal Waktu Habis -> OK
  const btnTimesUpOk = $("btn-times-up-ok");
  if (btnTimesUpOk) {
    btnTimesUpOk.addEventListener("click", () => {
      const modal = $("modal-times-up");
      if (modal) modal.classList.remove("active");
      const hasAnyPhoto = state.slots.some((s) => s !== null);
      if (hasAnyPhoto) {
        finishAndGenerateStrip();
      } else {
        resetToWelcome();
      }
    });
  }

  // Screen 6: Result -> Filter Switcher
  document.querySelectorAll("#result-filter-selector .btn-filter").forEach((btn) => {
    btn.addEventListener("click", () => {
      updateResultFilter(btn.dataset.filter);
    });
  });

  // Screen 6: Result -> CETAK STRIP
  const btnPrint = $("btn-print");
  if (btnPrint) {
    btnPrint.addEventListener("click", async () => {
      if (!state.stripUrl) {
        alert("Mode Preview UI: Belum ada strip foto asli untuk dicetak. Mulai sesi & jepret foto dulu ya!");
        return;
      }
      try {
        const res = await fetch("/api/print", { method: "POST" });
        const data = await res.json();
        if (data.success) {
          alert("🖨️ Strip sedang dikirim ke printer. Silakan ambil hasil cetakmu!");
        } else {
          alert("Gagal cetak: " + data.error);
        }
      } catch (e) {
        alert("Error print: " + e.message);
      }
    });
  }

  // Screen 6: Result -> SELESAI
  const btnFinish = $("btn-finish-session");
  if (btnFinish) {
    btnFinish.addEventListener("click", () => {
      resetToWelcome();
    });
  }

  // ================= UI PREVIEW PAGE SWITCHER =================
  document.querySelectorAll(".preview-nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.screen;
      if (target === "shoot") {
        showScreen("shoot");
        startCameraPreview();
        updateShootUI();
      } else if (target === "review") {
        showReviewHub();
      } else if (target === "processing") {
        showScreen("processing");
        startProcessingAnimation();
      } else if (target === "preview") {
        applyResultScreenData();
        showScreen("preview");
      } else if (target === "setup") {
        updateSetupPreview();
        showScreen("setup");
      } else {
        showScreen("welcome");
      }
    });
  });

  const btnHidePreview = $("btn-hide-preview-bar");
  if (btnHidePreview) {
    btnHidePreview.addEventListener("click", () => {
      const bar = $("ui-preview-bar");
      if (bar) bar.classList.add("hidden");
    });
  }
});
