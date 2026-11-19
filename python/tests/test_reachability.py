import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modules.reachability import (
    build_report,
    check_target,
    check_tcp_port,
    validate_ports,
    write_json_report,
)


class ReachabilityTests(unittest.TestCase):
    def test_validate_ports_preserves_order_and_removes_duplicates(self):
        self.assertEqual(validate_ports([830, 22, 830, 443]), (830, 22, 443))

    def test_validate_ports_rejects_out_of_range_value(self):
        with self.assertRaisesRegex(ValueError, "invalid TCP port"):
            validate_ports([0])

    def test_tcp_check_detects_open_local_port(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            port = listener.getsockname()[1]

            result = check_tcp_port("127.0.0.1", port, timeout=0.5)

        self.assertEqual(result["status"], "open")
        self.assertEqual(result["port"], port)

    @patch("modules.reachability.check_tcp_port")
    @patch("modules.reachability.check_icmp")
    @patch("modules.reachability.resolve_target")
    def test_open_management_port_counts_as_reachable(
        self,
        resolve_target,
        check_icmp,
        check_tcp_port_mock,
    ):
        resolve_target.return_value = (["192.0.2.10"], None)
        check_icmp.return_value = {"status": "fail", "detail": "no reply"}
        check_tcp_port_mock.return_value = {
            "port": 22,
            "service": "ssh",
            "status": "open",
            "detail": "connected",
        }

        result = check_target("switch.example", ports=(22,), timeout=0.5)

        self.assertTrue(result["reachable"])
        self.assertEqual(result["status"], "pass")

    @patch("modules.reachability.resolve_target")
    def test_unresolved_target_fails_without_network_checks(self, resolve_target):
        resolve_target.return_value = ([], "name not known")

        result = check_target("missing.example", ports=(22, 830))

        self.assertFalse(result["reachable"])
        self.assertEqual(result["icmp"]["status"], "error")
        self.assertTrue(all(item["status"] == "error" for item in result["tcp"]))

    def test_json_report_contains_summary(self):
        results = [
            {
                "target": "192.0.2.10",
                "resolved_addresses": ["192.0.2.10"],
                "resolution_error": None,
                "icmp": {"status": "pass", "detail": "reply"},
                "tcp": [],
                "reachable": True,
                "status": "pass",
            }
        ]
        report = build_report(results, ports=(22,))

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reports" / "reachability.json"
            saved_path = write_json_report(path, report)
            saved_report = json.loads(saved_path.read_text(encoding="utf-8"))

        self.assertEqual(saved_report["summary"]["passed"], 1)
        self.assertEqual(saved_report["check_type"], "management_reachability")


if __name__ == "__main__":
    unittest.main()
