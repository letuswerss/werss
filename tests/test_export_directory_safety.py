import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("WERSS_JWT_SECRET", "test-only-secret")

from tools.mdtools import export as article_export


class ExportDirectorySafetyTests(unittest.TestCase):
    def test_zip_export_does_not_delete_preexisting_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_cwd = os.getcwd()
            os.chdir(tmp)
            try:
                output_dir = Path("data/docs/mp")
                output_dir.mkdir(parents=True)
                sentinel = output_dir / "keep.txt"
                sentinel.write_text("do not delete", encoding="utf-8")

                def fake_process_articles(**kwargs):
                    Path(kwargs["docx_path"], "generated.md").write_text("new", encoding="utf-8")
                    return 1

                session = Mock()
                with patch.object(article_export.DB, "get_session", return_value=session), patch.object(
                    article_export, "process_articles", side_effect=fake_process_articles
                ), patch.object(article_export, "sys_notice"):
                    article_export.export_md_to_doc(
                        mp_id="mp", export_pdf=False, zip_filename="out.zip", zip_file=True
                    )

                self.assertTrue(sentinel.exists())
                self.assertTrue((output_dir / "out.zip").exists())
                with zipfile.ZipFile(output_dir / "out.zip") as archive:
                    self.assertIn("generated.md", archive.namelist())
                    self.assertNotIn("keep.txt", archive.namelist())
            finally:
                os.chdir(old_cwd)


if __name__ == "__main__":
    unittest.main()
