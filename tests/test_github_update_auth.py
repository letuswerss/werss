import os
import unittest

os.environ.setdefault("WERSS_JWT_SECRET", "test-only-secret")

from apis.github_update import UpdateRequest, router
from core.auth import get_current_user


class GitHubUpdateAuthTests(unittest.TestCase):
    def test_all_routes_require_authentication(self):
        for route in router.routes:
            calls = [dependency.call for dependency in route.dependant.dependencies]
            self.assertIn(get_current_user, calls, f"{route.path} 缺少认证依赖")

    def test_request_cannot_choose_arbitrary_repository_path(self):
        self.assertNotIn("path", UpdateRequest.model_fields)


if __name__ == "__main__":
    unittest.main()
