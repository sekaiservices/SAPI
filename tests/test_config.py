import unittest

from pathlib import Path

from core.config import Config, ROOT


class ConfigTests(unittest.TestCase):
    def test_defaults_are_vps_safe(self):
        c = Config.from_env({})
        self.assertEqual(c.host, "127.0.0.1")
        self.assertLessEqual(c.workers, 2)
        self.assertTrue(c.max_download_bytes <= 8 * 1024 * 1024)
        self.assertIsNone(c.api_key)
        self.assertIsNone(c.youtube_key)
        self.assertEqual(c.root, ROOT)

    def test_env_overrides_and_clamps(self):
        c = Config.from_env({
            "SAPI_PORT": "9000",
            "SAPI_WORKERS": "99",
            "SAPI_CLOUDFLARED_ENABLED": "yes",
            "SAPI_DEBUG": "true",
            "YT_KEY": "secret",
        })
        self.assertEqual(c.port, 9000)
        self.assertEqual(c.workers, 2)
        self.assertTrue(c.cloudflared_enabled)
        self.assertTrue(c.debug)
        self.assertEqual(c.youtube_key, "secret")

    def test_invalid_numbers_fall_back(self):
        c = Config.from_env({"SAPI_PORT": "abc", "SAPI_REQUEST_TIMEOUT": "-4"})
        self.assertEqual(c.port, 8000)
        self.assertEqual(c.request_timeout, 0.5)

    def test_no_dotenv_dependency(self):
        source = (ROOT / "core" / "config.py").read_text(encoding="utf-8")
        self.assertNotIn("import dotenv", source)
        self.assertNotIn("from dotenv", source)

    def test_env_file_loading_and_precedence(self):
        from core.config import load_env_file
        from tempfile import NamedTemporaryFile
        with NamedTemporaryFile("w", suffix=".env", delete=False) as f:
            f.write("# comment\nSAPI_PORT=42069\nYT_KEY='a key'\nSAPI_DEBUG=true\n")
            path = f.name
        try:
            values = load_env_file(Path(path))
            self.assertEqual(values, {"SAPI_PORT": "42069", "YT_KEY": "a key", "SAPI_DEBUG": "true"})
            merged = dict(values, SAPI_PORT="9999")
            self.assertEqual(Config.from_env(merged).port, 9999)
            self.assertTrue(Config.from_env(merged).debug)
        finally:
            import os
            os.unlink(path)

    def test_project_env_file_is_loaded(self):
        from core.config import ENV_FILE, load_env_file
        values = load_env_file(ENV_FILE)
        self.assertIn("SAPI_PORT", values)
        self.assertTrue(values["SAPI_PORT"].isdigit())


if __name__ == "__main__":
    unittest.main()




if __name__ == "__main__":
    unittest.main()
