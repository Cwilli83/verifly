# Contributing

Verifly accepts changes that stay read-only: connect-only checks, expected-state profiles, and reports. Run the CLI only against systems you are authorized to test.

## Local setup

Verifly requires Python 3.10 or newer. From a clone of the repository:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

`requirements-dev.txt` installs the same runtime dependencies as `python/requirements.txt` (`rich` and `PyYAML`). Tests use the standard-library `unittest` runner. The CLI is not installed as a package. Run it from `python/` so `import modules...` keeps working.

Linux interface, route, and ICMP checks expect `ip` and `ping` on the machine where you run the command.

## Tests

With the virtualenv activated:

```bash
cd python
python -m unittest discover -s tests -v
```

The suite has 12 tests. The only live network check is a TCP connect to `127.0.0.1` on an ephemeral port the test binds itself. ICMP is mocked. The tests do not ping the network.

GitHub Actions (`.github/workflows/tests.yml`) runs that command on `ubuntu-latest` for Python 3.10, 3.11, 3.12, and 3.13.

## Sanitized configuration

Profiles, samples, tests, and issue reports use documentation addresses from [RFC 5737](https://datatracker.ietf.org/doc/html/rfc5737):

- `192.0.2.0/24` (`TEST-NET-1`)
- `198.51.100.0/24` (`TEST-NET-2`)
- `203.0.113.0/24` (`TEST-NET-3`)

`127.0.0.1` is the loopback demo target in `samples/`.

Do not commit or paste:

- credentials, tokens, usernames, community strings, keys, or passwords
- real device configurations
- hostnames or addresses from a production or lab network

`expected/controller01.yml` and `expected/srx-lab.yml.example` are examples. Copy an example and edit it locally. Keep that copy out of the pull request unless every address is still an RFC 5737 address or `127.0.0.1`.

## Pull requests

1. Branch from `main`.
2. Keep the change focused, and match the style of the surrounding code.
3. Run the 12-test suite and say so in the pull request.
4. Update `README.md` and `CHANGELOG.md` when a user-facing command, flag, report field, or exit code changes.
5. Open the pull request against `main`. Describe what changed and how you tested it.

Document only behavior that is in the tree. Planned work stays in the README Roadmap until a pull request implements it.
