#!/usr/bin/env python3

import ipaddress
import subprocess


def run(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )
    return result.stdout.strip()


def get_active_interface():
    route = run(["ip", "route", "get", "1.1.1.1"])
    parts = route.split()

    if "dev" in parts:
        return parts[parts.index("dev") + 1]

    return None


def get_interface_network(interface):
    output = run([
        "ip",
        "-o",
        "-4",
        "addr",
        "show",
        "dev",
        interface
    ])

    for line in output.splitlines():
        parts = line.split()

        if "inet" in parts:
            cidr = parts[parts.index("inet") + 1]
            interface_ip = ipaddress.ip_interface(cidr)

            if interface_ip.ip.is_link_local:
                continue

            return str(interface_ip.network)

    return None


def main():
    """Run the legacy local subnet discovery only when explicitly invoked."""
    interface = get_active_interface()
    if not interface:
        print("Unable to determine active network interface.")
        return 1

    network = get_interface_network(interface)
    if not network:
        print("Unable to determine a usable IPv4 network.")
        return 1

    net = ipaddress.ip_network(network)
    if net.is_link_local:
        print(f"Refusing to scan link-local network: {network}")
        return 1
    if net.num_addresses > 4096:
        print(f"Refusing to scan unusually large network: {network}")
        return 1

    print(f"Default interface: {interface}")
    print(f"Local network: {network}")
    print("\nDiscovering live hosts...\n")
    return subprocess.run(["nmap", "-sn", network], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
