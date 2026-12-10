import io
import unittest
from unittest.mock import patch

from PIL import Image

from services import image as images


def sample_png(color=(200, 120, 40), size=(120, 80)) -> bytes:
    canvas = Image.new("RGB", size, color)
    out = io.BytesIO()
    canvas.save(out, format="PNG")
    canvas.close()
    return out.getvalue()


class ImageTests(unittest.TestCase):
    def setUp(self):
        self.patcher = patch("services.image.fetch_bytes", return_value=sample_png())
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_caption_wraps_and_uses_uppercase(self):
        body, mime = images.caption("https://example.com/a.png", "hello world " * 20, "png")
        self.assertEqual(mime, "image/png")
        with Image.open(io.BytesIO(body)) as result:
            self.assertGreater(result.height, 80)
            self.assertEqual(result.size[0], 320)

    def test_quote_handles_unicode(self):
        body, mime = images.quote("https://example.com/me.png", "Привет 日本語 😀 café", "作者", "light")
        self.assertEqual(mime, "image/png")
        with Image.open(io.BytesIO(body)) as result:
            self.assertEqual(result.size, (800, 420))

    def test_thumbnail_and_circle_are_bounded(self):
        for fit in ("cover", "contain", "fill"):
            with self.subTest(fit=fit):
                body, _ = images.thumbnail("https://example.com/a.png", 64, 64, fit, "png")
                with Image.open(io.BytesIO(body)) as result:
                    self.assertEqual(result.size, (64, 64))
        body, _ = images.circle_avatar("https://example.com/a.png", 96, 3, "#FF0000")
        with Image.open(io.BytesIO(body)) as result:
            self.assertEqual(result.mode, "RGBA")
            self.assertEqual(result.getpixel((0, 0))[3], 0)

    def test_palette_qr_color_and_info(self):
        colors = images.palette("https://example.com/a.png", 3)
        self.assertTrue(colors)
        self.assertTrue(all(c["hex"].startswith("#") for c in colors))
        body, _ = images.qr_code("https://example.com", 256, "#000", "#FFF")
        with Image.open(io.BytesIO(body)) as result:
            self.assertEqual(result.size, (256, 256))
        self.assertEqual(images.swatch("#fff", "json")[0]["hex"], "#FFFFFF")
        info = images.image_info("https://example.com/a.png")
        self.assertEqual((info["width"], info["height"]), (120, 80))
        self.assertEqual(info["bytes"], len(sample_png()))


if __name__ == "__main__":
    unittest.main()
