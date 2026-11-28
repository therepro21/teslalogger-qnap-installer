"""Exercise configuration and rendering without touching Docker or NAS data."""
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


class ManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage = tempfile.TemporaryDirectory()
        with patch.dict(os.environ, {
            "MANAGER_APP_DIR": str(Path(__file__).resolve().parents[1]),
            "MANAGER_DATA": str(Path(cls.storage.name) / "manager"),
            "BACKUP_DIR": str(Path(cls.storage.name) / "backups"),
        }):
            spec = importlib.util.spec_from_file_location(
                "manager_under_test", Path(__file__).resolve().parents[1] / "qnap_manager.py"
            )
            cls.manager = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cls.manager)

    @classmethod
    def tearDownClass(cls):
        cls.storage.cleanup()

    def test_invalid_timezone_and_host_port_are_rejected(self):
        candidate = dict(self.manager.DEFAULT_CONFIG)
        candidate["TZ"] = "Europe/DoesNotExist"
        with self.assertRaises(ValueError):
            self.manager.validate_config(candidate)
        candidate["TZ"] = "UTC"
        candidate["PUBLIC_HOST"] = "example.com:443"
        with self.assertRaises(ValueError):
            self.manager.validate_config(candidate)

    def test_rendered_page_has_help_and_optional_domain(self):
        handler = object.__new__(self.manager.Handler)
        rendered = []
        handler.send_html = rendered.append
        with patch.object(self.manager, "stack_status", return_value="not installed"):
            handler.render_home()
        page = rendered[0]
        self.assertEqual(page.count('<details class="help">'), 7)
        domain_input = page.split('name="PUBLIC_HOST"', 1)[1].split(">", 1)[0]
        self.assertNotIn("required", domain_input)
        self.assertIn("English", page)

    def test_fresh_install_and_unmanaged_stopped_container(self):
        with patch.object(self.manager, "docker", return_value="") as docker:
            self.manager.existing_container_conflict()
            docker.assert_called_once_with("ps", "-a", "--format", "{{.Names}}")
        with patch.object(self.manager, "docker", side_effect=["teslalogger-db", ""]):
            with self.assertRaisesRegex(RuntimeError, "teslalogger-db"):
                self.manager.existing_container_conflict()


if __name__ == "__main__":
    unittest.main()
