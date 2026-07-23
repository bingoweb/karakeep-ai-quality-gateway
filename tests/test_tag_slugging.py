import unittest

import app


class TagSluggingTests(unittest.TestCase):
    def test_foreign_proper_names_keep_ascii_i(self):
        self.assertEqual(app.slugify("Threat Intelligence"), "threat-intelligence")
        self.assertEqual(app.slugify("OpenAI"), "openai")
        self.assertEqual(app.slugify("CTI"), "cti")

    def test_existing_turkish_slugging_is_preserved(self):
        self.assertEqual(app.slugify("Yazılım Geliştirme"), "yazılım-geliştirme")
        self.assertEqual(app.slugify("Işık ve Isı"), "ışık-ve-ısı")


if __name__ == "__main__":
    unittest.main()
