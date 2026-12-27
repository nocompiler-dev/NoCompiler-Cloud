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
2. Optionally run **Publish to PyPI** manually on `main` to check the distributions
   without publishing. Review the `distributions` artifact.
3. From the tested commit, create and push a new stable version tag. For example,
   for version `0.1.1` run `git tag -a v0.1.1 -m "NoCompiler Cloud v0.1.1"`
   followed by `git push origin v0.1.1`.

A matching `vX.Y.Z` tag triggers the build, wheel tests, GitHub Release and PyPI
upload in order. If the upload fails, fix the cause and rerun the failed jobs
on the same Actions run. Keep published tags unchanged.

The PyPI Trusted Publisher must match `nocompiler-dev/NoCompiler-Cloud`,
`publish.yml` and the `pypi` GitHub environment. Only the release job can write
repository contents. Only the publish job requests an OIDC token.
Restrict the environment to tags matching `v*` in repository settings.

## Refresh proof options

Run `tools/export-options.sh /path/to/NoCompiler` with Rust and a local clone
containing the worker revision. The script builds the Clap exporter in a temporary
source tree. Review and commit `nocompiler_cloud/options.json` with the CLI.
The exporter records the entire command tree, including hidden commands.
Set NOCOMPILER_REV=HEAD to compare another checkout. The compatibility workflow
compares against upstream main on pushes, pull requests and weekly.

Review new fields, file roles and limits in nocompiler_cloud/protocol.py.
The tests require the argument shapes to match every public verification command
except proof bind. Sync the reviewed protocol with the worker before release.
Rust is only needed to regenerate the schema.
