# Contributing to Skillx

Use English for contributions, including issue reports, documentation, commits,
and PR descriptions. Follow the [code of conduct](CODE_OF_CONDUCT.md).

## Development

Clone or fork the repository and use Git and Python 3.12. From the checkout,
run the same checks as CI.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --no-deps -r requirements.txt
.venv/bin/python scripts/validate.py
.venv/bin/python -m unittest discover -s tests -v
```

The repository validator checks core files, YAML, skill packages, and local
Markdown links. Tests exercise installer behavior in disposable Git projects.
When changing adapter paths, verify the current upstream behavior and update the
[compatibility guide](docs/compatibility.md) with the specific agent version and
what was observed.

## Propose and submit changes

Open a feature or skill proposal for a new capability, including a motivating
request and a verifiable outcome. Use the [authoring
guide](docs/contributing-skills.md) to scope a skill and provide activation
examples. Open a focused pull request against `main` and include the checks you
ran. Update the relevant docs when commands, behavior, or compatibility change.

Explain any new permissions, network calls, filesystem writes, and handling of
sensitive data. Use sanitized test inputs and logs. Submit vulnerabilities
through [private reporting](SECURITY.md).
