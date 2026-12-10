import unittest

from core.errors import APIError
from core.http import is_public_ip, parse_url, resolve_host
from core.validation import domain_param


class SSRFTests(unittest.TestCase):
    def test_private_and_reserved_addresses_blocked(self):
        for ip in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "192.168.1.1",
                   "100.64.0.1", "0.0.0.0", "::1", "fd00::1", "224.0.0.1"):
            with self.subTest(ip=ip):
                self.assertFalse(is_public_ip(ip))
        for ip in ("1.1.1.1", "8.8.8.8", "2606:4700:4700::1111"):
            with self.subTest(ip=ip):
                self.assertTrue(is_public_ip(ip))

    def test_url_validation(self):
        with self.assertRaises(APIError) as ctx:
            parse_url("file:///etc/passwd")
        self.assertEqual(ctx.exception.code, "invalid_url")
        with self.assertRaises(APIError) as ctx:
            parse_url("http://user:pass@example.com")
        self.assertEqual(ctx.exception.code, "invalid_url")
        parts, host, port = parse_url("https://Example.com/a?b=1")
        self.assertEqual(host, "example.com")
        self.assertEqual(port, 443)

    def test_localhost_resolution_blocked(self):
        with self.assertRaises(APIError) as ctx:
            resolve_host("localhost", 80)
        self.assertEqual(ctx.exception.code, "blocked_url")

    def test_domain_suffix_blocked(self):
        with self.assertRaises(APIError):
            domain_param("metadata.google.internal")
        self.assertEqual(domain_param("HTTPS://Example.COM"), "example.com")


if __name__ == "__main__":
    unittest.main()
