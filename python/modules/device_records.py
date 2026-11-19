"""Normalize one explicit target's observations into a reusable device record."""

from __future__ import annotations

from datetime import datetime, timezone

from modules.reachability import validate_ports


def from_reachability(result):
    """Preserve observations without guessing a device's platform or identity."""
    return {
        "device_id": result["target"],
        "identity": {"platform": None, "role": None, "source": "unidentified"},
        "addresses": result["resolved_addresses"],
        "resolution_error": result["resolution_error"],
        "reachable": result["reachable"],
        "icmp": result["icmp"],
        "management_services": [
            {
                "transport": "tcp",
                "port": item["port"],
                "service": item["service"],
                "status": item["status"],
                "detail": item["detail"],
            }
            for item in result["tcp"]
        ],
    }


def build_discovery_report(results, ports):
    """Turn reachability results into a stable list for later collectors."""
    records = [from_reachability(result) for result in results]
    passed = sum(record["reachable"] for record in records)
    return {
        "schema_version": "1.0",
        "check_type": "explicit_target_discovery",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ports": list(validate_ports(ports)),
        "summary": {"total": len(records), "passed": passed, "failed": len(records) - passed},
        "devices": records,
    }
