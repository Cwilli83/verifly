#!/usr/bin/env python3

import socket
import subprocess
from rich.console import Console
from rich.table import Table

console = Console()


def run(command):
    return subprocess.run(
        command,
        capture_output=True,
        text=True
    )


def get_gateway():
    result = run(["ip", "route", "show", "default"])
    parts = result.stdout.split()

    if "via" in parts:
        return parts[parts.index("via") + 1]

    return None


def ping_test(target):
    result = run(["ping", "-c", "2", "-W", "2", target])
    return result.returncode == 0


def dns_test():
    try:
        socket.gethostbyname("openai.com")
        return True
    except socket.gaierror:
        return False


def status(value):
    if value:
        return "[green]PASS[/green]"
    return "[red]FAIL[/red]"


def main():
    """Run the standalone diagnostic table. Not used by controller.py."""
    gateway = get_gateway()

    gateway_ok = ping_test(gateway) if gateway else False
    internet_ok = ping_test("1.1.1.1")
    dns_ok = dns_test()

    table = Table(title="Network Diagnostic Report")

    table.add_column("Test")
    table.add_column("Target")
    table.add_column("Result")

    table.add_row(
        "Default Gateway",
        gateway or "Unknown",
        status(gateway_ok)
    )

    table.add_row(
        "Internet",
        "1.1.1.1",
        status(internet_ok)
    )

    table.add_row(
        "DNS",
        "openai.com",
        status(dns_ok)
    )

    console.print(table)


if __name__ == "__main__":
    main()
