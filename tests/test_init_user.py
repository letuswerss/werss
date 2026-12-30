import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("WERSS_JWT_SECRET", "test-only-secret")

import init_sys


class InitUserSecurityTests(unittest.TestCase):
    def test_missing_credentials_fail_fast(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                init_sys.init_user(Mock())

    def test_existing_user_password_is_not_reset(self):
        session = Mock()
        existing = Mock(password_hash="original-hash")
        session.query.return_value.filter.return_value.first.return_value = existing
        db = Mock()
        db.get_session.return_value = session

        with patch.dict(os.environ, {"WERSS_USERNAME": "admin", "WERSS_PASSWORD": "new-password"}, clear=True):
            init_sys.init_user(db)

        self.assertEqual(existing.password_hash, "original-hash")
        session.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
