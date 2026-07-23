import unittest

import app


class RequestRoutingTests(unittest.TestCase):
    def test_tag_schema_has_priority(self):
        payload = {
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "schema": {"properties": {"tags": {"type": "array"}}}
                },
            },
            "messages": [{"role": "user", "content": "Unrelated text"}],
        }
        self.assertTrue(app.is_tagging_request(payload))
        self.assertFalse(app.is_summary_request(payload))

    def test_article_about_tags_does_not_become_tag_request(self):
        payload = {
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Summarize the source in Turkish.\n<TEXT_CONTENT>\n"
                        "Bu makale etiket sistemleri ve otomatik etiketleme hakkındadır."
                    ),
                }
            ]
        }
        self.assertFalse(app.is_tagging_request(payload))
        self.assertTrue(app.is_summary_request(payload))

    def test_article_about_summaries_does_not_override_tagging_instruction(self):
        payload = {
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Analyze the text and suggest relevant tags. Return the key \"tags\".\n"
                        "<TEXT_CONTENT>\nThis article explains summary generation."
                    ),
                }
            ]
        }
        self.assertTrue(app.is_tagging_request(payload))
        self.assertFalse(app.is_summary_request(payload))


if __name__ == "__main__":
    unittest.main()
