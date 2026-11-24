"""
generate_archive_memory_frames.py
Menghasilkan template frame dan visual mockup photobox presisi tinggi berdasarkan
referensi "ARCHIVE MEMORY" yang dikirim oleh user:
  - Background: Charcoal Black (#161614) dengan tekstur lipatan kertas analog
  - Header: "ENTER CODE: 012345" + Barcode Cream
  - Ornamen: 8-ray geometric starburst asterisks di margin tepi
  - Footer: "ARCHIVE" (Terracotta Red) + "MEMORY" (Warm Cream) dengan font Bodoni Luxury Serif
Mencakup 3 layout:
  1. Strip 3 (800 x 2400 px, 3 pose vertikal)
  2. Strip 4 (800 x 2400 px, 4 pose vertikal)
  3. Grid 4 (1600 x 2400 px, 4 pose grid 2x2)
"""

import os
import math
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

FONT_DIR = "C:/Windows/Fonts"

def get_bodoni(size):
    candidates = [
        os.path.join(FONT_DIR, "Bodoni Bd BT Bold.ttf"),
        os.path.join(FONT_DIR, "georgiab.ttf"),
        os.path.join(FONT_DIR, "timesbd.ttf"),
    ]
    for c in candidates:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()

def get_sans(size, bold=False):
    candidates = [
        os.path.join(FONT_DIR, "arialbd.ttf" if bold else "arial.ttf"),
        os.path.join(FONT_DIR, "consola.ttf"),
    ]
    for c in candidates:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()

def draw_starburst(draw, cx, cy, r=45, w_ratio=0.18, fill=(250, 238, 224, 255)):
    """Menggambar bunga bintang / asterisk 8 sinar lancip khas editorial Y2K."""
    for i in range(8):
        angle = i * (math.pi / 4) + (math.pi / 8)
        tip_x = cx + r * math.cos(angle)
        tip_y = cy + r * math.sin(angle)
        
        perp = angle + math.pi / 2
        mid_r = r * 0.45
        half_w = r * w_ratio
        
        s1_x = cx + mid_r * math.cos(angle) + half_w * math.cos(perp)
        s1_y = cy + mid_r * math.sin(angle) + half_w * math.sin(perp)
        
        s2_x = cx + mid_r * math.cos(angle) - half_w * math.cos(perp)
        s2_y = cy + mid_r * math.sin(angle) - half_w * math.sin(perp)
        
        draw.polygon([(cx, cy), (s1_x, s1_y), (tip_x, tip_y), (s2_x, s2_y)], fill=fill)

def draw_barcode(draw, x, y, w, h, fill=(250, 238, 224, 255)):
    """Menggambar barcode realistis."""
    # Pola ketebalan garis barcode
    random.seed(42)
    cur_x = x
    while cur_x < x + w:
        bar_w = random.choice([2, 3, 5, 7, 2, 4])
        if cur_x + bar_w > x + w:
            bar_w = x + w - cur_x
        draw.rectangle([cur_x, y, cur_x + bar_w - 1, y + h], fill=fill)
        gap = random.choice([3, 4, 6, 8, 3])
        cur_x += bar_w + gap

def create_sample_photo(w, h, seed):
    """Menghasilkan foto sampel photobox estetik."""
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)

    palettes = [
        ((240, 145, 95), (60, 40, 65)),    # Warm peach & plum
        ((115, 155, 190), (40, 55, 80)),   # Soft cool sky
        ((225, 185, 130), (75, 55, 45)),   # Amber golden film
        ((195, 125, 150), (45, 35, 55)),   # Dusty rose
    ]
    c1, c2 = palettes[seed % len(palettes)]

    for y in range(h):
        t = y / h
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Siluet orang berpose
    cx, cy = w // 2, int(h * 0.65)
    head_r = int(min(w, h) * 0.20)
    draw.ellipse([cx - head_r, cy - head_r, cx + head_r, cy + head_r], fill=(26, 22, 28))
    draw.pieslice([cx - int(w * 0.58), cy, cx + int(w * 0.58), cy + int(h * 0.8)], 180, 360, fill=(26, 22, 28))

    # Awan putih halus di atas siluet seperti referensi
    cloud_cy = int(h * 0.22)
    draw.ellipse([cx - 40, cloud_cy - 20, cx + 40, cloud_cy + 20], fill=(255, 255, 255, 210))
    draw.ellipse([cx - 70, cloud_cy - 10, cx - 10, cloud_cy + 25], fill=(255, 255, 255, 210))
    draw.ellipse([cx + 10, cloud_cy - 10, cx + 70, cloud_cy + 25], fill=(255, 255, 255, 210))

    return img

