# Verifly

[![Tests](https://github.com/Cwilli83/verifly/actions/workflows/tests.yml/badge.svg)](https://github.com/Cwilli83/verifly/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/downloads/)
[![MIT License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![GitHub Release](https://img.shields.io/github/v/release/Cwilli83/verifly)](https://github.com/Cwilli83/verifly/releases/tag/v0.1.0)

## What is Verifly?

Verifly is a read-only Python CLI for network discovery and expected-state validation. Its workflow is **Discover → Identify → Validate → Report**.

You point it at management targets you are authorized to test, or at a named expected-state profile. It checks ICMP (optional) and TCP management ports, compares what it saw to the profile, and prints a table plus an optional JSON report. It does not log in, send application data, or change device configuration.

| Stage | What the CLI does today |
| --- | --- |
| **Discover** | `reachability` and `discover` resolve each target you name, send one optional ICMP echo, and open a TCP connection on each selected port. |
| **Identify** | A device record leaves platform and role empty. A trusted profile is what fills them in (`platform: linux` or `platform: junos`, plus a role). |
| **Validate** | `validate` loads one YAML or JSON baseline and compares observations to it: host reachability, each expected TCP service, and, on the Linux machine running the command, interface, IPv4, and gateway. |
| **Report** | The command prints a table. `--json` writes a versioned report (`schema_version` 1.0). `reachability`, `discover`, and `validate` exit `0` on pass and `1` on fail. |

## Why Verifly? (Purpose)

Verifly replaces ad-hoc manual pings, port checks, and eyeball verification during a maintenance window with three things you can keep and re-run:

- a YAML or JSON baseline in version control
- a structured JSON report of what was observed
- a deterministic exit code (`0` pass / `1` fail)

The baseline is the approved state. The report is the evidence. The exit code is the gate a person or a pipeline can trust.

## Use Cases

1. **Pre- and post-change verification.** Run `validate` against the same approved profile before a maintenance window and again after it. The profile can require host reachability, TCP management services that should be open or closed, and, when `platform` is `linux`, the local interface, IPv4 address, and default gateway on the machine where you run the command.
2. **Read-only reachability and management-plane audits.** `reachability` checks ICMP and opens a TCP connection to each target you list. Default ports are SSH (22), NETCONF-over-SSH (830), and HTTPS (443). `--ports` selects others. The check uses zero credentials and makes zero configuration changes.
3. **Pass/fail gates in a lab workflow or CI pipeline.** `--json` writes a structured report. `reachability`, `discover`, and `validate` exit `0` when every check passes and `1` when any target is unreachable or any validation check fails or returns an error. A script can fail the job on exit code `1`.
4. **Reusable device inventory records.** `discover` runs the same checks as `reachability` and writes a record a later validation profile can use: the requested target, resolved addresses, the ICMP result, and the observed TCP services. Platform and role stay unidentified until that profile supplies them.

![Verifly reachability and validation demo against 127.0.0.1](docs/demo.png)

## Safety

- `reachability`, `discover`, and `validate` only check targets you name on the command line or in a profile. They do not scan a subnet or pick targets for you.
- Checks are connect-only: one optional ICMP echo, then a TCP connect on each selected port. There is no authentication and no payload.
- Run them only against systems you are authorized to test.
- The `validate` Linux interface, IPv4, and gateway checks run on the machine where you invoke the command. They do not connect to a remote Linux host.
- A Junos profile currently verifies reachability and TCP management services only. It does not log in or collect configuration.

Two standalone scripts live under `python/modules/` and are **not** wired into `controller.py`:

- `discovery.py` (run directly) tries to find the local IPv4 network and may run `nmap -sn` on it, with limits that refuse link-local and unusually large prefixes. That is not the `controller.py discover` command.
- `diagnostics.py` (run directly) pings the default gateway and `1.1.1.1`, and resolves `openai.com`. Importing the module does not start those checks.

## Install

Verifly requires Python 3.10 or newer. Runtime dependencies are [rich](https://github.com/Textualize/rich) and [PyYAML](https://pyyaml.org/).

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r python/requirements.txt
```

`requirements-dev.txt` currently pulls in the same runtime dependencies; tests use the standard library `unittest` runner. `pyproject.toml` records the project name (`verifly`), version `0.1.0`, and those dependencies. The CLI is not installed as a package yet — run it from the `python/` directory so `import modules...` keeps working.

## Quickstart (no lab device)

The files under `samples/` target only `127.0.0.1`. Start a local listener, then run the CLI with `--skip-icmp`:

```bash
python -c "import socket, signal; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('127.0.0.1', 18080)); s.listen(1); signal.pause()"
```

In another terminal:

```bash
cd python
python controller.py reachability 127.0.0.1 --skip-icmp --ports 18080 --timeout 1 --json ../samples/reports/reachability.json
python controller.py discover 127.0.0.1 --skip-icmp --ports 18080 --timeout 1 --json ../samples/reports/discovery.json
python controller.py validate loopback-demo --skip-icmp --timeout 1 --profile-dir ../samples/profiles --json ../samples/reports/validation.json
```

Example JSON reports from that flow are already in `samples/reports/`. See `samples/README.md` for details.

## Usage

All commands below are run from `python/`.

### Local controller status

These print facts about the machine you are on (`hostname`, OS, tool availability, and `ip` output). They can show local hostnames and addresses.

```bash
python controller.py status
python controller.py interfaces
python controller.py routes
python controller.py neighbors
```

`python controller.py` with no subcommand is the same as `status`.

### Reachability

Check one or more explicit management targets with ICMP and TCP connects. Default ports are SSH (22), NETCONF-over-SSH (830), and HTTPS (443).

```bash
python controller.py reachability 192.0.2.1
python controller.py reachability \
  192.0.2.1 switch-lab.example \
  --ports 22 830 443 \
  --timeout 2 \
  --json ../reports/reachability.json
```

If ICMP is blocked, use TCP only:

```bash
python controller.py reachability 192.0.2.1 --skip-icmp
```

A target counts as reachable if ICMP passes **or** at least one selected TCP port is open.

### Discover

`discover` runs the same checks as `reachability`, then writes reusable device records. Platform and role stay unidentified until a trusted profile or collector supplies them.

```bash
python controller.py discover 192.0.2.1 switch-lab.example \
  --ports 22 830 443 \
  --json ../reports/discovery.json
```

Each `devices` entry contains the requested target, resolved addresses, ICMP result, and observed TCP services. For hostnames with multiple addresses, the port result applies to the requested hostname, not to each address individually.

### Validate

Load one named expected-state profile from `expected/` (or `--profile-dir`) and compare observed state to it. Profiles may be `.yml`, `.yaml`, or `.json`. The name you pass must match the `name` field, and exactly one file may exist for that name.

Validate the example Linux controller profile (edit `expected/controller01.yml` so the interface, address, and gateway match your approved baseline first):

```bash
python controller.py validate controller01 \
  --json ../reports/controller01-validation.json
```

For a Junos/SRX management check, copy `expected/srx-lab.yml.example` to `expected/srx-lab.yml`, set an authorized management target and the ports that should be open or closed, then run:

```bash
python controller.py validate srx-lab \
  --json ../reports/srx-lab-validation.json
```

JSON output distinguishes host reachability from each management-service result.

## Exit codes

| Command | `0` | `1` |
| --- | --- | --- |
| `reachability`, `discover` | Every target is reachable (ICMP pass or at least one selected TCP port open) | Any target is unreachable |
| `validate` | Every enabled check passed | Any check failed or returned an error |
| `status`, `interfaces`, `routes`, `neighbors` | Always | — |

This is what makes Verifly scriptable in CI or a lab workflow.

## Architecture

```mermaid
flowchart TD
  CLI["controller.py"] --> Status["status / interfaces / routes / neighbors"]
  CLI --> Reach["reachability"]
  CLI --> Disc["discover"]
  CLI --> Val["validate"]

  Status --> Local["local hostname, platform, and ip commands"]
  Reach --> RM["modules/reachability.py"]
  Disc --> RM
  Disc --> DR["modules/device_records.py"]
  Val --> P["modules/profiles.py"]
  Val --> V["modules/validation.py"]
  P --> Expected["expected/*.yml or .json"]
  V --> RM
  V --> DR
  V --> VL["modules/validate_linux.py"]
```

- `controller.py` is the front door. It uses `argparse` to turn commands into function calls and [rich](https://github.com/Textualize/rich) to print tables.
- `modules/reachability.py` resolves a target, optionally sends one ICMP echo, and opens TCP connections on the selected ports. It writes the versioned JSON report used by `--json`.
- `modules/device_records.py` turns those observations into a device record and does not guess the platform.
- `modules/profiles.py` loads and normalizes a named YAML or JSON expected-state profile.
- `modules/validation.py` compares observations to that profile, check by check.
- `modules/validate_linux.py` implements the local Linux interface, address, and gateway checks.

`python/collectors/linux.py` is a small helper that captures raw `ip` output. Nothing in the CLI calls it yet.

## Tests and CI

```bash
cd python
python -m unittest discover -s tests -v
```

The suite has 12 unit tests. The only live network check is a TCP connect to `127.0.0.1` on an ephemeral port the test binds itself. ICMP is mocked; the tests do not ping the network.

GitHub Actions (`.github/workflows/tests.yml`) runs that same suite on `ubuntu-latest` for Python 3.10, 3.11, 3.12, and 3.13.

## Roadmap

1. Add a read-only Junos interface-health parser and related collectors. `samples/junos/show-interfaces-terse.sample.txt` is **sample input** for that parser; it is not consumed by the current CLI.
2. Expand profile comparisons to interfaces, VLANs/trunks, LLDP/CDP, and NetBox.
3. Add HTML reporting and an approved read-only Mist snapshot collector.

## License

MIT. See [LICENSE](LICENSE). Copyright (c) 2026 Cody Williams.

Release history is in [CHANGELOG.md](CHANGELOG.md). Local setup, the test command, and pull-request expectations are in [CONTRIBUTING.md](CONTRIBUTING.md).
