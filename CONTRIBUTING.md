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

## Release to PyPI

1. Update `project.version` in `pyproject.toml` and merge the change into `main`.
2. Run **Publish to PyPI** manually on `main` to build and test the distributions
   without publishing. Review the `distributions` artifact.
3. Publish a GitHub Release for that commit with the matching tag, such as
   `v0.1.0` for version `0.1.0`. Publishing a full release uploads the tested
   wheel and source distribution to PyPI. Prereleases skip the upload.

The PyPI Trusted Publisher must match `nocompiler-dev/NoCompiler-Cloud`,
`publish.yml` and the `pypi` GitHub environment. Only the publish job requests
an OIDC token. Restrict the environment to release tags matching `v*` in
repository settings.
