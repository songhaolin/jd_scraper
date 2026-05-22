import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path


class PlaywrightRuntimeTests(unittest.TestCase):
    def test_sets_packaged_ms_playwright_path_when_frozen(self):
        from src.runtime import configure_playwright_browsers_path

        with tempfile.TemporaryDirectory() as temp_dir:
            app_dir = Path(temp_dir)
            packaged_browsers = app_dir / "ms-playwright"
            packaged_browsers.mkdir()

            env = {}
            configure_playwright_browsers_path(app_dir, frozen=True, env=env)

            self.assertEqual(env["PLAYWRIGHT_BROWSERS_PATH"], str(packaged_browsers))

    def test_does_not_override_existing_playwright_path(self):
        from src.runtime import configure_playwright_browsers_path

        with tempfile.TemporaryDirectory() as temp_dir:
            app_dir = Path(temp_dir)
            (app_dir / "ms-playwright").mkdir()
            env = {"PLAYWRIGHT_BROWSERS_PATH": "custom-path"}

            configure_playwright_browsers_path(app_dir, frozen=True, env=env)

            self.assertEqual(env["PLAYWRIGHT_BROWSERS_PATH"], "custom-path")

    def test_does_not_set_path_when_not_packaged(self):
        from src.runtime import configure_playwright_browsers_path

        with tempfile.TemporaryDirectory() as temp_dir:
            env = {}

            configure_playwright_browsers_path(Path(temp_dir), frozen=False, env=env)

            self.assertNotIn("PLAYWRIGHT_BROWSERS_PATH", env)

    def test_default_result_path_uses_timestamp_suffix(self):
        from src.runtime import default_result_path

        result_path = default_result_path(
            Path("C:/app"),
            now=datetime(2026, 5, 9, 16, 50, 31),
        )

        self.assertEqual(result_path, Path("C:/app/result_20260509_165031.xlsx"))


if __name__ == "__main__":
    unittest.main()
