import asyncio
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("WERSS_JWT_SECRET", "test-only-secret")
os.environ.setdefault("ENCRYPTION_KEY", "test-only-encryption-key")
os.environ.setdefault("LIC_KEY", "test-only-license-key")

from fastapi import HTTPException

from apis import tools
from core.auth import get_current_user


class ExportDownloadSecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_cwd = os.getcwd()
        os.chdir(self.tmp.name)
        Path("data/docs/mp").mkdir(parents=True)
        Path("data/docs/mp/export.zip").write_bytes(b"zip")

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.tmp.cleanup()

    def test_download_route_requires_authentication(self):
        route = next(route for route in tools.router.routes if route.path.endswith("/export/download"))
        self.assertIn(get_current_user, [dependency.call for dependency in route.dependant.dependencies])

    def test_download_rejects_parent_traversal(self):
        with self.assertRaises(HTTPException) as caught:
            asyncio.run(tools.download_export_file("../secret.zip", "mp", False, {"username": "u"}))
        self.assertEqual(caught.exception.status_code, 403)

    def test_download_rejects_sibling_prefix(self):
        Path("data/docs-evil").mkdir(parents=True)
        Path("data/docs-evil/secret.zip").write_bytes(b"secret")
        with self.assertRaises(HTTPException) as caught:
            asyncio.run(tools.download_export_file("secret.zip", "../docs-evil", False, {"username": "u"}))
        self.assertEqual(caught.exception.status_code, 403)

    def test_download_allows_file_inside_mp_directory(self):
        response = asyncio.run(tools.download_export_file("export.zip", "mp", False, {"username": "u"}))
        self.assertTrue(response.path.endswith("data/docs/mp/export.zip"))


if __name__ == "__main__":
    unittest.main()
