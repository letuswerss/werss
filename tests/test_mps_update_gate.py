import os
import unittest

os.environ.setdefault("WERSS_JWT_SECRET", "test-only-secret")

from apis import mps


class MpsUpdateGateTests(unittest.TestCase):
    def setUp(self):
        mps.finish_update("mp-1")

    def tearDown(self):
        mps.finish_update("mp-1")

    def test_same_mp_cannot_start_two_update_threads(self):
        self.assertTrue(mps.try_start_update("mp-1"))
        self.assertFalse(mps.try_start_update("mp-1"))

    def test_finish_allows_retry(self):
        self.assertTrue(mps.try_start_update("mp-1"))
        mps.finish_update("mp-1")
        self.assertTrue(mps.try_start_update("mp-1"))

    def test_different_mps_can_update_in_parallel(self):
        self.assertTrue(mps.try_start_update("mp-1"))
        self.assertTrue(mps.try_start_update("mp-2"))
        mps.finish_update("mp-2")


if __name__ == "__main__":
    unittest.main()
