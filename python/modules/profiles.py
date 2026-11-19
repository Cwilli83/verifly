"""Load and validate explicit Texalidate expected-state profiles."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from modules.reachability import validate_ports


PROFILE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
SUPPORTED_SUFFIXES = (".yml", ".yaml", ".json")


def load_profile(device, profile_dir):
    """Find one profile by name; reject ambiguous names and unsafe paths."""
    if not PROFILE_NAME.fullmatch(device) or device in {".", ".."}:
        raise ValueError("device must be a simple name (letters, digits, . _ -)")

    root = Path(profile_dir).expanduser()
    matches = [root / f"{device}{suffix}" for suffix in SUPPORTED_SUFFIXES]
    matches = [path for path in matches if path.is_file()]
    if not matches:
        raise ValueError(f"no profile for {device!r} in {root}")
    if len(matches) > 1:
        raise ValueError(f"multiple profiles for {device!r} in {root}")

    path = matches[0]
    try:
        content = path.read_text(encoding="utf-8")
        raw = json.loads(content) if path.suffix == ".json" else yaml.safe_load(content)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        raise ValueError(f"cannot read profile {path}: {exc}") from exc
    return normalize_profile(raw, device)


def normalize_profile(raw, device):
    if not isinstance(raw, dict):
        raise ValueError("profile must be a YAML/JSON object")
    if raw.get("name") != device:
        raise ValueError(f"profile name must be {device!r}")

    platform = raw.get("platform")
    if platform not in {"linux", "junos"}:
        raise ValueError("platform must be 'linux' or 'junos'")
    role = raw.get("role")
    if not isinstance(role, str) or not role.strip():
        raise ValueError("role must be a non-empty string")

    checks = raw.get("checks")
    if not isinstance(checks, dict) or not checks:
        raise ValueError("checks must enable at least one check")
    allowed = {"reachability", "interface", "ipv4", "gateway"}
    if set(checks) - allowed or any(type(v) is not bool for v in checks.values()):
        raise ValueError("checks must contain only boolean reachability/interface/ipv4/gateway values")
    enabled = {key: checks.get(key, False) for key in ("reachability", "interface", "ipv4", "gateway")}
    if not any(enabled.values()):
        raise ValueError("at least one check must be enabled")
    if platform != "linux" and any(enabled[key] for key in ("interface", "ipv4", "gateway")):
        raise ValueError("local interface/ipv4/gateway checks require platform: linux")

    management = raw.get("management", {})
    if not isinstance(management, dict):
        raise ValueError("management must be an object")
    for key in ("interface", "ipv4", "gateway"):
        if enabled[key] and (not isinstance(management.get(key), str) or not management[key].strip()):
            raise ValueError(f"management.{key} is required when {key} is enabled")
    if (enabled["ipv4"] or enabled["gateway"]) and not management.get("interface"):
        raise ValueError("management.interface is required for local IP or gateway checks")

    target = raw.get("target")
    if enabled["reachability"] and (not isinstance(target, str) or not target.strip()):
        raise ValueError("target is required when reachability is enabled")
    services = management.get("expected_services", {})
    if not isinstance(services, dict):
        raise ValueError("management.expected_services must map TCP ports to open/closed")
    normalized_services = {}
    for port, expected in services.items():
        try:
            checked_port = validate_ports([port])[0]
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid expected service port: {port!r}") from exc
        if expected not in {"open", "closed"}:
            raise ValueError(f"expected service TCP/{checked_port} must be open or closed")
        normalized_services[checked_port] = expected
    if normalized_services and not enabled["reachability"]:
        raise ValueError("expected_services requires the reachability check")

    return {
        "name": device,
        "platform": platform,
        "role": role.strip(),
        "target": target.strip() if isinstance(target, str) else None,
        "checks": enabled,
        "management": {
            "interface": management.get("interface"),
            "ipv4": management.get("ipv4"),
            "gateway": management.get("gateway"),
            "expected_services": normalized_services,
        },
    }
