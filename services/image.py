from __future__ import annotations

import io
import math

import qrcode
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

from core.config import CONFIG
from core.errors import APIError
from core.http import fetch_bytes
from core.validation import parse_color

Image.MAX_IMAGE_PIXELS = CONFIG.max_image_pixels

MIME = {"png": "image/png", "jpeg": "image/jpeg", "jpg": "image/jpeg", "webp": "image/webp"}


def font(size: int, bold: bool = False):
    candidates = [CONFIG.anton_font_path, CONFIG.root / "assets" / "fonts" / "NotoSans-Regular.ttf"]
    candidates += [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(str(path), size)
        except (OSError, ValueError):
            continue
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default()


def load_image(url: str, max_bytes: int | None = None) -> tuple[Image.Image, int]:
    data = fetch_bytes(url, max_bytes=max_bytes or CONFIG.max_image_bytes)
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise APIError(400, "invalid_image", "The URL did not return a usable image.") from None
    return image, len(data)


def encode(image: Image.Image, fmt: str) -> bytes:
    output = io.BytesIO()
    save_kw = {"optimize": True}
    if fmt == "jpeg":
        image = image.convert("RGB")
        save_kw["quality"] = 88
    image.save(output, format="PNG" if fmt == "png" else fmt.upper(), **save_kw)
    result = output.getvalue()
    output.close()
    return result


def wrap(draw: ImageDraw.ImageDraw, text: str, face, width: int, max_lines: int = 8) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        current = ""
        for word in paragraph.split():
            candidate = f"{current} {word}".strip()
            if current and draw.textlength(candidate, font=face) > width:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: max(1, len(lines[-1]) - 1)] + "…"
    return lines


