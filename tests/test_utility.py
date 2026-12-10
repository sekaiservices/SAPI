import unittest
from uuid import UUID

from core.errors import APIError
from services import text, utility


class UtilityTests(unittest.TestCase):
    def test_uuid_batch(self):
        result = utility.uuid_batch(3)
        self.assertEqual(len(result["uuids"]), 3)
        self.assertTrue(all(UUID(value).version == 4 for value in result["uuids"]))

    def test_url_and_ip(self):
        info = utility.url_info("https://example.com/a/b.jpg?x=1&x=2")
        self.assertEqual(info["host"], "example.com")
        self.assertEqual(info["extension"], "jpg")
        self.assertEqual(info["query"], {"x": ["1", "2"]})
        self.assertEqual(utility.ip_info("127.0.0.1")["type"], "loopback")
        self.assertTrue(utility.ip_info("1.1.1.1")["public"])
        with self.assertRaises(APIError):
            utility.ip_info("nope")

    def test_status_timestamp_and_password(self):
        self.assertEqual(utility.http_status("404")["phrase"], "Not Found")
        self.assertIn("not found", str(utility.http_status("not found")["matches"]).lower())
        moment = utility.timestamp("1700000000", "Asia/Tokyo")
        self.assertEqual(moment["unix"], 1700000000)
        self.assertTrue(moment["local"].endswith("+09:00"))
        with self.assertRaises(APIError):
            utility.timestamp("nope", None)
        self.assertEqual(utility.password_strength("Aa1!aaaaaaaa")["score"], "strong")

    def test_case_conversion(self):
        self.assertEqual(text.change_case("hello brave world", "snake")["text"], "hello_brave_world")
        self.assertEqual(text.change_case("hello brave world", "camel")["text"], "helloBraveWorld")
        self.assertEqual(text.change_case("hello brave world", "pascal")["text"], "HelloBraveWorld")


if __name__ == "__main__":
    unittest.main()
