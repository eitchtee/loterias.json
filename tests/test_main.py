import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import main


class RunAllServicesTests(unittest.TestCase):
    def test_reports_failure_and_still_runs_every_service_in_order(self):
        ran = []

        def fake(path):
            ran.append(path.stem)
            return path.stem != "federal"

        with patch.object(main, "load_and_run_service", fake):
            self.assertFalse(main.run_all_services())
        self.assertEqual(len(ran), 11)
        self.assertLess(ran.index("mega-sena"), ran.index("mega-sena-da-virada"))

        with patch.object(main, "load_and_run_service", return_value=True):
            self.assertTrue(main.run_all_services())


if __name__ == "__main__":
    unittest.main()
