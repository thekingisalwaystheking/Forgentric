import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import create_app

class RebrandTests(unittest.TestCase):
    def test_legacy_database_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            legacy = Path(temp) / "devquest.sqlite"
            with patch.dict(os.environ, {"DEVQUEST_DATA_DIR": temp}, clear=True):
                old = create_app({"DATABASE": str(legacy), "SECRET_KEY": "testing"})
                self.assertEqual(old.test_cli_runner().invoke(args=["seed-demo"]).exit_code, 0)
                new = create_app({"TESTING": True, "SECRET_KEY": "testing"})
                self.assertEqual(Path(new.config["DATABASE"]).resolve(), legacy.resolve())
                self.assertFalse((Path(temp) / "forgentric.sqlite").exists())
                with new.test_client() as client:
                    response = client.get("/login")
                    self.assertIn(b"Forgentric", response.data)
                    self.assertNotIn(b"DevQuest", response.data)
    def test_fresh_data_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.dict(os.environ, {"FORGENTRIC_DATA_DIR": temp}, clear=True):
                app = create_app({"TESTING": True, "SECRET_KEY": "testing"})
                self.assertEqual(Path(app.config["DATABASE"]).resolve(), (Path(temp) / "forgentric.sqlite").resolve())

if __name__ == "__main__":
    unittest.main()
