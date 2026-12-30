# Verification API

Send `Authorization: Bearer <token>` to the HTTPS API. Use the signed S3 URLs
directly without forwarding the token. The CLI refuses redirects.

You can access only your own uploads and jobs. Treat signed URLs as secrets.
Each input can be up to 16 MiB. Job results are available for seven days.

| Method | Path | Response |
| --- | --- | --- |
| POST | `/v1/session/warmup` | Start or reuse preparation for the authenticated owner |
| GET | `/v1/session` | Last known session state |
| POST | `/v1/artifacts` | ID and a signed S3 PUT for one exact size and SHA-256 |
| POST | `/v1/jobs` | Asynchronous job ID |
| GET | `/v1/jobs/{id}` | State, input hashes, report and exit code when complete |
| GET | `/v1/jobs/{id}/artifacts` | Short-lived signed ZIP download |
| DELETE | `/v1/jobs/{id}` | Cancellation request |

## Prepare a session (0.2.2)

Send an empty JSON object `{}` to the warmup endpoint. A new request returns
HTTP 202 and `{"state":"warming"}`. Duplicate requests return HTTP 200 with
the current state. One warmup prepares the Lean modules used by RISC-V,
AArch64 and Thumb verification in the same session, then runs a small
native RISC-V proof to exercise the toolchain. It uses no local inputs and
reserves one job and 600 seconds of compute quota. Individual proofs may
still need to load additional modules or tools.
Your verification requests queue behind preparation in the same session.

`nocompiler-cloud session warmup` returns immediately. Use `--wait` to
poll for up to one hour. It exits with code 6 if readiness cannot be confirmed.
`nocompiler-cloud session status` reads the state without starting or extending
a session. Both commands output JSON.

| State | Meaning |
| --- | --- |
| unprepared | No recent completion recorded, or the session may have expired |
| warming | Preparation is queued or running |
| ready | The preparation check succeeded or a verification completed recently |
| busy | A verification is in progress |
| failed | Preparation failed. Run warmup again to retry. |

Readiness is an estimate. AgentCore can replace a session or reclaim cached
files. The idle timeout is two hours and maximum lifetime is eight hours.
A cold verification still prepares automatically if you skip warmup.

## Upload both files

For each file, send `suffix` (.s or .elf), `size` in bytes and `sha256` in base64.
Use the signed URL to PUT the original bytes within ten minutes. Set
`Content-Length` to the file size, `x-amz-checksum-sha256` to the same digest
and `If-None-Match` to `*`.

## Submit a job

Send both upload IDs to `POST /v1/jobs` within one hour.

```json
{
  "operation": "equiv.prove",
  "original": "original-upload-id",
  "candidate": "candidate-upload-id",
  "target": "aarch64",
  "function": "matmul",
  "timeout": 1800
}
```

The optional `target` is `riscv64`, `aarch64` or `thumb`. Omit it for automatic
detection. Use `function` to select the function to replace in the original ELF.
The optional `timeout` is in seconds, from 60 to 3,600 (default 1,800).
The service verifies the uploaded version of each file against its SHA-256.

## Manage a job from the CLI

Use `--no-wait` to get the job ID immediately.

```bash
nocompiler-cloud equiv prove original.elf candidate.s --function matmul --no-wait
nocompiler-cloud status JOB_ID
nocompiler-cloud download JOB_ID proof.zip
```

To stop a pending or running job, run `nocompiler-cloud cancel JOB_ID`.

By default the client prints the job ID on stderr, polls every five seconds and
returns the upstream JSON and exit code. A completed job may have an inconclusive
result or a tool error. Inspect the theorem, assumptions, mode, scope and axioms.
A checker verdict alone cannot establish a Lean theorem. The ZIP includes the report
and generated Lean, JSON and text files when available. Treat output as untrusted
data. Do not execute downloaded files automatically.

### Interpreting RV64 DAG proofs

For a typed RV64 function pair, the verifier may try a stronger theorem
first and fall back to partial equivalence if that attempt fails or runs
out of time. Both proofs can return `status=proved` and exit code 0.

- `proof=partial` establishes agreement of the specified observations if
  both executions finish under the reported assumptions. It does not
  establish termination or memory safety.
- `proof=total` with `safe=true` on this path also establishes termination
  and satisfaction of the function signatures under their preconditions.

If your workflow requires the second guarantee, reject weaker results.
Check the selected module and the actual preconditions. A generated
`DagSafe.lean` can be present even when only `Dag.lean` was accepted.

## Extended verification commands (0.2.0)

These commands need the updated service and client. The 0.1.0 client
uses the two-file request above. Versions through 0.2.0 use kernel-only proofs.

### Proof modes (0.2.1)

