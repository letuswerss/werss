import asyncio
import os
import unittest
from unittest.mock import Mock, patch

os.environ["WERSS_JWT_SECRET"] = "test-only-jwt-secret"

import jwt
from fastapi import HTTPException, Request

import core.auth as auth


class AuthSecurityTests(unittest.TestCase):
    def test_jwt_secret_comes_from_environment(self):
        self.assertEqual(auth.SECRET_KEY, "test-only-jwt-secret")

    def test_user_lookup_always_closes_session(self):
        session = Mock()
        session.query.return_value.filter.return_value.first.return_value = None
        with patch.object(auth.DB, "get_session", return_value=session):
            self.assertIsNone(auth.get_user("missing"))

        session.close.assert_called_once()

    def test_role_change_is_not_hidden_by_cache(self):
        first = Mock()
        first.__dict__ = {
            "id": "1", "username": "alice", "password_hash": "hash",
            "role": "user", "permissions": None, "is_active": True,
        }
        second = Mock()
        second.__dict__ = {**first.__dict__, "role": "admin"}
        session = Mock()
        session.query.return_value.filter.return_value.first.side_effect = [first, second]

        with patch.object(auth.DB, "get_session", return_value=session):
            self.assertEqual(auth.get_user("alice").role, "user")
            self.assertEqual(auth.get_user("alice").role, "admin")

        self.assertEqual(session.query.call_count, 2)

    def test_jwt_for_deleted_user_is_rejected(self):
        token = auth.create_access_token({"sub": "deleted-user"})
        request = Request({"type": "http", "headers": [], "query_string": b""})

        with patch.object(auth, "get_user", return_value=None):
            with self.assertRaises(HTTPException) as caught:
                asyncio.run(auth.get_current_user(request, token))

        self.assertEqual(caught.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
