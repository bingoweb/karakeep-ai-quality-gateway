import unittest

import app


class CategoryDecisionTests(unittest.TestCase):
    def setUp(self):
        self.result = {
            "listCategory": "Dinler Tarihi",
            "primaryTag": "Ölü Deniz Parşömenleri",
            "secondaryTags": ["Kumran Mağaraları", "Tevrat Tarihi"],
        }

    def test_existing_category_replaces_generated_category(self):
        updated = app.apply_category_decision(
            self.result,
            {"listCategory": "Arkeoloji"},
            ["Arkeoloji", "Tarih"],
        )
        self.assertEqual(updated["listCategory"], "Arkeoloji")

    def test_explicit_keep_new_preserves_generated_category(self):
        updated = app.apply_category_decision(
            self.result,
            {"listCategory": app.CATEGORY_KEEP_NEW},
            ["Arkeoloji"],
        )
        self.assertEqual(updated["listCategory"], "Dinler Tarihi")

    def test_malformed_decision_is_rejected(self):
        with self.assertRaises(ValueError):
            app.apply_category_decision(self.result, {}, ["Arkeoloji"])

    def test_unknown_category_decision_is_rejected(self):
        with self.assertRaises(ValueError):
            app.apply_category_decision(
                self.result,
                {"listCategory": "Bilinmeyen"},
                ["Arkeoloji"],
            )

    def test_schema_constrains_decision(self):
        schema = app.build_category_decision_schema(["Arkeoloji", "Android"])
        self.assertEqual(
            schema["properties"]["listCategory"]["enum"],
            ["Arkeoloji", "Android", app.CATEGORY_KEEP_NEW],
        )


if __name__ == "__main__":
    unittest.main()
