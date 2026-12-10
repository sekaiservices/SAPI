import unittest

from core.errors import APIError
from core.validation import (
    bool_param, choice_param, domain_param, int_param, parse_color,
    parse_snowflake, parse_youtube_ref, string_param,
)


class ValidationTests(unittest.TestCase):
    def test_color_formats_normalize(self):
        for raw, expected in (("#fff", "#FFFFFF"), ("rgb(255,0,0)", "#FF0000"),
                              ("hsl(0,100%,50%)", "#FF0000")):
            with self.subTest(raw=raw):
                self.assertEqual(parse_color(raw)["hex"], expected)
        info = parse_color("#000000")
        self.assertEqual(info["readable_text"], "white")
        self.assertEqual(parse_color("#FFFFFF")["readable_text"], "black")

    def test_bad_color_rejected(self):
        with self.assertRaises(APIError) as ctx:
            parse_color("rebeccapurple")
        self.assertEqual(ctx.exception.status, 400)

    def test_youtube_refs(self):
        self.assertEqual(parse_youtube_ref("https://youtu.be/dQw4w9WgXcQ", "video")["value"], "dQw4w9WgXcQ")
        self.assertEqual(parse_youtube_ref("dQw4w9WgXcQ", "video")["value"], "dQw4w9WgXcQ")
        self.assertEqual(parse_youtube_ref("https://youtube.com/playlist?list=PLabc1234567", "playlist")["value"], "PLabc1234567")
        self.assertEqual(parse_youtube_ref("https://youtube.com/@nasa", "channel")["kind"], "handle")
        self.assertEqual(parse_youtube_ref("UCabcdefghijklmnopqrstuv", "channel")["kind"], "id")
        with self.assertRaises(APIError):
            parse_youtube_ref("nope", "video")

    def test_snowflake_fields(self):
        result = parse_snowflake("175792613283225601")
        self.assertEqual(result["worker_id"], 275)
        self.assertEqual(result["increment"], 1)
        self.assertTrue(result["iso8601"].endswith("Z"))
        with self.assertRaises(APIError):
            parse_snowflake("12ab")

    def test_params(self):
        self.assertTrue(bool_param({"x": "yes"}, "x"))
        self.assertEqual(choice_param({"x": "PNG"}, "x", {"png"}), "png")
        for func, args, kwargs in (
            (string_param, ({"x": ""}, "x"), {}),
            (int_param, ({"x": "3"}, "x"), {}),
            (domain_param, ("127.0.0.1",), {}),
        ):
            with self.subTest(func=func.__name__), self.assertRaises(APIError):
                func(*args, **kwargs)


if __name__ == "__main__":
    unittest.main()
