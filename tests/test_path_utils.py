import os
import tempfile
import unittest

from core.path_utils import resolve_within_root


class ResolveWithinRootTests(unittest.TestCase):
    def test_allows_file_inside_root(self):
        with tempfile.TemporaryDirectory() as root:
            path = resolve_within_root(root, "mp", "export.zip")
            self.assertEqual(path, os.path.realpath(os.path.join(root, "mp", "export.zip")))

    def test_rejects_parent_traversal(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                resolve_within_root(root, "..", "secret.txt")

    def test_rejects_sibling_directory_with_same_prefix(self):
        with tempfile.TemporaryDirectory() as parent:
            root = os.path.join(parent, "docs")
            sibling = os.path.join(parent, "docs-evil")
            os.makedirs(root)
            os.makedirs(sibling)

            with self.assertRaises(ValueError):
                resolve_within_root(root, "../docs-evil/secret.txt")

    def test_rejects_absolute_path_outside_root(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                resolve_within_root(root, "/etc/passwd")


if __name__ == "__main__":
    unittest.main()
