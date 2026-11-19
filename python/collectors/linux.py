#!/usr/bin/env python3

import subprocess


def run(command):
    result = subprocess.run(
        command,
        capture_output=True,
        text=True
    )

    return result.stdout.strip()


def collect_linux_state():

    interfaces = run(["ip", "-br", "addr"])
    routes = run(["ip", "route"])

    return {
        "interfaces_raw": interfaces,
        "routes_raw": routes
    }
