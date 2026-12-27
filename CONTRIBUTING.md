# Development

Install [Gitleaks v8](https://github.com/gitleaks/gitleaks) and enable the hook in
each clone. It scans staged changes with redacted output. CI scans Git history on
pushes and pull requests. Rotate any exposed credential immediately.

```bash
git config --local core.hooksPath .githooks
git hook run pre-commit
python -m pip install -e . pytest ruff
python -m pytest -q
ruff check nocompiler_cloud tests
```

The tests run offline with no API token. GitHub Actions also installs the package
and checks that it contains every example.

## Add an example

Create a directory under `nocompiler_cloud/examples/`. The directory name
becomes the CLI name. Include `original.s`, `candidate.s` and `example.json`.

```json
{
  "target": "riscv64",
  "description": "Replace multiplication by 8 with a left shift by three bits."
}
```

The client discovers these directories and generates the README and verification
command from the metadata. Run `nocompiler-cloud example NAME --output DIR` with
a new directory, then check that the printed command returns `proved`.
