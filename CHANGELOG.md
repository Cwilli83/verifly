# Changelog

All notable changes to Verifly are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-21

First public release. The supported interface is the read-only CLI in `python/controller.py`, run from the `python/` directory. It is not installed as a package.

`python/modules/discovery.py`, `python/modules/diagnostics.py`, and `python/collectors/linux.py` are in the repository and are not called by that CLI. `samples/junos/show-interfaces-terse.sample.txt` is sample text; the CLI does not read it.

### Added

- Commands `status`, `interfaces`, `routes`, `neighbors`, `reachability`, `discover`, and `validate`. Running `controller.py` with no subcommand is the same as `status`.
- `status` prints the hostname, operating system, Python version, and whether `git`, `ansible`, `docker`, `nmap`, `tshark`, `tcpdump`, and `iperf3` are on `PATH`. `interfaces`, `routes`, and `neighbors` print `ip` output. These four commands always exit `0`.
- Connect-only reachability checks for targets named on the command line. Each check resolves the target, sends one optional ICMP echo (`ping -c 1`), and opens a TCP connection on each selected port. Default ports are SSH `22`, NETCONF-over-SSH `830`, and HTTPS `443`.
- Flags `--ports`, `--timeout` (default `1.5` seconds), `--skip-icmp`, and `--json`. A target counts as reachable when ICMP passes or at least one selected TCP port is open.
- `discover`, which runs the same checks as `reachability` and writes a device record (`schema_version` `1.0`, `check_type` `explicit_target_discovery`). Each record keeps the requested target, resolved addresses, ICMP result, and observed TCP services. Platform and role stay unidentified.
- Named expected-state profiles in `.yml`, `.yaml`, or `.json`, loaded from `expected/` or `--profile-dir`. The file name must match the profile `name`, and exactly one file may exist for that name. Supported `platform` values are `linux` and `junos`.
- `validate` comparisons: host reachability, each expected TCP service (`open` or `closed`), and, for `platform: linux` only, local interface state (`UP`), IPv4 address, and default gateway collected with `ip` on the machine running the command.
- Rich tables for `status`, `reachability`, `discover`, and `validate`, and an atomic JSON report writer used by `--json`. Reachability, discovery, and validation reports use `schema_version` `1.0`.
- Exit codes for `reachability` and `discover`: `0` when every target is reachable, `1` when any target is unreachable. Exit codes for `validate`: `0` when every enabled check passes, `1` when any check fails or returns an error.
- Example profiles and loopback sample reports: `expected/controller01.yml` (documentation address `192.0.2.50/24`), `expected/srx-lab.yml.example` (`192.0.2.10`), `samples/profiles/loopback-demo.yml` (`127.0.0.1` port `18080`), and the JSON files in `samples/reports/`.
- Project metadata in `pyproject.toml`: name `verifly`, version `0.1.0`, Python `>=3.10`, MIT license, and runtime dependencies `rich` and `PyYAML`.
- Twelve `unittest` cases under `python/tests/` and GitHub Actions (`.github/workflows/tests.yml`) on `ubuntu-latest` for Python 3.10, 3.11, 3.12, and 3.13. The only live network check in the suite is a TCP connect to `127.0.0.1` on an ephemeral port the test binds. ICMP is mocked.

### Security

- `reachability`, `discover`, and `validate` check only targets named on the command line or in a profile. They do not scan a subnet, authenticate, send an application payload, or change device configuration.
- A Junos profile verifies reachability and TCP management services only. It does not log in or collect configuration.
- Linux interface, IPv4, and gateway checks run on the invoking host. They do not connect to a remote Linux host.
- `python/modules/discovery.py`, when run directly, may run `nmap -sn` on the local IPv4 network. It refuses link-local networks and prefixes with more than 4096 addresses. That script is not the `discover` command.
- `python/modules/diagnostics.py`, when run directly, pings the default gateway and `1.1.1.1` and resolves `openai.com`. Importing the module does not start those checks.

[0.1.0]: https://github.com/Cwilli83/verifly/releases/tag/v0.1.0
