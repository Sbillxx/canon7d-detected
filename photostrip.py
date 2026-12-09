"""
photostrip.py
Modul untuk menyusun foto-foto pose menjadi Photo Strip estetik menggunakan Pillow.
Mendukung berbagai layout (Strip 3 foto, Strip 4 foto, Grid 2x2), warna frame, dan filter.
"""
from collections import deque
import datetime
import os
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

# Palet warna frame
FRAME_COLORS = {
    "white": {"bg": (255, 255, 255), "text": (30, 30, 30), "accent": (160, 160, 160)},
    "black": {"bg": (24, 24, 24), "text": (245, 245, 245), "accent": (100, 100, 100)},
    "pink": {"bg": (247, 214, 208), "text": (74, 53, 49), "accent": (180, 140, 135)},
    "beige": {"bg": (244, 235, 217), "text": (61, 53, 46), "accent": (165, 150, 135)},
    "sage": {"bg": (216, 226, 220), "text": (45, 58, 52), "accent": (140, 155, 148)},
    "archive": {"bg": (22, 22, 20), "text": (250, 238, 224), "accent": (188, 62, 63)},
    "newspaper": {"bg": (234, 227, 210), "text": (22, 20, 15), "accent": (160, 150, 135)},
}


def apply_filter(image: Image.Image, filter_name: str) -> Image.Image:
    """Menerapkan filter foto (original, bw, vintage, cool)."""
    filter_name = (filter_name or "original").lower()

    if filter_name == "bw":
        gray = ImageOps.grayscale(image)
        # Tambah kontras sedikit agar lebih dramatis
        enhancer = ImageEnhance.Contrast(gray)
        gray = enhancer.enhance(1.25)
        return gray.convert("RGB")

    elif filter_name == "vintage":
        # Trik sepia / warm tint
        rgb = image.convert("RGB")
        r, g, b = rgb.split()
        r = r.point(lambda i: min(255, int(i * 1.1 + 10)))
        g = g.point(lambda i: int(i * 0.95))
        b = b.point(lambda i: int(i * 0.8))
        warm = Image.merge("RGB", (r, g, b))
        # Sedikit turunkan saturasi
        enhancer = ImageEnhance.Color(warm)
        return enhancer.enhance(0.85)

    elif filter_name == "cool":
        rgb = image.convert("RGB")
        r, g, b = rgb.split()
        r = r.point(lambda i: int(i * 0.88))
        b = b.point(lambda i: min(255, int(i * 1.1 + 12)))
        cool = Image.merge("RGB", (r, g, b))
        return cool

    # Default original
    return image.convert("RGB")


