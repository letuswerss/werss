import asyncio
import os
import unittest
from datetime import datetime
from unittest.mock import Mock, patch

os.environ.setdefault("WERSS_JWT_SECRET", "test-only-secret")

from apis import export


class ExportConcurrencyTests(unittest.TestCase):
    def test_each_export_uses_a_unique_temp_file(self):
        feed = Mock(
            id="1", mp_name="A", mp_cover="", mp_intro="", status=1,
            created_at=datetime(2026, 1, 1), faker_id="f",
        )
        query = Mock()
        query.order_by.return_value.limit.return_value.offset.return_value.all.return_value = [feed]
        session = Mock()
        session.query.return_value = query

        with patch.object(export.DB, "get_session", return_value=session):
            first = asyncio.run(export.export_mps(10, 0, "", {"username": "u"}))
            second = asyncio.run(export.export_mps(10, 0, "", {"username": "u"}))

        self.assertNotEqual(first.path, second.path)
        self.assertTrue(os.path.exists(first.path))
        self.assertTrue(os.path.exists(second.path))
        os.remove(first.path)
        os.remove(second.path)


if __name__ == "__main__":
    unittest.main()
