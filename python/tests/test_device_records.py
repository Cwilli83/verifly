import unittest

from modules.device_records import build_discovery_report, from_reachability


class DeviceRecordTests(unittest.TestCase):
    def test_normalizes_management_observations_without_guessing_platform(self):
        result = {
            "target": "lab-switch.example",
            "resolved_addresses": ["192.0.2.21"],
            "resolution_error": None,
            "icmp": {"status": "fail", "detail": "no reply"},
            "tcp": [
                {"port": 22, "service": "ssh", "status": "open", "detail": "connected"},
                {"port": 830, "service": "netconf-ssh", "status": "closed", "detail": "refused"},
            ],
            "reachable": True,
            "status": "pass",
        }
        record = from_reachability(result)
        self.assertEqual(record["device_id"], "lab-switch.example")
        self.assertEqual(record["identity"]["platform"], None)
        self.assertEqual(record["management_services"][0]["status"], "open")
        self.assertTrue(record["reachable"])

        report = build_discovery_report([result], ports=(22, 830))
        self.assertEqual(report["summary"], {"total": 1, "passed": 1, "failed": 0})
        self.assertEqual(report["devices"], [record])

    def test_unresolved_target_remains_a_failed_device_record(self):
        result = {
            "target": "missing.example", "resolved_addresses": [],
            "resolution_error": "name not known", "reachable": False,
            "icmp": {"status": "error", "detail": "unresolved"},
            "tcp": [{"port": 22, "service": "ssh", "status": "error", "detail": "unresolved"}],
        }
        report = build_discovery_report([result], ports=(22,))
        self.assertEqual(report["summary"]["failed"], 1)
        self.assertEqual(report["devices"][0]["addresses"], [])
        self.assertEqual(report["devices"][0]["resolution_error"], "name not known")


if __name__ == "__main__":
    unittest.main()
