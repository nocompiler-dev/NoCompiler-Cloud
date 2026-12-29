# NoCompiler Cloud

English | [日本語](README.ja.md)

Run [NoCompiler](https://github.com/nocompiler-dev/NoCompiler) equivalence proofs
remotely with Lean 4. Cloud verification requires a beta invitation. [Request an invitation](https://docs.google.com/forms/d/e/1FAIpQLSftSrhXvY3lzZ2hYrx-p7Scq48PYGBibm9-HzCuOInuZdlbSQ/viewform?usp=dialog).
You don't need AWS credentials or a local Lean installation.

## 1. Install

With Python 3.10+, install the [client from PyPI](https://pypi.org/project/nocompiler-cloud/) and generate an offline example.

```bash
python -m pip install nocompiler-cloud
nocompiler-cloud example riscv64-toy
```

## 2. Quick start

Use `aarch64-toy` for AArch64 or run `nocompiler-cloud example` to list all examples.
To verify the RV64 example, replace `INVITATION_ONLY` with the token from your invitation.

```bash
export NOCOMPILER_API_TOKEN='INVITATION_ONLY'
cd riscv64-toy
nocompiler-cloud equiv prove original.s candidate.s --target riscv64 --keep proof.zip
```

To keep your token out of Bash history, use `read -rs -p 'API token ' NOCOMPILER_API_TOKEN && export NOCOMPILER_API_TOKEN` instead of the first line.

The CLI prints the JSON result and saves the report and available proof files
in `proof.zip`. Check `status` for the verdict and `scope` for what the proof covers.

The CLI uses `https://api.nocompiler.dev` by default. Set `NOCOMPILER_API_URL` only to use a different trusted API. Your token is sent to that endpoint.

## 3. Start preparation early

The first verification can take several minutes. After setting the token, run these commands while working on your candidate.

```bash
nocompiler-cloud session warmup
nocompiler-cloud session status
```

Warmup runs in the background and uses one job from your quota when started.
Submit verification normally, or use `session warmup --wait` to wait for readiness.

## 4. Documentation

[API and job management](docs/api.md) · [Contributing](CONTRIBUTING.md)
