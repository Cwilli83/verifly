import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modules.profiles import load_profile
from modules.validate_linux import validate_local
from modules.validation import validate_profile


class ProfileTests(unittest.TestCase):
    def test_load_yaml_and_json_profiles(self):
        profile = {
            "name": "lab-srx",
            "platform": "junos",
            "role": "srx",
            "target": "192.0.2.10",
            "checks": {"reachability": True},
            "management": {"expected_services": {"22": "open", "443": "closed"}},
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "lab-srx.json").write_text(json.dumps(profile), encoding="utf-8")
            loaded = load_profile("lab-srx", root)
            self.assertEqual(loaded["management"]["expected_services"], {22: "open", 443: "closed"})
            (root / "lab-srx.yml").write_text(
                "name: lab-srx\nplatform: junos\nrole: srx\ntarget: 192.0.2.10\n"
                "checks:\n  reachability: true\nmanagement:\n  expected_services:\n    22: open\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "multiple profiles"):
                load_profile("lab-srx", root)

    def test_rejects_unsafe_profile_name_and_unsupported_local_junos_check(self):
        with self.assertRaisesRegex(ValueError, "simple name"):
            load_profile("../secrets", ".")
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "bad.yml").write_text(
                "name: bad\nplatform: junos\nrole: srx\n"
                "checks:\n  interface: true\nmanagement:\n  interface: ge-0/0/0\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "require platform: linux"):
                load_profile("bad", directory)


class ValidationTests(unittest.TestCase):
    @patch("modules.validate_linux._run")
    def test_local_linux_state_matches_exact_interface_address_and_gateway(self, run):
        run.side_effect = [
            "eth0 UP 192.0.2.50/24\n",
            "default via 192.0.2.1 dev eth0 proto dhcp\n"
            "default via 203.0.113.1 dev eth1 metric 900\n",
        ]
        profile = {
            "checks": {"interface": True, "ipv4": True, "gateway": True},
            "management": {
                "interface": "eth0", "ipv4": "192.0.2.50/24", "gateway": "192.0.2.1"
            },
        }
        self.assertEqual([check["status"] for check in validate_local(profile)], ["pass"] * 3)
        run.assert_any_call(["ip", "-br", "-4", "addr", "show", "dev", "eth0"])

    @patch("modules.validation.check_target")
    def test_reachable_host_can_fail_management_service_expectation(self, check_target):
        check_target.return_value = {
            "target": "192.0.2.10",
            "resolved_addresses": ["192.0.2.10"],
            "resolution_error": None,
            "reachable": True,
            "icmp": {"status": "pass", "detail": "reply"},
            "tcp": [
                {"port": 22, "service": "ssh", "status": "open", "detail": "connected"},
                {"port": 830, "service": "netconf-ssh", "status": "closed", "detail": "refused"},
            ],
        }
        profile = {
            "name": "lab-srx", "platform": "junos", "role": "srx", "target": "192.0.2.10",
            "checks": {"reachability": True, "interface": False, "ipv4": False, "gateway": False},
            "management": {"expected_services": {22: "open", 830: "open"}},
        }
        report = validate_profile(profile, timeout=0.5)
        self.assertEqual(report["summary"], {"total": 3, "passed": 2, "failed": 1})
        self.assertEqual(report["checks"][0]["name"], "host_reachability")
        self.assertEqual(report["checks"][2]["name"], "tcp/830")
        self.assertEqual(report["observed_device"]["identity"]["source"], "expected_state_profile")
        check_target.assert_called_once_with("192.0.2.10", ports=(22, 830), timeout=0.5, skip_icmp=False)


if __name__ == "__main__":
    unittest.main()
