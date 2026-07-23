import contextlib
import importlib.util
import io
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "list-automation" / "karakeep-list-automation.py"


def load_module():
    spec = importlib.util.spec_from_file_location("karakeep_list_automation_under_test", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("Otomasyon modülü yüklenemedi.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tagged_bookmark(bookmark_id="bookmark-1"):
    return {
        "id": bookmark_id,
        "title": "Android üzerinde Linux uygulamaları",
        "taggingStatus": "success",
        "tags": [{"name": "liste:android", "attachedBy": "ai"}],
    }


class ListMembershipTests(unittest.TestCase):
    def setUp(self):
        self.module = load_module()
        self.calls = []

    def fake_api(self, existing_members):
        def request(method, path, payload=None, expected=(200, 201, 204)):
            self.calls.append((method, path, payload))
            if method == "GET" and path == "/lists":
                return {"lists": [{"id": "list-1", "name": "Android", "type": "manual"}]}
            if method == "GET" and path.startswith("/bookmarks?"):
                return {"bookmarks": [tagged_bookmark()], "nextCursor": None}
            if method == "GET" and path.startswith("/lists/list-1/bookmarks?"):
                return {
                    "bookmarks": [{"id": bookmark_id, "title": "Mevcut kayıt"} for bookmark_id in existing_members],
                    "nextCursor": None,
                }
            if method == "PUT" and path == "/lists/list-1/bookmarks/bookmark-1":
                return None
            raise AssertionError(f"Beklenmeyen API çağrısı: {method} {path}")
        return request

    def run_main(self, existing_members):
        output = io.StringIO()
        with patch.object(self.module, "api_request", side_effect=self.fake_api(existing_members)):
            with contextlib.redirect_stdout(output):
                self.module.main()
        return output.getvalue()

    def test_existing_member_is_not_added_again(self):
        output = self.run_main({"bookmark-1"})
        redundant_puts = [
            call for call in self.calls
            if call[:2] == ("PUT", "/lists/list-1/bookmarks/bookmark-1")
        ]
        self.assertEqual(redundant_puts, [])
        self.assertIn("ZATEN LİSTEDE", output)
        self.assertNotIn("LİSTEYE EKLENDİ", output)

    def test_missing_member_is_added_once(self):
        output = self.run_main(set())
        add_calls = [
            call for call in self.calls
            if call[:2] == ("PUT", "/lists/list-1/bookmarks/bookmark-1")
        ]
        self.assertEqual(len(add_calls), 1)
        self.assertIn("LİSTEYE EKLENDİ", output)

    def test_name_matching_handles_turkish_i_and_acronyms(self):
        self.assertEqual(
            self.module.normalise_name("İnternet"),
            self.module.normalise_name("internet"),
        )
        self.assertEqual(
            self.module.normalise_name("AI"),
            self.module.normalise_name("Ai"),
        )
        self.assertEqual(self.module.turkish_title("Iğdır"), "Iğdır")


if __name__ == "__main__":
    unittest.main()
