import unittest
from unittest.mock import patch

import urllib3

from core.errors import APIError
from core.http import fetch, fetch_json, is_public_ip, parse_url


class HttpTests(unittest.TestCase):
    def test_upstream_failure_is_a_502_not_an_attribute_error(self):
        with patch("core.http._pool") as pool:
            pool.return_value.request.side_effect = urllib3.exceptions.SSLError("bad certificate")
            with self.assertRaises(APIError) as ctx:
                fetch("https://example.com/a")
        self.assertEqual((ctx.exception.status, ctx.exception.code), (502, "upstream_error"))

    def test_timeout_is_a_502(self):
        with patch("core.http._pool") as pool:
            pool.return_value.request.side_effect = urllib3.exceptions.TimeoutError("too slow")
            with self.assertRaises(APIError) as ctx:
                fetch_json("https://example.com/api")
        self.assertEqual(ctx.exception.code, "upstream_error")

    def test_resolve_host_uses_checked_ip(self):
        from core.http import resolve_host
        with patch("core.http.socket.getaddrinfo",
                   return_value=[(2, 1, 6, "", ("1.1.1.1", 443))]):
            self.assertEqual(resolve_host("example.com", 443), "1.1.1.1")
        with patch("core.http.socket.getaddrinfo",
                   return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]):
            with self.assertRaises(APIError) as ctx:
                resolve_host("example.com", 443)
            self.assertEqual(ctx.exception.code, "blocked_url")

    def test_redirect_limit(self):
        with patch("core.http.fetch") as mocked:
            from core.config import CONFIG
            mocked.return_value.status = 302
            mocked.return_value.headers = {"location": "/next"}
            mocked.return_value.ok = False
            with self.assertRaises(APIError) as ctx:
                from core.http import fetch_follow
                fetch_follow("https://example.com/a")
        self.assertEqual(ctx.exception.code, "too_many_redirects")
        self.assertEqual(mocked.call_count, CONFIG.max_redirects + 1)


if __name__ == "__main__":
    unittest.main()
