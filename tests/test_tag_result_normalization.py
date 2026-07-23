import unittest

import app


class TagResultNormalizationTests(unittest.TestCase):
    def test_strips_list_prefix_and_converts_slug_to_phrase(self):
        result = app.normalize_tag_result(
            {
                "listCategory": "liste:dinler-tarihi",
                "primaryTag": "ölü-deniz-parşömenleri",
                "secondaryTags": ["kumran_mağaraları", "tevrat--tarihi"],
            }
        )
        self.assertEqual(result["listCategory"], "dinler tarihi")
        self.assertEqual(result["primaryTag"], "ölü deniz parşömenleri")
        self.assertEqual(result["secondaryTags"], ["kumran mağaraları", "tevrat tarihi"])

    def test_does_not_mutate_original_result(self):
        original = {
            "listCategory": "liste:android",
            "primaryTag": "linux-android",
            "secondaryTags": ["mobil_masaüstü", "android-uygulamaları"],
        }
        app.normalize_tag_result(original)
        self.assertEqual(original["listCategory"], "liste:android")

    def test_non_dictionary_value_is_returned_unchanged(self):
        self.assertEqual(app.normalize_tag_result("x"), "x")

    def test_preserves_foreign_names_and_ascii_i(self):
        result = app.normalize_tag_result(
            {
                "listCategory": "Cyber_Guvenlik",
                "primaryTag": "Threat-Intelligence",
                "secondaryTags": ["OpenAI", "CTI"],
            }
        )
        self.assertEqual(result["primaryTag"], "Threat Intelligence")
        self.assertEqual(result["secondaryTags"], ["OpenAI", "CTI"])


if __name__ == "__main__":
    unittest.main()