def caption(image_url: str, text: str, fmt: str) -> tuple[bytes, str]:
    image, _ = load_image(image_url)
    try:
        text = text.upper()
        width, height = image.size
        canvas_w = max(width, 320)
        size = min(96, max(20, canvas_w // 16))
        face = font(size)
        pad = max(10, canvas_w // 40)
        probe = ImageDraw.Draw(image)
        lines = wrap(probe, text, face, canvas_w - 2 * pad, max_lines=6)
        line_h = int(size * 1.15)
        banner_h = pad * 2 + line_h * len(lines)
        result = Image.new("RGB", (canvas_w, height + banner_h), "white")
        draw = ImageDraw.Draw(result)
        for i, line in enumerate(lines):
            tw = draw.textlength(line, font=face)
            draw.text(((canvas_w - tw) / 2, pad + i * line_h), line, font=face, fill="black")
        result.paste(image.convert("RGB"), ((canvas_w - width) // 2, banner_h))
        return encode(result, fmt), MIME[fmt]
    finally:
        image.close()


def quote(avatar_url: str, text: str, author: str, theme: str) -> tuple[bytes, str]:
    image, _ = load_image(avatar_url)
    try:
        dark = theme == "dark"
        bg = (24, 24, 28) if dark else (250, 250, 250)
        fg = (245, 245, 245) if dark else (30, 30, 35)
        muted = (170, 170, 180) if dark else (100, 100, 110)
        w, h = 800, 420
        canvas = Image.new("RGB", (w, h), bg)

        avatar = ImageOps.fit(image.convert("RGBA"), (240, 240), method=Image.Resampling.LANCZOS)
        mask = Image.new("L", (240, 240), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, 239, 239), fill=255)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        layer.paste(avatar, (30, (h - 240) // 2), mask)
        fade = Image.new("L", (w, h))
        for x in range(w):
            alpha = 255 if x < 150 else max(0, int(255 * (1 - (x - 150) / 190)))
            fade.paste(alpha, (x, 0, x + 1, h))
        canvas.paste(layer, (0, 0), fade)

        draw = ImageDraw.Draw(canvas)
        x, max_w = 250, w - 290
        face = font(30)
        lines = wrap(draw, text, face, max_w, max_lines=7)
        draw.multiline_text((x, 90), "\n".join(lines), font=face, fill=fg, spacing=10)
        if author:
            draw.text((x, h - 70), f"— {author}", font=font(22), fill=muted)
        return encode(canvas, "png"), MIME["png"]
    finally:
        image.close()


def swatch(raw: str, fmt: str) -> tuple[bytes, str]:
    info = parse_color(raw)
    if fmt == "json":
        return info, "application/json"
    color = info["hex"]
    canvas = Image.new("RGB", (480, 240), color)
    draw = ImageDraw.Draw(canvas)
    label = f"{color}  /  {info['readable_text']} text"
    face = font(28)
    tw = draw.textlength(label, font=face)
    draw.text(((480 - tw) / 2, 106), label, font=face,
              fill="white" if info["readable_text"] == "white" else "black")
    return encode(canvas, "png"), MIME["png"]


def palette(image_url: str, count: int) -> list[dict]:
    image, _ = load_image(image_url)
    try:
        small = image.convert("RGB")
        small.thumbnail((256, 256))
        quantized = small.quantize(colors=count, method=Image.Quantize.MEDIANCUT)
        colors = quantized.getcolors(maxcolors=256 * 256) or []
        colors.sort(reverse=True)
        values = quantized.getpalette() or []
        result = []
        for freq, index in colors[:count]:
            rgb = tuple(values[index * 3:index * 3 + 3])
            if len(rgb) != 3:
                continue
            result.append({
                "hex": "#%02X%02X%02X" % rgb,
                "rgb": {"r": rgb[0], "g": rgb[1], "b": rgb[2]},
                "pixels": freq,
            })
        small.close()
        quantized.close()
        return result
    finally:
        image.close()


def qr_code(text: str, size: int, fg: str, bg: str) -> tuple[bytes, str]:
    fg_hex = parse_color(fg)["hex"]
    bg_hex = parse_color(bg)["hex"]
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=6, border=4)
    code.add_data(text)
    code.make(fit=True)
    qr = code.make_image(fill_color=fg_hex, back_color=bg_hex).convert("RGB")
    try:
        qr = qr.resize((size, size), Image.Resampling.LANCZOS)
        return encode(qr, "png"), MIME["png"]
    finally:
        qr.close()


def thumbnail(image_url: str, width: int, height: int, fit: str, fmt: str) -> tuple[bytes, str]:
    image, _ = load_image(image_url)
    try:
        if fit == "cover":
            result = ImageOps.fit(image.convert("RGB"), (width, height), method=Image.Resampling.LANCZOS)
        elif fit == "fill":
            result = image.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
        else:
            copy = image.copy()
            copy.thumbnail((width, height), Image.Resampling.LANCZOS)
            background = Image.new("RGB" if fmt == "jpeg" else "RGBA", (width, height),
                                   (255, 255, 255) if fmt == "jpeg" else (0, 0, 0, 0))
            offset = ((width - copy.width) // 2, (height - copy.height) // 2)
            background.paste(copy, offset)
            result = background
            copy.close()
        try:
            return encode(result, fmt), MIME[fmt]
        finally:
            result.close()
    finally:
        image.close()


def collage(image_urls: list[str], cols: int, gap: int, fmt: str) -> tuple[bytes, str]:
    per_image = max(512 * 1024, CONFIG.max_image_bytes // len(image_urls))
    tile = 360
    rows = math.ceil(len(image_urls) / cols)
    width = cols * tile + (cols + 1) * gap
    height = rows * tile + (rows + 1) * gap
    canvas = Image.new("RGB", (width, height), "white" if fmt == "jpeg" else (0, 0, 0, 0))
    try:
        for i, url in enumerate(image_urls):
            image, _ = load_image(url, max_bytes=per_image)
            try:
                cell = ImageOps.fit(image.convert("RGB"), (tile, tile), method=Image.Resampling.LANCZOS)
                canvas.paste(cell, (gap + (i % cols) * (tile + gap), gap + (i // cols) * (tile + gap)))
                cell.close()
            finally:
                image.close()
        return encode(canvas, fmt), MIME[fmt]
    finally:
        canvas.close()


def circle_avatar(image_url: str, size: int, border_width: int, border_color: str) -> tuple[bytes, str]:
    image, _ = load_image(image_url)
    try:
        scale = 4
        big = size * scale
        cut = ImageOps.fit(image.convert("RGBA"), (big, big), method=Image.Resampling.LANCZOS)
        mask = Image.new("L", (big, big), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
        result = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        result.paste(cut, (0, 0), mask)
        if border_width:
            inset = border_width * scale // 2
            draw = ImageDraw.Draw(result)
            draw.ellipse((inset, inset, big - inset - 1, big - inset - 1),
                         outline=parse_color(border_color)["hex"], width=max(1, border_width * scale))
        result = result.resize((size, size), Image.Resampling.LANCZOS)
        try:
            return encode(result, "png"), MIME["png"]
        finally:
            result.close()
    finally:
        image.close()


def image_info(image_url: str) -> dict:
    data = fetch_bytes(image_url)
    try:
        with Image.open(io.BytesIO(data)) as image:
            w, h = image.size
            return {
                "width": w,
                "height": h,
                "aspect_ratio": round(w / h, 4) if h else None,
                "format": image.format,
                "mode": image.mode,
                "animated": getattr(image, "n_frames", 1) > 1,
                "frames": getattr(image, "n_frames", 1),
                "bytes": len(data),
            }
    except (UnidentifiedImageError, OSError, ValueError):
        raise APIError(400, "invalid_image", "The URL did not return a usable image.") from None
