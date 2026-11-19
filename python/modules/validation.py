"""Compare observed state with a device's declared expected state."""

from __future__ import annotations

from datetime import datetime, timezone

from modules.device_records import from_reachability
from modules.reachability import DEFAULT_PORTS, check_target
from modules.validate_linux import validate_local


def validate_profile(profile, timeout=1.5, skip_icmp=False):
    results = []
    observed = None
    device_record = None
    if profile["checks"]["reachability"]:
        services = profile["management"]["expected_services"]
        ports = tuple(services) or DEFAULT_PORTS
        observed = check_target(profile["target"], ports=ports, timeout=timeout, skip_icmp=skip_icmp)
        device_record = from_reachability(observed)
        device_record["identity"] = {
            "platform": profile["platform"],
            "role": profile["role"],
            "source": "expected_state_profile",
        }
        results.append({
            "name": "host_reachability",
            "expected": "reachable",
            "actual": "reachable" if observed["reachable"] else "unreachable",
            "status": "pass" if observed["reachable"] else "fail",
        })
        actual_ports = {
            item["port"]: item["status"]
            for item in device_record["management_services"]
        }
        for port, expected in services.items():
            actual = actual_ports[port]
            results.append({
                "name": f"tcp/{port}",
                "expected": expected,
                "actual": actual,
                "status": "pass" if actual == expected else "fail",
            })

    if any(profile["checks"][key] for key in ("interface", "ipv4", "gateway")):
        try:
            results.extend(validate_local(profile))
        except RuntimeError as exc:
            for key in ("interface", "ipv4", "gateway"):
                if profile["checks"][key]:
                    results.append({"name": key, "expected": str(profile["management"].get(key)), "actual": str(exc), "status": "error"})

    passed = sum(item["status"] == "pass" for item in results)
    return {
        "schema_version": "1.0",
        "check_type": "expected_state_validation",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "device": profile["name"],
        "platform": profile["platform"],
        "role": profile["role"],
        "target": profile["target"],
        "checks": results,
        "summary": {"total": len(results), "passed": passed, "failed": len(results) - passed},
        "observed_reachability": observed,
        "observed_device": device_record,
    }