def get_font(size: int, bold: bool = False):
    """Mencari font sistem yang tersedia di Windows, fallback ke default font."""
    font_names = [
        "arialbd.ttf" if bold else "arial.ttf",
        "seguisb.ttf" if bold else "segoeui.ttf",
        "calibrib.ttf" if bold else "calibri.ttf",
    ]
    fonts_dir = os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts")
    for name in font_names:
        p = os.path.join(fonts_dir, name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def crop_to_aspect(image: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Crop foto dari tengah (center-crop) agar pas dengan rasio target."""
    target_ratio = target_w / target_h
    img_w, img_h = image.size
    img_ratio = img_w / img_h

    if img_ratio > target_ratio:
        # Foto lebih lebar -> potong sisi kiri dan kanan
        new_w = int(img_h * target_ratio)
        offset = (img_w - new_w) // 2
        crop_box = (offset, 0, offset + new_w, img_h)
    else:
        # Foto lebih tinggi -> potong atas dan bawah
        new_h = int(img_w / target_ratio)
        offset = (img_h - new_h) // 2
        crop_box = (0, offset, img_w, offset + new_h)

    cropped = image.crop(crop_box)
    return cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)


def detect_transparent_slots(overlay: Image.Image, min_area_ratio: float = 0.02):
    """
    Mendeteksi otomatis kotak lubang transparan (alpha < 128) dari file PNG template.
    Mengembalikan list bounding box (x1, y1, x2, y2) terurut dari atas ke bawah, kiri ke kanan.
    """
    rgba = overlay.convert("RGBA")
    alpha = rgba.getchannel("A")
    w, h = rgba.size
    min_area = int(w * h * min_area_ratio)

    visited = bytearray(w * h)
    px = alpha.load()
    boxes = []

    for y in range(h):
        for x in range(w):
            if px[x, y] < 128 and not visited[y * w + x]:
                q = deque([(x, y)])
                visited[y * w + x] = 1
                minx, miny, maxx, maxy = x, y, x, y
                area = 0
                while q:
                    cx, cy = q.popleft()
                    area += 1
                    if cx < minx:
                        minx = cx
                    if cy < miny:
                        miny = cy
                    if cx > maxx:
                        maxx = cx
                    if cy > maxy:
                        maxy = cy
                    for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                        if 0 <= nx < w and 0 <= ny < h and not visited[ny * w + nx] and px[nx, ny] < 128:
                            visited[ny * w + nx] = 1
                            q.append((nx, ny))
                if area >= min_area:
                    boxes.append((minx, miny, maxx + 1, maxy + 1))

    # Urutkan slot berdasarkan baris (toleransi 40px) lalu kiri ke kanan
    boxes.sort(key=lambda b: (b[1] // 40, b[0]))
    return boxes


def render_custom_png_template(
    loaded_images: list,
    template_path: str,
    qr_image_path: str = None,
) -> Image.Image:
    """
    Mesin auto-replace foto ke dalam template PNG transparan apapun.
    Foto otomatis di-crop pas dengan setiap lubang transparan, lalu ditumpuk di bawah PNG.
    """
    overlay = Image.open(template_path).convert("RGBA")
    orig_w, orig_h = overlay.size

    # Upscale halus ke resolusi cetak (lebar minimal 800px untuk strip, 1600px untuk grid/landscape)
    target_w = 800 if orig_h > orig_w * 1.5 else 1600
    if orig_w < target_w:
        scale = target_w / orig_w
        new_w = target_w
        new_h = int(round(orig_h * scale))
        overlay = overlay.resize((new_w, new_h), Image.Resampling.LANCZOS)
    else:
        new_w, new_h = orig_w, orig_h

    slots = detect_transparent_slots(overlay)
    canvas = Image.new("RGBA", (new_w, new_h), (255, 255, 255, 255))

    for idx, (x1, y1, x2, y2) in enumerate(slots):
        img = loaded_images[idx % len(loaded_images)]
        slot_w = max(1, x2 - x1)
        slot_h = max(1, y2 - y1)
        cropped = crop_to_aspect(img, slot_w, slot_h)
        canvas.paste(cropped, (x1, y1))

    canvas.alpha_composite(overlay)

    # Tambahkan QR code kecil di pojok kanan bawah jika tersedia dan muat rapi
    if qr_image_path and os.path.exists(qr_image_path):
        try:
            qr_sz = 92 if new_w <= 900 else 140
            qr_img = Image.open(qr_image_path).resize((qr_sz, qr_sz), Image.Resampling.LANCZOS)
            qr_x = new_w - qr_sz - 24
            qr_y = new_h - qr_sz - 24
            canvas.paste(qr_img, (qr_x, qr_y))
        except Exception:
            pass

    return canvas.convert("RGB")


def create_photostrip(
    image_paths: list,
    output_path: str,
    layout: str = "strip_3",
    frame_color_name: str = "white",
    filter_name: str = "original",
    studio_title: str = "PHOTOBOX STUDIO",
    date_str: str = None,
    qr_image_path: str = None,
) -> str:
    """
    Membuat file Photo Strip dari list foto.
    - layout: 'strip_3' (3 foto vertikal), 'strip_4' (4 foto vertikal), 'grid_4' (2x2)
    - frame_color_name: 'white', 'black', 'pink', 'beige', 'sage', 'archive', 'newspaper'
    """
    theme_key = (frame_color_name or "white").lower()
    theme = FRAME_COLORS.get(theme_key, FRAME_COLORS["white"])
    bg_color = theme["bg"]
    text_color = theme["text"]
    accent_color = theme["accent"]

    if date_str is None:
        date_str = datetime.datetime.now().strftime("%d . %m . %Y")

    # Load dan filter gambar
    loaded_images = []
    for p in image_paths:
        if os.path.exists(p):
            try:
                img = Image.open(p)
                img = apply_filter(img, filter_name)
                loaded_images.append(img)
            except Exception as e:
                print(f"[!] Error loading {p}: {e}")

    if not loaded_images:
        raise ValueError("Tidak ada gambar yang berhasil dimuat.")

    # Cek apakah menggunakan custom PNG template (mis. 'newspaper' -> templates_frames/custom_newspaper.png)
    templates_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates_frames")
    custom_png_candidates = [
        os.path.join(templates_dir, f"custom_{theme_key}_{layout}.png"),
        os.path.join(templates_dir, f"custom_{theme_key}.png"),
    ]
    for custom_path in custom_png_candidates:
        if os.path.exists(custom_path):
            final_img = render_custom_png_template(loaded_images, custom_path, qr_image_path)
            os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
            final_img.save(output_path, quality=95)
            return output_path

    is_archive = theme_key in ["archive", "archive_memory"]

    # Dimensi kanvas resolusi tinggi (standar cetak photo strip 2x6 inch = 800 x 2400 px)
    if is_archive:
        if layout == "grid_4":
            canvas_w, canvas_h = 1600, 2400
            cols, rows = 2, 2
            margin_x = 110
            margin_top = 220
            gap = 45
            footer_h = 380
        elif layout == "strip_4":
            canvas_w, canvas_h = 800, 2400
            cols, rows = 1, 4
            margin_x = 80
            margin_top = 210
            gap = 26
            footer_h = 360
        else:  # default 'strip_3'
            canvas_w, canvas_h = 800, 2400
            cols, rows = 1, 3
            margin_x = 80
            margin_top = 230
            gap = 35
            footer_h = 420
    else:
        if layout == "grid_4":
            canvas_w, canvas_h = 1600, 2400
            cols, rows = 2, 2
            margin_x = 70
            margin_top = 100
            gap = 40
            footer_h = 240
        elif layout == "strip_4":
            canvas_w, canvas_h = 800, 2400
            cols, rows = 1, 4
            margin_x = 55
            margin_top = 80
            gap = 35
            footer_h = 280
        else:  # default 'strip_3'
            canvas_w, canvas_h = 800, 2400
            cols, rows = 1, 3
            margin_x = 60
            margin_top = 90
            gap = 45
            footer_h = 320

    # Buat kanvas dasar
    canvas = Image.new("RGBA" if is_archive else "RGB", (canvas_w, canvas_h), color=bg_color)
    draw = ImageDraw.Draw(canvas)

    # Hitung ukuran kotak foto
    available_w = canvas_w - (2 * margin_x) - ((cols - 1) * gap)
    photo_w = available_w // cols

    available_h = canvas_h - margin_top - footer_h - ((rows - 1) * gap)
    photo_h = available_h // rows

    # Pasang foto ke kanvas
    img_idx = 0
    for r in range(rows):
        for c in range(cols):
            if img_idx < len(loaded_images):
                img = loaded_images[img_idx]
                cropped = crop_to_aspect(img, photo_w, photo_h)

                pos_x = margin_x + c * (photo_w + gap)
                pos_y = margin_top + r * (photo_h + gap)

                # Paste foto
                canvas.paste(cropped, (pos_x, pos_y))

                # Gambar border tipis estetis di sekeliling foto (jika bukan archive)
                if not is_archive:
                    draw.rectangle(
                        [pos_x, pos_y, pos_x + photo_w, pos_y + photo_h],
                        outline=accent_color,
                        width=1,
                    )
                img_idx += 1

    if is_archive:
        # Pasang template overlay PNG transparan di atas foto
        templates_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates_frames")
        template_file = os.path.join(templates_dir, f"frame_archive_{layout}.png")
        if os.path.exists(template_file):
            try:
                overlay = Image.open(template_file).convert("RGBA")
                canvas.alpha_composite(overlay)
            except Exception as e:
                print(f"[!] Warning overlay loading error: {e}")

        # QR Code di footer jika ada
        if qr_image_path and os.path.exists(qr_image_path):
            try:
                qr_sz = 95 if canvas_w == 800 else 130
                qr_img = Image.open(qr_image_path).resize(
                    (qr_sz, qr_sz), Image.Resampling.LANCZOS
                )
                qr_px = canvas_w - margin_x - qr_sz + (15 if canvas_w == 800 else 25)
                qr_py = canvas_h - (footer_h // 2) - (qr_sz // 2) + 20
                canvas.paste(qr_img, (qr_px, qr_py))
            except Exception:
                pass

        canvas = canvas.convert("RGB")
    else:
        # Desain Footer: Brand Title & Tanggal
        font_title = get_font(34, bold=True)
        font_sub = get_font(20, bold=False)

        footer_center_y = canvas_h - (footer_h // 2)

        # QR Code di footer jika ada
        qr_size = 110
        if qr_image_path and os.path.exists(qr_image_path):
            try:
                qr_img = Image.open(qr_image_path).resize(
                    (qr_size, qr_size), Image.Resampling.LANCZOS
                )
                qr_x = canvas_w - margin_x - qr_size
                qr_y = footer_center_y - (qr_size // 2)
                canvas.paste(qr_img, (qr_x, qr_y))
                # Text bergeser ke kiri
                text_area_w = canvas_w - (2 * margin_x) - qr_size - 20
            except Exception:
                text_area_w = canvas_w - (2 * margin_x)
        else:
            text_area_w = canvas_w - (2 * margin_x)

        # Gambar teks judul studio
        draw.text(
            (margin_x + (text_area_w // 2), footer_center_y - 25),
            studio_title,
            fill=text_color,
            font=font_title,
            anchor="mm",
        )

        # Gambar teks tanggal
        draw.text(
            (margin_x + (text_area_w // 2), footer_center_y + 20),
            date_str,
            fill=accent_color,
            font=font_sub,
            anchor="mm",
        )

    # Pastikan direktori tujuan ada
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    canvas.save(output_path, quality=95)
    return output_path

