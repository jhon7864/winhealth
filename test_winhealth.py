"""Run with python -m unittest -v. No live network access required."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import winhealth as wh


class Checks(unittest.TestCase):
    def test_disk_boundary(self):
        self.assertIn("[LOW]", wh.disk_line("C:", 100, 14))
        self.assertIn("[OK]", wh.disk_line("C:", 100, 15))
        self.assertIn("[UNKNOWN]", wh.disk_line("C:", 0, 0))

    def test_cpu_normalised_and_sorted(self):
        a, b = (1, "editor"), (2, "browser")
        rows = wh.rank({a: 100, b: 1}, {a: 101, b: 5}, 2, 4)
        self.assertEqual(rows, [(50.0, 2, "browser"), (12.5, 1, "editor")])

    def test_process_churn(self):
        before = {(1, "old"): 5, (2, "restarted"): 7}
        after = {(1, "new"): 8, (2, "restarted"): 1}
        self.assertEqual(wh.rank(before, after, 2, 4), [])

    @patch("winhealth.powershell")
    def test_ping_status(self, ps):
        ps.return_value = {"ok": True, "ms": 18, "status": "Success"}
        self.assertIn("18 ms", wh.ping("192.0.2.1"))
        ps.return_value = {"ok": False, "ms": 0, "status": "TimedOut"}
        self.assertIn("[CHECK]", wh.ping("192.0.2.1"))

    @patch("winhealth.powershell")
    def test_invalid_address(self, ps):
        with self.assertRaises(ValueError):
            wh.ping("invalid")
        ps.assert_not_called()

    @patch("winhealth.cpu_lines", return_value=["CPU sample"])
    @patch("winhealth.shutil.disk_usage", return_value=SimpleNamespace(total=100, free=25))
    @patch("winhealth.dns_servers", side_effect=OSError)
    def test_partial_report(self, *_):
        output = wh.report(None, 1)
        for expected in ("[UNKNOWN]", "25.0% free", "CPU sample"):
            self.assertIn(expected, output)


if __name__ == "__main__":
    unittest.main()
