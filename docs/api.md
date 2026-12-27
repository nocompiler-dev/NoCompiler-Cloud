# Verification API

Send `Authorization: Bearer <token>` to the HTTPS API. Use the signed S3 URLs
directly without forwarding the token. The CLI refuses redirects.

You can access only your own uploads and jobs. Treat signed URLs as secrets.
Each input can be up to 16 MiB. Job results are available for seven days.

| Method | Path | Response |
| --- | --- | --- |
| POST | `/v1/artifacts` | ID and a signed S3 PUT for one exact size and SHA-256 |
| POST | `/v1/jobs` | Asynchronous job ID |
| GET | `/v1/jobs/{id}` | State, input hashes, report and exit code when complete |
| GET | `/v1/jobs/{id}/artifacts` | Short-lived signed ZIP download |
| DELETE | `/v1/jobs/{id}` | Cancellation request |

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

The beta accepts assembly and ELF inputs for automatic proofs. Handwritten Lean,
user certificates and AI optimization are outside its scope.
