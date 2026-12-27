"""Cloud verification client. Only API requests carry the bearer token."""

import argparse
import base64
import hashlib
import json
import os
import sys
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import samples


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, method="GET", data=None, headers=None):
    if urlsplit(url).scheme != "https":
        raise ValueError("HTTPS required")
    req = Request(url, data, headers or {}, method=method)
    with build_opener(NoRedirect).open(req, timeout=60) as response:
        return response.read()


def api(path, body=None, method="GET"):
    endpoint = os.environ["NOCOMPILER_API_URL"].rstrip("/")
    headers = {"Authorization": "Bearer " + os.environ["NOCOMPILER_API_TOKEN"]}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        method = "POST"
        data = json.dumps(body).encode()
    return json.loads(request(endpoint + "/v1/" + path, method, data, headers))


def upload(path):
    with path.open("rb") as stream:
        data = stream.read(16 * 1024**2 + 1)
    if not 0 < len(data) <= 16 * 1024**2:
        raise ValueError("Input must be 1 byte to 16 MiB")
    digest = base64.b64encode(hashlib.sha256(data).digest()).decode()
    item = api(
        "artifacts", {"suffix": path.suffix, "size": len(data), "sha256": digest}
    )
    request(
        item["url"],
        "PUT",
        data,
        {"x-amz-checksum-sha256": digest, "If-None-Match": "*"},
    )
    return item["id"]


def run():
    parser = argparse.ArgumentParser(prog="nocompiler-cloud")
    commands = parser.add_subparsers(required=True, dest="command")
    example = commands.add_parser("example", help="List or generate offline examples")
    example.add_argument("name", nargs="?", help="Omit to list available examples")
    example.add_argument(
        "--output", type=Path, help="New directory (defaults to example name)"
    )
    prove = (
        commands.add_parser("equiv").add_subparsers(required=True).add_parser("prove")
    )
    prove.add_argument("original", type=Path)
    prove.add_argument("candidate", type=Path)
    prove.add_argument("--function")
    prove.add_argument("--target", choices=["riscv64", "aarch64", "thumb"])
    prove.add_argument("--timeout", type=int, default=1800)
    prove.add_argument("--keep", type=Path)
    prove.add_argument("--no-wait", action="store_true")
    for action in ["status", "cancel", "download"]:
        cmd = commands.add_parser(action)
        cmd.add_argument("id", type=uuid.UUID)
        if action == "download":
            cmd.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "example":
        if args.output and not args.name:
            example.error("--output requires an example name")
        examples = samples.catalog()
        if args.name is None:
            samples.list_examples(examples)
            return 0
        if args.name not in examples:
            example.error(f"Unknown example. Choose from {', '.join(examples)}")
        try:
            samples.generate(examples[args.name], args.output)
        except FileExistsError:
            example.error(
                f"{args.output or args.name} already exists. Choose another --output directory."
            )
        except OSError as exc:
            example.error(str(exc))
        return 0
    if args.command == "equiv":
        job = api(
            "jobs",
            {
                "operation": "equiv.prove",
                "original": upload(args.original),
                "candidate": upload(args.candidate),
                "target": args.target,
                "function": args.function,
                "timeout": args.timeout,
            },
        )
        path = "jobs/" + job["id"]
        print("Job", job["id"], file=sys.stderr)
        if not args.no_wait:
            while job["state"] in ("submitted", "running"):
                time.sleep(5)
                job = api(path)
            if job["state"] != "completed":
                print(json.dumps(job), file=sys.stderr)
                return 6
            if args.keep:
                download(path, args.keep)
            print(json.dumps(job["report"]))
            return job["exit_code"]
    else:
        path = "jobs/" + str(args.id)
        if args.command == "download":
            download(path, args.output)
            return 0
        job = api(path, method="DELETE" if args.command == "cancel" else "GET")
    print(json.dumps(job))
    return 0


def download(path, output):
    url = api(path + "/artifacts")["url"]
    data = request(url)
    with output.open("xb") as stream:
        stream.write(data)


def main():
    try:
        return run()
    except HTTPError as exc:
        print(f"HTTP {exc.code} {exc.reason}", file=sys.stderr)
    except KeyError as exc:
        print("Missing configuration or field", exc, file=sys.stderr)
    except (OSError, ValueError) as exc:
        print("Request failed:", type(exc).__name__, file=sys.stderr)
    return 6


if __name__ == "__main__":
    sys.exit(main())
