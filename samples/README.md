# Sample data

These files let you run TeXaliDate without a lab device. Nothing in this
folder talks to a target other than `127.0.0.1`.

## Loopback demo profile

`profiles/loopback-demo.yml` expects TCP port `18080` to be open on
`127.0.0.1`. Start a local listener, then run the commands from `python/`:

```bash
python -c "import socket, signal; s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('127.0.0.1', 18080)); s.listen(1); signal.pause()"
```

```bash
cd python
python controller.py reachability 127.0.0.1 --skip-icmp --ports 18080 --timeout 1 --json ../samples/reports/reachability.json
python controller.py discover 127.0.0.1 --skip-icmp --ports 18080 --timeout 1 --json ../samples/reports/discovery.json
python controller.py validate loopback-demo --skip-icmp --timeout 1 --profile-dir ../samples/profiles --json ../samples/reports/validation.json
```

`--skip-icmp` avoids an ICMP echo. Reachability is then decided by the TCP
check alone (a target counts as reachable if ICMP passes or any selected
TCP port is open).

The JSON files in `reports/` were produced by those commands against a
local listener. `generated_at` timestamps are examples.

## Junos terse sample

`junos/show-interfaces-terse.sample.txt` is **sample input** for a parser
that is not in this repository yet. It is a sanitized `show interfaces
terse` fixture whose Admin/Link states match a known lab outcome
(ge-0/0/0 up/up PASS, ge-0/0/1 up/down FAIL, st0.1 up/up PASS). The
current CLI cannot parse or score this file.
