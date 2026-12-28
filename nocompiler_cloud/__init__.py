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

from . import artifacts, samples
from . import commands as verification


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, method="GET", data=None, headers=None):
    if urlsplit(url).scheme != "https":
        raise ValueError("HTTPS required")
    req = Request(url, data, headers or {}, method=method)
    with build_opener(NoRedirect).open(req, timeout=60) as response:
        data = response.read(40 * 1024**2 + 1)
        if len(data) > 40 * 1024**2:
            raise ValueError("Download too large")
        return data


def api(path, body=None, method="GET"):
    endpoint = os.environ.get(
        "NOCOMPILER_API_URL", "https://api.nocompiler.dev"
    ).rstrip("/")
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
    parser.allow_abbrev = False
    parser.add_argument(
        "--kernel-only",
        action="store_true",
        help="Use kernel reduction for proofs (default: native)",
    )
    verification.register(commands)
    for action in ["status", "cancel", "download"]:
        cmd = commands.add_parser(action)
        cmd.add_argument("id", type=uuid.UUID)
        if action == "download":
            cmd.add_argument("output", type=Path)
    session = commands.add_parser(
        "session", help="Prepare or inspect your remote verification session"
    )
    actions = session.add_subparsers(required=True, dest="action")
    warmup = actions.add_parser("warmup", help="Prepare the session asynchronously")
    warmup.add_argument(
        "--wait", action="store_true", help="Wait for readiness for up to one hour"
    )
    actions.add_parser(
        "status", help="Read the last known session state without starting it"
    )
    args = parser.parse_args()
    if args.command == "session":
        if args.action == "status":
            print(json.dumps(api("session")))
            return 0
        result = api("session/warmup", {})
        if args.wait:
            deadline = time.monotonic() + 3600
            while (
                result["state"] in ("warming", "busy") and time.monotonic() < deadline
            ):
                time.sleep(5)
                result = api("session")
        print(json.dumps(result))
        if args.wait and result["state"] != "ready":
            return 6
        return 0 if result["state"] in ("warming", "busy", "ready") else 6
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
    if hasattr(args, "operation"):
        try:
            body, outputs = verification.prepare(args, upload)
        except ValueError as exc:
            parser.error(str(exc))
        job = api("jobs", body)
        path = "jobs/" + job["id"]
        print("Job", job["id"], file=sys.stderr)
        if not args.no_wait:
            while job["state"] in ("submitted", "running"):
                time.sleep(5)
                job = api(path)
            if job["state"] != "completed":
                print(json.dumps(job), file=sys.stderr)
                return 6
            if "stdout" in job:
                sys.stdout.write(job["stdout"])
                sys.stderr.write(job.get("stderr", ""))
            else:
                print(json.dumps(job["report"]))
            if outputs:
                artifacts.save(request(api(path + "/artifacts")["url"]), outputs)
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
