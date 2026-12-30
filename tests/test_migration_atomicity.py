import os
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("WERSS_JWT_SECRET", "test-only-secret")

from jobs import migrate_message_task as migration


class MigrationAtomicityTests(unittest.TestCase):
    def test_commit_failure_rolls_back_and_is_not_swallowed(self):
        flag_query = Mock()
        flag_query.filter.return_value.first.return_value = None
        old_query = Mock()
        old_query.all.return_value = []
        session = Mock()
        session.query.side_effect = [flag_query, old_query, flag_query]
        session.commit.side_effect = RuntimeError("database unavailable")

        with patch.object(migration.db.DB, "get_session", return_value=session), patch.object(
            migration, "ConfigManagement", return_value=Mock()
        ):
            with self.assertRaises(RuntimeError):
                migration.migrate_message_tasks_if_needed()

        session.rollback.assert_called_once()
        session.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
