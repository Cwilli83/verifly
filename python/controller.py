#!/usr/bin/env python3

import argparse
import platform
import socket
import subprocess
import shutil
from pathlib import Path

from rich.console import Console
from rich.table import Table

from modules.device_records import build_discovery_report
from modules.reachability import (
    DEFAULT_PORTS,
    build_report,
    check_targets,
    validate_ports,
    write_json_report,
)
from modules.profiles import load_profile
from modules.validation import validate_profile

console = Console()


def run_command(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )
    return result.stdout.strip()


def show_status():
    table = Table(title="Network Engineering Control Station")
    table.add_column("Component")
    table.add_column("Status")

    table.add_row("Controller", socket.gethostname())
    table.add_row("Operating System", platform.system())
    table.add_row("Python", platform.python_version())

    tools = {
        "Git": "git",
        "Ansible": "ansible",
        "Docker": "docker",
        "Nmap": "nmap",
        "TShark": "tshark",
        "tcpdump": "tcpdump",
        "iperf3": "iperf3"
    }

    for name, command in tools.items():
        status = "READY" if shutil.which(command) else "NOT FOUND"
        table.add_row(name, status)

    console.print(table)


def show_interfaces():
    console.print(run_command(["ip", "-br", "addr"]))


def show_routes():
    console.print(run_command(["ip", "route"]))


def show_neighbors():
    console.print(run_command(["ip", "neigh"]))


def _styled_status(value):
    styles = {
        "pass": "[green]PASS[/green]",
        "fail": "[red]FAIL[/red]",
        "open": "[green]OPEN[/green]",
        "closed": "[red]CLOSED[/red]",
        "skipped": "[yellow]SKIP[/yellow]",
        "unavailable": "[yellow]N/A[/yellow]",
        "error": "[red]ERROR[/red]",
    }
    return styles.get(value, value.upper())


def show_reachability(report, ports):
    table = Table(title="Verifly Management Reachability")
    table.add_column("Target")
    table.add_column("Resolved Address")
    table.add_column("ICMP")

    for port in ports:
        table.add_column(f"TCP/{port}")

    table.add_column("Overall")

    for result in report["targets"]:
        tcp_by_port = {
            item["port"]: item["status"]
            for item in result["tcp"]
        }
        addresses = ", ".join(result["resolved_addresses"]) or "Unresolved"
        row = [
            result["target"],
            addresses,
            _styled_status(result["icmp"]["status"]),
        ]
        row.extend(_styled_status(tcp_by_port[port]) for port in ports)
        row.append(_styled_status(result["status"]))
        table.add_row(*row)

    console.print(table)

    summary = report["summary"]
    console.print(
        f"Checked {summary['total']} target(s): "
        f"[green]{summary['passed']} reachable[/green], "
        f"[red]{summary['failed']} unreachable[/red]"
    )


def show_validation(report):
    table = Table(title=f"Verifly Validation: {report['device']} ({report['role']})")
    table.add_column("Check")
    table.add_column("Expected")
    table.add_column("Actual")
    table.add_column("Result")
    for check in report["checks"]:
        table.add_row(
            check["name"],
            str(check["expected"]),
            str(check["actual"]),
            _styled_status(check["status"]),
        )
    console.print(table)
    summary = report["summary"]
    console.print(f"{summary['passed']}/{summary['total']} checks passed; {summary['failed']} failed")


def show_discovery(report):
    table = Table(title="Verifly Device Discovery")
    table.add_column("Target")
    table.add_column("Resolved Addresses")
    table.add_column("ICMP")
    table.add_column("TCP Services")
    table.add_column("Host")
    for device in report["devices"]:
        services = ", ".join(
            f"{item['port']}:{item['status'].upper()}"
            for item in device["management_services"]
        )
        table.add_row(
            device["device_id"],
            ", ".join(device["addresses"]) or "Unresolved",
            _styled_status(device["icmp"]["status"]),
            services,
            _styled_status("pass" if device["reachable"] else "fail"),
        )
    console.print(table)
    summary = report["summary"]
    console.print(f"{summary['passed']}/{summary['total']} target(s) reachable")


def main():
    parser = argparse.ArgumentParser(
        prog="verifly",
        description="Verifly network discovery and validation controller"
    )

    parser.add_argument(
        "command",
        nargs="?",
        choices=[
            "status",
            "interfaces",
            "routes",
            "neighbors",
            "reachability",
            "discover",
            "validate",
        ]
    )
    parser.add_argument(
        "targets",
        nargs="*",
        help="Authorized hostnames or IP addresses for reachability checks",
    )
    parser.add_argument(
        "--ports",
        nargs="+",
        type=int,
        default=list(DEFAULT_PORTS),
        metavar="PORT",
        help="TCP management ports to check (default: 22 830 443)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=1.5,
        help="Timeout for each check in seconds (default: 1.5)",
    )
    parser.add_argument(
        "--skip-icmp",
        action="store_true",
        help="Skip ICMP ping and perform TCP checks only",
    )
    parser.add_argument(
        "--json",
        dest="json_path",
        help="Write a JSON report to this path",
    )
    parser.add_argument(
        "--profile-dir",
        default=str(Path(__file__).resolve().parent.parent / "expected"),
        help="Directory of named YAML/JSON expected-state profiles",
    )

    args = parser.parse_args()

    if args.command in [None, "status"]:
        show_status()
    elif args.command == "interfaces":
        show_interfaces()
    elif args.command == "routes":
        show_routes()
    elif args.command == "neighbors":
        show_neighbors()
    elif args.command in {"reachability", "discover"}:
        if not args.targets:
            parser.error(f"{args.command} requires at least one target")

        if args.timeout <= 0:
            parser.error("--timeout must be greater than zero")

        try:
            ports = validate_ports(args.ports)
        except ValueError as exc:
            parser.error(str(exc))

        results = check_targets(
            args.targets,
            ports=ports,
            timeout=args.timeout,
            skip_icmp=args.skip_icmp,
        )
        if args.command == "discover":
            report = build_discovery_report(results, ports=ports)
            show_discovery(report)
        else:
            report = build_report(results, ports=ports)
            show_reachability(report, ports)

        if args.json_path:
            report_path = write_json_report(args.json_path, report)
            console.print(f"JSON report: [cyan]{report_path}[/cyan]")

        return 0 if report["summary"]["failed"] == 0 else 1
    elif args.command == "validate":
        if len(args.targets) != 1:
            parser.error("validate requires exactly one device profile name")
        if args.timeout <= 0:
            parser.error("--timeout must be greater than zero")
        try:
            profile = load_profile(args.targets[0], args.profile_dir)
        except ValueError as exc:
            parser.error(str(exc))

        report = validate_profile(profile, timeout=args.timeout, skip_icmp=args.skip_icmp)
        show_validation(report)
        if args.json_path:
            report_path = write_json_report(args.json_path, report)
            console.print(f"JSON report: [cyan]{report_path}[/cyan]")
        return 0 if report["summary"]["failed"] == 0 else 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
