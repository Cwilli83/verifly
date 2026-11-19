"""Read-only checks of the local Linux controller's interface and route."""

from __future__ import annotations

import ipaddress
import subprocess


def _run(command):
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as exc:
        raise RuntimeError(f"cannot run {command[0]}: {exc}") from exc
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(command)} failed: {result.stderr.strip()}")
    return result.stdout


def collect_local_state(interface):
    """Collect the named interface and default routes without making changes."""
    addresses = _run(["ip", "-br", "-4", "addr", "show", "dev", interface])
    routes = _run(["ip", "-4", "route", "show", "default"])
    line = next((line for line in addresses.splitlines() if line.split() and line.split()[0] == interface), "")
    parts = line.split()
    state = parts[1] if len(parts) > 1 else "NOT FOUND"
    ipv4 = []
    for part in parts[2:]:
        try:
            address = ipaddress.ip_interface(part)
        except ValueError:
            continue
        if address.version == 4:
            ipv4.append(str(address))

    gateways = []
    for route in routes.splitlines():
        tokens = route.split()
        if len(tokens) < 5 or tokens[0] != "default" or "via" not in tokens or "dev" not in tokens:
            continue
        if tokens[tokens.index("dev") + 1] == interface:
            gateways.append(tokens[tokens.index("via") + 1])
    return {"interface": interface, "state": state, "ipv4": ipv4, "gateways": gateways}


def validate_local(profile):
    checks = profile["checks"]
    expected = profile["management"]
    state = collect_local_state(expected["interface"])
    results = []
    if checks["interface"]:
        results.append({"name": "interface", "expected": f"{expected['interface']} UP", "actual": state["state"], "status": "pass" if state["state"] == "UP" else "fail"})
    if checks["ipv4"]:
        results.append({"name": "ipv4", "expected": expected["ipv4"], "actual": ", ".join(state["ipv4"]) or "not found", "status": "pass" if expected["ipv4"] in state["ipv4"] else "fail"})
    if checks["gateway"]:
        results.append({"name": "gateway", "expected": expected["gateway"], "actual": ", ".join(state["gateways"]) or "not found", "status": "pass" if expected["gateway"] in state["gateways"] else "fail"})
    return results
