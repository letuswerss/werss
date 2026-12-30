import unittest

from core.html_safety import sanitize_html


class HtmlSafetyTests(unittest.TestCase):
    def test_removes_script_and_event_handlers(self):
        html = '<p onclick="evil()">hello</p><script>alert(1)</script><img src="x" onerror="evil()">'
        cleaned = sanitize_html(html)

        self.assertNotIn("<script", cleaned.lower())
        self.assertNotIn("onclick", cleaned.lower())
        self.assertNotIn("onerror", cleaned.lower())
        self.assertIn("hello", cleaned)

    def test_removes_javascript_urls(self):
        cleaned = sanitize_html('<a href="javascript:alert(1)">bad</a><a href="https://example.com">ok</a>')

        self.assertNotIn("javascript:", cleaned.lower())
        self.assertIn("https://example.com", cleaned)

    def test_keeps_safe_article_markup(self):
        html = '<h2>Title</h2><p style="color:#333">text <strong>bold</strong></p><img src="https://example.com/a.png">'
        cleaned = sanitize_html(html)

        self.assertIn("<h2>", cleaned)
        self.assertIn("<strong>", cleaned)
        self.assertIn("https://example.com/a.png", cleaned)


if __name__ == "__main__":
    unittest.main()
