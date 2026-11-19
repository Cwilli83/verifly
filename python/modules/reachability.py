#!/usr/bin/env python3

"""Read-only management reachability checks for explicitly supplied targets."""

from __future__ import annotations

import json
import math
import shutil
import socket
import subprocess
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_PORTS = (22, 830, 443)
SERVICE_NAMES = {
    22: "ssh",
    443: "https",
    830: "netconf-ssh",
}


def validate_ports(ports):
    """Return unique, valid TCP ports while preserving their input order."""
    normalized = []

    for value in ports:
        port = int(value)
        if not 1 <= port <= 65535:
            raise ValueError(f"invalid TCP port: {port}")
        if port not in normalized:
            normalized.append(port)

    if not normalized:
        raise ValueError("at least one TCP port is required")

    return tuple(normalized)


def resolve_target(target):
    """Resolve a hostname or address without changing network state."""
    try:
        answers = socket.getaddrinfo(
            target,
            None,
            family=socket.AF_UNSPEC,
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as exc:
        return [], str(exc)

    addresses = sorted({answer[4][0] for answer in answers})
    return addresses, None


def check_icmp(target, timeout):
    """Run one Linux ICMP echo check and return a structured result."""
    if not shutil.which("ping"):
        return {
            "status": "unavailable",
            "detail": "ping command not found",
        }

    wait_seconds = max(1, math.ceil(timeout))

    try:
        result = subprocess.run(
            ["ping", "-c", "1", "-W", str(wait_seconds), target],
            capture_output=True,
            text=True,
            timeout=timeout + 2,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "fail",
            "detail": "ping timed out",
        }
    except OSError as exc:
        return {
            "status": "error",
            "detail": str(exc),
        }

    if result.returncode == 0:
        return {
            "status": "pass",
            "detail": "ICMP reply received",
        }

    return {
        "status": "fail",
        "detail": "no ICMP reply",
    }


def check_tcp_port(target, port, timeout):
    """Attempt a TCP connection without authenticating or sending data."""
    try:
        with socket.create_connection((target, port), timeout=timeout):
            return {
                "port": port,
                "service": SERVICE_NAMES.get(port, "unknown"),
                "status": "open",
                "detail": "TCP connection established",
            }
    except (OSError, TimeoutError) as exc:
        return {
            "port": port,
            "service": SERVICE_NAMES.get(port, "unknown"),
            "status": "closed",
            "detail": str(exc),
        }


def check_target(target, ports=DEFAULT_PORTS, timeout=1.5, skip_icmp=False):
    """Check name resolution, ICMP, and selected TCP ports for one target."""
    addresses, resolution_error = resolve_target(target)

    if resolution_error:
        return {
            "target": target,
            "resolved_addresses": [],
            "resolution_error": resolution_error,
            "icmp": {
                "status": "error",
                "detail": "target could not be resolved",
            },
            "tcp": [
                {
                    "port": port,
                    "service": SERVICE_NAMES.get(port, "unknown"),
                    "status": "error",
                    "detail": "target could not be resolved",
                }
                for port in ports
            ],
            "reachable": False,
            "status": "fail",
        }

    if skip_icmp:
        icmp = {
            "status": "skipped",
            "detail": "ICMP check disabled by operator",
        }
    else:
        icmp = check_icmp(target, timeout)

    tcp = [check_tcp_port(target, port, timeout) for port in ports]
    reachable = (
        icmp["status"] == "pass"
        or any(item["status"] == "open" for item in tcp)
    )

    return {
        "target": target,
        "resolved_addresses": addresses,
        "resolution_error": None,
        "icmp": icmp,
        "tcp": tcp,
        "reachable": reachable,
        "status": "pass" if reachable else "fail",
    }


def check_targets(targets, ports=DEFAULT_PORTS, timeout=1.5, skip_icmp=False):
    """Run the reachability check for each explicit target."""
    checked_ports = validate_ports(ports)
    return [
        check_target(
            target,
            ports=checked_ports,
            timeout=timeout,
            skip_icmp=skip_icmp,
        )
        for target in targets
    ]


def build_report(results, ports=DEFAULT_PORTS):
    """Build a versioned report suitable for CLI, JSON, or later HTML output."""
    results = list(results)
    checked_ports = validate_ports(ports)
    passed = sum(1 for result in results if result["reachable"])

    return {
        "schema_version": "1.0",
        "check_type": "management_reachability",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ports": list(checked_ports),
        "summary": {
            "total": len(results),
            "passed": passed,
            "failed": len(results) - passed,
        },
        "targets": results,
    }


def write_json_report(path, report):
    """Write the report atomically and return the resolved output path."""
    output_path = Path(path).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(f".{output_path.name}.tmp")
    temporary_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(output_path)
    return output_path
