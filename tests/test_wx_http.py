import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from core.wx import wx


class WxHttpSecurityTests(unittest.TestCase):
    def test_http_error_status_is_checked(self):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("500")
        response.text = "{}"

        with patch.object(wx.requests, "get", return_value=response):
            self.assertEqual(wx.search_Biz("test"), {})

        response.raise_for_status.assert_called_once()

    def test_article_url_is_not_evaluated(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "pwned"
            malicious_url = f"__import__('pathlib').Path({str(marker)!r}).touch() or 'https://example.com/article'"
            response = Mock(status_code=200, text="<html></html>")

            with patch.object(wx.requests, "get", return_value=response) as get:
                self.assertEqual(wx.content_extract(malicious_url), "")

            self.assertFalse(marker.exists())
            self.assertEqual(get.call_args.args[0], malicious_url)
            self.assertEqual(get.call_args.kwargs["timeout"], 30)

    def test_missing_content_container_returns_empty_string(self):
        response = Mock(status_code=200, text="<html><body>no article</body></html>")
        with patch.object(wx.requests, "get", return_value=response):
            self.assertEqual(wx.content_extract("https://example.com/article"), "")


if __name__ == "__main__":
    unittest.main()
