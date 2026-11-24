"""
generate_option4_mockups.py
Script untuk menghasilkan template frame PNG transparan & render mockup visual
untuk Opsi 4: "Analog 35mm Film Roll & Vintage Polaroid"
Mencakup Strip 3, Strip 4, dan Grid 4 dalam 2 varian:
  - Varian 4A: "Dark 35mm Film Negatives / Cine Roll" (Hitam matte, lubang gerigi film sprockets, kode Kodak kuning)
  - Varian 4B: "Warm Cream Vintage Polaroid / 90s Minimal" (Krem kertas polaroid, stempel analog, tanggal typewriter)
"""

import os
import math
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps, ImageEnhance

FONT_DIR = os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts")

def get_font(name: str, size: int):
    candidates = [
        os.path.join(FONT_DIR, name),
        os.path.join(FONT_DIR, "consola.ttf"),
        os.path.join(FONT_DIR, "arialbd.ttf"),
        os.path.join(FONT_DIR, "arial.ttf"),
    ]
    for c in candidates:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, size)
            except Exception:
                pass
    return ImageFont.load_default()

def draw_sprocket_holes(draw, x_left, x_right, y_start, y_end, pitch=75, hole_w=28, hole_h=40, r=6, fill_color=(20, 18, 16), outline=(60, 56, 52)):
    """Menggambar deretan lubang gerigi film roll 35mm."""
    curr_y = y_start
    while curr_y + hole_h <= y_end:
        # Kiri
        draw.rounded_rectangle([x_left, curr_y, x_left + hole_w, curr_y + hole_h], radius=r, fill=fill_color, outline=outline, width=1)
        # Kanan
        draw.rounded_rectangle([x_right, curr_y, x_right + hole_w, curr_y + hole_h], radius=r, fill=fill_color, outline=outline, width=1)
        curr_y += pitch

def make_sample_photo(w, h, seed_idx):
    """Membuat foto contoh dengan warna film hangat estetik (sunset/vintage tone)."""
    img = Image.new("RGB", (w, h))
    draw = ImageDraw.Draw(img)

    palettes = [
        ((235, 130, 88), (70, 40, 65)),    # warm golden hour
        ((110, 150, 180), (45, 60, 85)),   # cool dusk film
        ((220, 175, 120), (80, 55, 45)),   # cozy vintage room
        ((185, 115, 140), (50, 35, 55)),   # lavender sunset
    ]
    c1, c2 = palettes[seed_idx % len(palettes)]

    for y in range(h):
        t = y / h
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    # Tambah siluet subjek (kepala & bahu) agar terlihat seperti orang berpose di photobox
    cx, cy = w // 2, int(h * 0.62)
    head_r = int(min(w, h) * 0.18)
    draw.ellipse([cx - head_r, cy - head_r, cx + head_r, cy + head_r], fill=(30, 26, 34))
    # Badan / bahu
    body_w = int(w * 0.55)
    body_h = int(h * 0.45)
    draw.pieslice([cx - body_w, cy, cx + body_w, cy + body_h * 2], 180, 360, fill=(30, 26, 34))

    # Tambah timestamp kamera analog di pojok kanan bawah foto
    font_ts = get_font("consola.ttf", int(min(w, h) * 0.055))
    ts_text = "'26 11 24"
    draw.text((w - 24, h - 20), ts_text, fill=(255, 140, 20), font=font_ts, anchor="rd")

    # Sedikit grain filter
    noise = Image.effect_noise((w, h), 16)
    noise_colored = ImageOps.colorize(noise, (0, 0, 0), (255, 230, 200))
    img = Image.blend(img, noise_colored, 0.07)
    return img


