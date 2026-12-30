import asyncio
import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("WERSS_JWT_SECRET", "test-only-secret")

from fastapi import HTTPException

from apis import api_key


class ApiKeyAuthorizationTests(unittest.TestCase):
    def test_non_admin_without_database_user_cannot_list_all_keys(self):
        session = Mock()
        session.query.return_value.filter.return_value.first.return_value = None

        with patch.object(api_key.DB, "get_session", return_value=session):
            with self.assertRaises(HTTPException) as caught:
                asyncio.run(api_key.get_api_keys({"username": "ghost", "role": "user"}, 1, 10))

        self.assertEqual(caught.exception.status_code, 401)

    def test_non_admin_query_is_scoped_to_own_user_id(self):
        user = Mock(id="user-1")
        user_query = Mock()
        user_query.filter.return_value.first.return_value = user
        query = Mock()
        filtered_query = Mock()
        filtered_query.count.return_value = 0
        filtered_query.order_by.return_value.offset.return_value.limit.return_value.all.return_value = []
        query.filter.return_value = filtered_query
        session = Mock()
        session.query.side_effect = [query, user_query]

        with patch.object(api_key.DB, "get_session", return_value=session):
            result = asyncio.run(api_key.get_api_keys({"username": "alice", "role": "user"}, 1, 10))

        self.assertEqual(result["data"]["total"], 0)
        query.filter.assert_called_once()


if __name__ == "__main__":
    unittest.main()
