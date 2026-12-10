import json
import unittest
from dataclasses import replace
from unittest.mock import patch

from core.app import create_app
from core.config import CONFIG


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = create_app().test_client()
        cls.headers = {"X-API-Key": CONFIG.api_key} if CONFIG.api_key else {}

    def get(self, path):
        return self.client.get(path, headers=self.headers)

    def post(self, path, payload):
        return self.client.post(path, json=payload, headers=self.headers)

    def test_health_and_docs_are_public_json_and_html(self):
        h = self.client.get("/health")
        self.assertEqual(h.status_code, 200)
        body = h.get_json()
        self.assertEqual(body["status"], "ok")
        self.assertIn("uptime_seconds", body)
        self.assertNotIn("secret", json.dumps(body).lower())
        d = self.client.get("/docs")
        self.assertEqual(d.status_code, 200)
        self.assertIn(b"/utility/circle-avatar", d.data)
        self.assertIn(b"Error codes", d.data)

    def test_error_envelope(self):
        for response in (self.get("/nope"), self.get("/text/clean")):
            self.assertEqual(response.status_code in (404, 405), True)
            self.assertEqual(set(response.get_json()), {"error"})
            self.assertIn("code", response.get_json()["error"])

    def test_missing_required_parameter(self):
        response = self.post("/text/stats", {})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"]["code"], "missing_parameter")

    def test_data_helpers(self):
        self.assertEqual(self.post("/text/stats", {"text": "one two"}).get_json()["words"], 2)
        self.assertEqual(
            self.post("/crypto/hash", {"text": "abc"}).get_json()["hex"],
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )
        self.assertEqual(self.post("/encode/base64", {"text": "hi"}).get_json()["result"], "aGk=")
        self.assertEqual(self.post("/encode/base64", {"text": "aGk=", "action": "decode"}).get_json()["result"], "hi")
        self.assertIn("json", self.post("/json/format", {"data": {"a": 1}}).get_json())
        self.assertTrue(self.post("/utility/color", {"color": "#fff"}).get_json()["hex"] == "#FFFFFF")
        qr_text = self.post("/utility/qr/text", {"text": "hello", "size": 128})
        self.assertEqual(qr_text.status_code, 200)
        self.assertEqual(qr_text.content_type, "image/png")
        self.assertEqual(self.post("/utility/qr/url", {"url": "https://example.com", "size": 128}).status_code, 200)
        self.assertEqual(self.post("/utility/qr/url", {"url": "file:///etc/passwd"}).status_code, 400)
        snow = self.get("/time/snowflake?id=175792613283225601").get_json()
        self.assertEqual(snow["increment"], 1)
        self.assertEqual(len(self.post("/utility/uuid", {"count": 2}).get_json()["uuids"]), 2)
        self.assertEqual(self.post("/text/case", {"text": "A B", "style": "snake"}).get_json()["text"], "a_b")
        self.assertEqual(self.get("/time/now?tz=Asia/Tokyo").status_code, 200)
        self.assertEqual(self.post("/utility/ip", {"ip": "127.0.0.1"}).get_json()["public"], False)
        self.assertEqual(self.post("/utility/http-status", {"status": "404"}).get_json()["code"], 404)

    def test_optional_api_key(self):
        with patch("core.app.CONFIG", replace(CONFIG, api_key="topsecret")):
            client = create_app().test_client()
            self.assertEqual(client.get("/text/stats").status_code, 401)
            self.assertEqual(client.get("/health").status_code, 200)
            self.assertEqual(client.get("/docs").status_code, 200)
            self.assertEqual(
                client.get("/text/stats?id=1", headers={"X-API-Key": "topsecret"}).status_code, 405
            )
            self.assertEqual(
                client.get("/text/stats?id=1", headers={"Authorization": "Bearer topsecret"}).status_code, 405
            )


if __name__ == "__main__":
    unittest.main()