# ==============================================================================
# VARIAN 4A: DARK 35MM FILM ROLL (Sprockets + Kode Kodak Emas)
# ==============================================================================
def render_35mm_film_strip(layout="strip_3", sample_photos=None):
    if layout == "grid_4":
        W, H = 1600, 2400
        cols, rows = 2, 2
        margin_x = 100
        margin_top = 130
        gap = 50
        footer_h = 320
        sprocket_left_x = 24
        sprocket_right_x = W - 24 - 28
    elif layout == "strip_4":
        W, H = 800, 2400
        cols, rows = 1, 4
        margin_x = 88
        margin_top = 100
        gap = 40
        footer_h = 300
        sprocket_left_x = 18
        sprocket_right_x = W - 18 - 28
    else:  # strip_3
        W, H = 800, 2400
        cols, rows = 1, 3
        margin_x = 92
        margin_top = 110
        gap = 50
        footer_h = 350
        sprocket_left_x = 18
        sprocket_right_x = W - 18 - 28

    canvas = Image.new("RGBA", (W, H), (22, 20, 18, 255))
    draw = ImageDraw.Draw(canvas)

    # Sprocket holes di pinggir
    draw_sprocket_holes(draw, sprocket_left_x, sprocket_right_x, 30, H - 30, pitch=72, hole_w=26, hole_h=38, r=5, fill_color=(8, 7, 6), outline=(50, 46, 42))

    # Teks tepi film roll khas kodak
    font_edge = get_font("consola.ttf", 16)
    amber_text = (245, 175, 45, 230)
    white_text = (220, 218, 212, 190)

    # Slot foto geometry
    avail_w = W - (2 * margin_x) - ((cols - 1) * gap)
    photo_w = avail_w // cols
    avail_h = H - margin_top - footer_h - ((rows - 1) * gap)
    photo_h = avail_h // rows

    slot_idx = 0
    for r in range(rows):
        for c in range(cols):
            px = margin_x + c * (photo_w + gap)
            py = margin_top + r * (photo_h + gap)

            # Teks samping film
            frame_num = f"▶ {slot_idx + 1:02d}A"
            draw.text((sprocket_left_x + 35, py + 20), frame_num, fill=amber_text, font=font_edge)
            draw.text((sprocket_left_x + 35, py + 55), "KODAK 500T", fill=white_text, font=font_edge)

            # Tempel foto sampel jika mode mockup
            if sample_photos and slot_idx < len(sample_photos):
                photo = sample_photos[slot_idx].resize((photo_w, photo_h), Image.Resampling.LANCZOS)
                canvas.paste(photo, (px, py))

            # Garis frame film halus di sekeliling foto
            draw.rectangle([px - 2, py - 2, px + photo_w + 1, py + photo_h + 1], outline=(15, 13, 11), width=3)
            draw.rectangle([px, py, px + photo_w, py + photo_h], outline=(75, 70, 65), width=1)

            slot_idx += 1

    # Desain Footer
    footer_y = H - (footer_h // 2)
    font_title = get_font("arialbd.ttf", 36 if W == 800 else 52)
    font_sub = get_font("consola.ttf", 20 if W == 800 else 28)

    draw.text((W // 2, footer_y - 30), "SUMPAH BOOT · 35MM", fill=(255, 255, 255), font=font_title, anchor="mm")
    draw.text((W // 2, footer_y + 18), "ISO 400 · CINE FILM ARCHIVE · 2026", fill=amber_text, font=font_sub, anchor="mm")

    # Barcode DX film mini di sudut bawah
    bc_y = H - 55
    bc_x = W // 2 - 120
    for i in range(24):
        bw = 3 if (i % 3 == 0 or i % 7 == 0) else 1
        draw.rectangle([bc_x + (i * 10), bc_y, bc_x + (i * 10) + bw, bc_y + 24], fill=white_text)

    return canvas


# ==============================================================================
# VARIAN 4B: WARM CREAM POLAROID (Ecru / Vintage Paper + Stempel Analog)
# ==============================================================================
def render_polaroid_cream_strip(layout="strip_3", sample_photos=None):
    if layout == "grid_4":
        W, H = 1600, 2400
        cols, rows = 2, 2
        margin_x = 90
        margin_top = 110
        gap = 45
        footer_h = 320
    elif layout == "strip_4":
        W, H = 800, 2400
        cols, rows = 1, 4
        margin_x = 60
        margin_top = 90
        gap = 35
        footer_h = 290
    else:  # strip_3
        W, H = 800, 2400
        cols, rows = 1, 3
        margin_x = 65
        margin_top = 100
        gap = 45
        footer_h = 330

    canvas = Image.new("RGBA", (W, H), (246, 242, 233, 255))
    draw = ImageDraw.Draw(canvas)

    # Border vintage dobel di sekeliling kertas polaroid
    draw.rectangle([16, 16, W - 17, H - 17], outline=(200, 192, 178), width=2)
    draw.rectangle([24, 24, W - 25, H - 25], outline=(225, 218, 206), width=1)

    # Slot foto geometry
    avail_w = W - (2 * margin_x) - ((cols - 1) * gap)
    photo_w = avail_w // cols
    avail_h = H - margin_top - footer_h - ((rows - 1) * gap)
    photo_h = avail_h // rows

    slot_idx = 0
    for r in range(rows):
        for c in range(cols):
            px = margin_x + c * (photo_w + gap)
            py = margin_top + r * (photo_h + gap)

            # Tempel foto sampel
            if sample_photos and slot_idx < len(sample_photos):
                photo = sample_photos[slot_idx].resize((photo_w, photo_h), Image.Resampling.LANCZOS)
                canvas.paste(photo, (px, py))

            # Inner photo border (frame polaroid khas)
            draw.rectangle([px - 3, py - 3, px + photo_w + 2, py + photo_h + 2], outline=(218, 210, 198), width=3)
            draw.rectangle([px, py, px + photo_w, py + photo_h], outline=(90, 84, 76), width=1)

            # Stempel kecil angka di tepi sudut
            font_num = get_font("consola.ttf", 16)
            draw.text((px + 12, py + 12), f"NO. {slot_idx+1:02d}", fill=(245, 240, 230), font=font_num)

            slot_idx += 1

    # Desain Footer: Polaroid Handprint / Memo Stamp
    footer_y = H - (footer_h // 2)
    font_title = get_font("arialbd.ttf", 34 if W == 800 else 50)
    font_sub = get_font("georgia.ttf", 22 if W == 800 else 30)

    # Cap stempel bulat retro di sisi kiri footer
    stamp_cx = margin_x + 60
    stamp_cy = footer_y
    stamp_r = 44 if W == 800 else 64
    stamp_color = (185, 75, 60, 220)  # merah terakota vintage
    draw.ellipse([stamp_cx - stamp_r, stamp_cy - stamp_r, stamp_cx + stamp_r, stamp_cy + stamp_r], outline=stamp_color, width=2)
    draw.ellipse([stamp_cx - stamp_r + 6, stamp_cy - stamp_r + 6, stamp_cx + stamp_r - 6, stamp_cy + stamp_r - 6], outline=stamp_color, width=1)
    font_stamp = get_font("arialbd.ttf", 11 if W == 800 else 16)
    draw.text((stamp_cx, stamp_cy - 10), "ORIGINAL", fill=stamp_color, font=font_stamp, anchor="mm")
    draw.text((stamp_cx, stamp_cy + 8), "★ 2026 ★", fill=stamp_color, font=font_stamp, anchor="mm")

    # Tulisan Studio & Tanggal di tengah-kanan footer
    text_x = W // 2 + 35
    draw.text((text_x, footer_y - 28), "SUMPAH BOOT", fill=(45, 40, 36), font=font_title, anchor="mm")
    draw.text((text_x, footer_y + 18), "instant memories · 24 november 2026", fill=(130, 120, 110), font=font_sub, anchor="mm")

    return canvas


def main():
    print("[*] Generating sample photos...")
    samples_3 = [make_sample_photo(640, 480, i) for i in range(3)]
    samples_4 = [make_sample_photo(640, 480, i) for i in range(4)]

    # Folder output
    out_public = "a:/vscode/kiosk-web/public/mockups"
    out_brain = "C:/Users/ibnus/.gemini/antigravity/brain/d51e1cf5-9b14-4d17-96da-2ab82a93470a"
    out_templates = "a:/vscode/canon7d-detected/templates_frames"

    os.makedirs(out_public, exist_ok=True)
    os.makedirs(out_templates, exist_ok=True)

    layouts = [
        ("strip_3", samples_3),
        ("strip_4", samples_4),
        ("grid_4", samples_4),
    ]

    print("[*] Generating Varian 4A: 35mm Dark Cine Film Roll...")
    for ly, smp in layouts:
        img_mock = render_35mm_film_strip(layout=ly, sample_photos=smp)
        p1 = os.path.join(out_public, f"mockup_35mm_{ly}.jpg")
        p2 = os.path.join(out_brain, f"mockup_35mm_{ly}.jpg")
        img_mock.convert("RGB").save(p1, quality=92)
        img_mock.convert("RGB").save(p2, quality=92)
        print(f" -> Saved: {p1}")

    print("[*] Generating Varian 4B: Warm Cream Polaroid / Vintage Paper...")
    for ly, smp in layouts:
        img_mock = render_polaroid_cream_strip(layout=ly, sample_photos=smp)
        p1 = os.path.join(out_public, f"mockup_polaroid_{ly}.jpg")
        p2 = os.path.join(out_brain, f"mockup_polaroid_{ly}.jpg")
        img_mock.convert("RGB").save(p1, quality=92)
        img_mock.convert("RGB").save(p2, quality=92)
        print(f" -> Saved: {p1}")

    print("[✓] All 6 mockups generated successfully!")

if __name__ == "__main__":
    main()
