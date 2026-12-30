import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch

from core.hot_topics import service


class DiscoverySyncTests(unittest.TestCase):
    def test_runtime_error_from_task_is_not_retried(self):
        loop = Mock()
        loop.is_running.return_value = False
        task = AsyncMock(side_effect=RuntimeError("business failure"))

        with patch.object(service.asyncio, "get_event_loop", return_value=loop), patch.object(
            service, "run_discovery", task
        ):
            with self.assertRaisesRegex(RuntimeError, "business failure"):
                service.run_discovery_sync(Mock())

        self.assertEqual(task.await_count, 1)

    def test_missing_event_loop_starts_one_loop(self):
        task = AsyncMock(return_value=("run", 1))
        with patch.object(service.asyncio, "get_event_loop", side_effect=RuntimeError("no loop")), patch.object(
            service, "run_discovery", task
        ):
            self.assertEqual(service.run_discovery_sync(Mock()), ("run", 1))

        self.assertEqual(task.await_count, 1)


if __name__ == "__main__":
    unittest.main()
