import unittest

import app


class ExistingListCategoryTests(unittest.TestCase):
    def test_extracts_and_deduplicates_list_categories(self):
        messages = [{"role": "user", "content": "[liste:arkeoloji, liste:Arkeoloji, liste:cyber-guvenlik]"}]
        self.assertEqual(
            app.extract_existing_list_categories(messages),
            ["arkeoloji", "cyber guvenlik"],
        )

    def test_ignores_instructional_category_placeholders(self):
        messages = [{"role": "user", "content": "Örnek: liste:ana-kategori; gerçek: liste:android"}]
        self.assertEqual(app.extract_existing_list_categories(messages), ["android"])

    def test_existing_category_is_recognized(self):
        self.assertTrue(app.category_is_existing("Yazılım Geliştirme", ["yazılım-geliştirme"]))

    def test_new_category_is_not_existing(self):
        self.assertFalse(app.category_is_existing("Dinler Tarihi", ["Arkeoloji"]))


if __name__ == "__main__":
    unittest.main()
