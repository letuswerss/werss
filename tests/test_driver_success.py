import unittest
from unittest.mock import patch

from driver import success


class LoginSuccessTests(unittest.TestCase):
    def test_success_without_ext_data_does_not_raise(self):
        data = {"token": "secret", "expiry": {"expiry_time": "2026-01-01", "remaining_seconds": 1}}

        with patch.object(success, "set_token") as set_token, patch.object(success, "print_success"):
            success.Success(data)

        set_token.assert_called_once_with(data, None)
        self.assertTrue(success.getStatus())

    def test_success_with_ext_data_uses_safe_name_lookup(self):
        data = {"token": "secret", "expiry": {"expiry_time": "2026-01-01", "remaining_seconds": 1}}

        with patch.object(success, "set_token"), patch.object(success, "print_success"):
            success.Success(data, {})

        self.assertTrue(success.getStatus())


if __name__ == "__main__":
    unittest.main()