def render_archive_frame(layout="strip_3", sample_photos=None, transparent_overlay=False):
    """
    Jika transparent_overlay=True -> menghasilkan PNG transparan dengan lubang cutout.
    Jika transparent_overlay=False -> menghasilkan render mockup lengkap dengan foto terpasang.
    """
    BG_COLOR = (22, 22, 20, 255)
    CREAM_COLOR = (250, 238, 224, 255)
    RED_COLOR = (188, 62, 63, 255)

    if layout == "grid_4":
        W, H = 1600, 2400
        cols, rows = 2, 2
        margin_x = 110
        margin_top = 220
        gap = 45
        footer_h = 380
        burst_r = 75
    elif layout == "strip_4":
        W, H = 800, 2400
        cols, rows = 1, 4
        margin_x = 80
        margin_top = 210
        gap = 26
        footer_h = 360
        burst_r = 55
    else:  # strip_3 (exact match rasio referensi)
        W, H = 800, 2400
        cols, rows = 1, 3
        margin_x = 80
        margin_top = 230
        gap = 35
        footer_h = 420
        burst_r = 65

    # Kanvas utama
    canvas = Image.new("RGBA", (W, H), BG_COLOR)
    draw = ImageDraw.Draw(canvas)

    # 1. HEADER ATAS
    # "ENTER CODE: \n 012345"
    f_code_lbl = get_sans(18 if W == 800 else 26, bold=True)
    f_code_val = get_sans(28 if W == 800 else 40, bold=True)
    draw.text((margin_x, 90 if W == 800 else 100), "ENTER CODE:", fill=CREAM_COLOR, font=f_code_lbl)
    draw.text((margin_x, 118 if W == 800 else 138), "012345", fill=CREAM_COLOR, font=f_code_val)

    # Barcode di kanan atas
    bc_w = 260 if W == 800 else 380
    bc_h = 75 if W == 800 else 95
    bc_x = W - margin_x - bc_w
    bc_y = 85 if W == 800 else 95
    draw_barcode(draw, bc_x, bc_y, bc_w, bc_h, fill=CREAM_COLOR)

    # Starburst di pojok kanan atas
    draw_starburst(draw, W - 15, 60, r=burst_r, fill=CREAM_COLOR)

    # 2. FOTO SLOTS GEOMETRY
    avail_w = W - (2 * margin_x) - ((cols - 1) * gap)
    photo_w = avail_w // cols
    avail_h = H - margin_top - footer_h - ((rows - 1) * gap)
    photo_h = avail_h // rows

    slot_boxes = []
    slot_idx = 0
    for r in range(rows):
        for c in range(cols):
            px = margin_x + c * (photo_w + gap)
            py = margin_top + r * (photo_h + gap)
            slot_boxes.append((px, py, px + photo_w, py + photo_h))

            # Jika mode mockup, paste foto
            if sample_photos and slot_idx < len(sample_photos):
                photo = sample_photos[slot_idx].resize((photo_w, photo_h), Image.Resampling.LANCZOS)
                canvas.paste(photo, (px, py))
            elif transparent_overlay:
                # Nanti dilubangi dengan mask transparan
                pass

            slot_idx += 1

    # 3. ORNAMEN STARBURST DI TEPI
    if layout in ["strip_3", "strip_4"]:
        # Kiri antara slot 1 dan 2
        s1_bottom = slot_boxes[0][3]
        draw_starburst(draw, margin_x - 45, s1_bottom + 15, r=burst_r, fill=CREAM_COLOR)

        # Kanan di tengah slot 2
        s2_mid = (slot_boxes[1][1] + slot_boxes[1][3]) // 2
        draw_starburst(draw, W - margin_x + 45, s2_mid, r=burst_r, fill=CREAM_COLOR)

        # Kiri di sela slot terbawah
        s_last_top = slot_boxes[-1][1]
        draw_starburst(draw, margin_x - 45, s_last_top - 15, r=burst_r, fill=CREAM_COLOR)

        # Pojok kanan bawah dekat MEMORY
        draw_starburst(draw, W - 40, H - 40, r=burst_r, fill=CREAM_COLOR)
    else:  # grid_4
        draw_starburst(draw, margin_x - 55, H // 2, r=burst_r, fill=CREAM_COLOR)
        draw_starburst(draw, W - margin_x + 55, H // 2, r=burst_r, fill=CREAM_COLOR)
        draw_starburst(draw, W // 2, margin_top - 30, r=burst_r * 0.7, fill=CREAM_COLOR)
        draw_starburst(draw, W - 60, H - 60, r=burst_r, fill=CREAM_COLOR)

    # 4. FOOTER: "ARCHIVE" (Red) & "MEMORY" (Cream)
    font_archive = get_bodoni(110 if W == 800 else 150)
    font_memory = get_bodoni(120 if W == 800 else 165)

    footer_start_y = H - footer_h + 35
    arch_y = footer_start_y
    memo_y = arch_y + (105 if W == 800 else 140)

    # Sedikit indentasi ke kanan seperti referensi asli
    text_x = margin_x + (30 if W == 800 else 60)
    draw.text((text_x, arch_y), "ARCHIVE", fill=RED_COLOR, font=font_archive)
    draw.text((text_x + (50 if W == 800 else 90), memo_y), "MEMORY", fill=CREAM_COLOR, font=font_memory)

    # 5. JIKA MODE TRANSPARENT OVERLAY (CUTOUT)
    if transparent_overlay:
        # Lubangi area foto agar tembus pandang (RGBA alpha = 0)
        mask = Image.new("L", (W, H), 255)
        mask_draw = ImageDraw.Draw(mask)
        for box in slot_boxes:
            mask_draw.rectangle(box, fill=0)
        canvas.putalpha(mask)

    return canvas


def main():
    print("[*] Generating high-res samples...")
    samples_3 = [create_sample_photo(640, 520, i) for i in range(3)]
    samples_4 = [create_sample_photo(640, 520, i) for i in range(4)]

    out_public = "a:/vscode/kiosk-web/public/mockups"
    out_brain = "C:/Users/ibnus/.gemini/antigravity/brain/d51e1cf5-9b14-4d17-96da-2ab82a93470a"
    out_templates = "a:/vscode/canon7d-detected/templates_frames"

    os.makedirs(out_public, exist_ok=True)
    os.makedirs(out_brain, exist_ok=True)
    os.makedirs(out_templates, exist_ok=True)

    layouts = [
        ("strip_3", samples_3),
        ("strip_4", samples_4),
        ("grid_4", samples_4),
    ]

    for ly, smp in layouts:
        print(f"[*] Generating Archive Memory frame for: {ly}...")

        # 1. Mockup Visual (dengan foto sampel)
        mockup = render_archive_frame(layout=ly, sample_photos=smp, transparent_overlay=False)
        p_mock_pub = os.path.join(out_public, f"mockup_archive_{ly}.jpg")
        p_mock_brain = os.path.join(out_brain, f"mockup_archive_{ly}.jpg")
        mockup.convert("RGB").save(p_mock_pub, quality=95)
        mockup.convert("RGB").save(p_mock_brain, quality=95)
        print(f"  -> Mockup saved: {p_mock_pub}")

        # 2. Template Frame PNG Transparan Cutout (untuk dipakai mesin cetak)
        frame_png = render_archive_frame(layout=ly, sample_photos=None, transparent_overlay=True)
        p_png = os.path.join(out_templates, f"frame_archive_{ly}.png")
        frame_png.save(p_png, "PNG")
        print(f"  -> Template PNG saved: {p_png}")

    print("[✓] All Archive Memory frames & mockups generated successfully!")

if __name__ == "__main__":
    main()