The updated CLI sends `proof_mode` on every job. Native is the default and
trusts Lean's compiler and runtime in addition to the kernel. Select
`--kernel-only` to restrict proofs to the standard axioms. Both modes keep
the independent hand-proof audit enabled. Check the reported mode and axioms.

For direct API requests, set top-level `proof_mode` to `native` or `kernel`.
When omitted, requests with `arguments` default to native. Legacy two-file
requests retain kernel-only verification for compatibility.

```bash
nocompiler-cloud equiv check original.s candidate.s --strategy path --outs a0
nocompiler-cloud equiv prove original.s candidate.s --cert proof.rel --lemmas rules.lem
nocompiler-cloud safe check typed.s --target riscv64
nocompiler-cloud proof export original.elf:matmul candidate.s -o obligation.lean
nocompiler-cloud proof check solution.lean --theorem My.proof --for original.elf:matmul --candidate candidate.s
```

| Group | Operations |
| --- | --- |
| equiv | check, prove |
| equiv cert | convert, explain, explore, infer, pack, queries, refute, relocate, replay |
| equiv object | inspect, patch |
| safe | check, prove |
| proof | export, check, inspect, replay |
| typed | annotate, image-proof, skeleton, verify-text |
| archive-check | compare archives and firmware |

Use command help for option names and aliases. The client uploads explicit input
paths, preserves selectors and maps generated files to new local paths. Files
referenced inside source code or plans are not uploaded automatically. Use a new
directory for `--keep` or a .zip path to retain the whole bundle. Use
`--no-wait` with `download` to retrieve the ZIP later. Generated Lean modules
from proof export go into a new Generated/ directory by default. Use -o to request a single file. The worker forwards the
CLI's stdout, stderr and exit code. The client prints the job ID on stderr.

### Lean files referenced by lemmas (0.2.5)

For a lemma containing `(proof lean ColorDivNormalized.lean colour_div)`, pass
both files explicitly. You can keep the files in different local directories.

```bash
nocompiler-cloud equiv prove original.s candidate.s --cert proof.cert \
  --lemmas colour.lem --lean-file lean/ColorDivNormalized.lean
```

Repeat `--lean-file` for each source. Use unique, case-sensitive basenames
in the lemma. Start with an ASCII letter, digit or underscore and use only
letters, digits, underscores, dots and hyphens before the `.lean` suffix.
The client checks references before uploading. It never follows paths in
the lemma to find files. The worker checks the references again and replaces
each registered basename with the generated filename in a separate copy.
Imports are not bundled automatically.

For direct API calls, set `arguments.lemmas` to the lemma upload ID and
`arguments["lean-file"]` to a list of `BASENAME.lean=UPLOAD_ID` strings.
Each attachment counts toward the job's file and byte limits. The worker
consumes this mapping without passing a new flag to the local verifier.

### Limits and trust

- The service excludes hidden commands and options, analyze, compile,
  and proof bind. Binding requires an independently trusted compiled proof directory.
- The image controls `--lean-dir` and `--module-root`. Preinstalled modules for
  `--certificate`, `--region-proof` and `--hand-witnesses`, verifier-owned
  `--expect` files and local replay directories for `--recheck` are unavailable.
  The positional certificate of proof replay is an uploaded file.
- `--contract` and `--annotations` require operator-approved digests. A mismatch
  or missing approval returns HTTP 403. Raw parenthesized Lean terms in `--pre`
  are disabled. Use certificate expressions.
- Check the theorem and assumptions. A successful standalone proof check can
  establish a theorem unrelated to your program. Use `--for` for program binding.
- Up to 16 files totaling 64 MiB per job, 16 MiB each. Accepted suffixes are
  .s, .elf, .so, .a, .o, .rel, .lem, .lean, .cert, .json, .jsonl, .ann, .txt,
  .toml and .bin. With client 0.2.4 and an updated service, use at most 128 values per repeated field and 2,048 characters
  per value. The JSON request limit is 16 KiB. The Lean memory limit is at most
  4G. Each output stream is limited to 1 MiB, the serialized result to 2 MiB
  and generated files to 32 MiB.

### Extended request

POST to `/v1/jobs` with a dotted operation, an integer timeout in seconds and
an arguments object. Use the Clap field names, including hyphens. Values are
strings, arrays for repeated fields and true for switches and output requests.
Use upload IDs in place of input filenames. Never send local output paths.

```json
{
  "operation": "equiv.prove",
  "timeout": 1800,
  "proof_mode": "native",
  "arguments": {
    "orig": "original-upload-id",
    "cand": "candidate-upload-id",
    "strategy": "path",
    "pre": ["a0 <u 8"],
    "keep": true
  }
}
```
