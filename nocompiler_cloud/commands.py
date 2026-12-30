"""Build verification commands from the reviewed Clap snapshot."""

import argparse
import json
from importlib.resources import files
from pathlib import Path

from . import protocol as p


def register(commands):
    schema = json.loads(
        files(__package__).joinpath("options.json").read_text(encoding="utf8")
    )
    groups = {"": commands}
    for key, node in schema.items():
        op = key.replace(" ", ".")
        if not key or not any(x == op or x.startswith(op + ".") for x in p.SHAPES):
            continue
        parent, _, name = key.rpartition(" ")
        parser = groups[parent].add_parser(
            name,
            aliases=node.get("aliases", []),
            allow_abbrev=False,
            help=node.get("about", "").replace("%", "%%"),
        )
        parser.add_argument(
            "--kernel-only",
            action="store_true",
            default=argparse.SUPPRESS,
            help="Use kernel reduction for proofs (default: native)",
        )
        if op not in p.SHAPES:
            groups[key] = parser.add_subparsers(required=True)
            continue
        parser.set_defaults(operation=op)
        for arg in node["args"]:
            if arg.get("hidden"):
                continue
            field = arg["name"]
            opts = {k: arg[k] for k in ("metavar", "choices", "action") if k in arg}
            reason = p.restriction(op, field)
            opts["help"] = (
                "Unavailable on Cloud: " + reason if reason else arg.get("help", "")
            ).replace("%", "%%")
            opts["default"] = argparse.SUPPRESS
            if arg.get("positional"):
                keys = [field]
                if opts.pop("action", None) == "append":
                    opts["nargs"] = "+" if arg.get("required") else "*"
                elif not arg.get("required"):
                    opts["nargs"] = "?"
            else:
                keys = ["--" + k for k in [field, *arg.get("aliases", [])]]
                if "short" in arg:
                    keys.append("-" + arg["short"])
                opts.update(dest=field, required=arg.get("required", False))
                if arg.get("max", 1) > 1:
                    opts.update(action="extend", nargs="+")
                if arg.get("action") == "store_true":
                    opts.pop("metavar", None)
            parser.add_argument(*keys, **opts)
        if "lemmas" in p.fields(op):
            parser.add_argument(
                "--lean-file",
                dest="lean-file",
                action="append",
                default=argparse.SUPPRESS,
                metavar="FILE",
                help="Upload a .lean file referenced by basename in --lemmas (repeatable)",
            )
        if "timeout" not in p.fields(op):
            parser.add_argument("--timeout", dest="cloud_timeout", default="1800")
        if "keep" not in p.fields(op):
            parser.add_argument("--keep", dest="cloud_keep")
        parser.add_argument("--no-wait", action="store_true")


def prepare(args, upload):
    op = args.operation
    proof_mode = "kernel" if getattr(args, "kernel_only", False) else "native"
    raw = {k: vars(args)[k] for k in p.fields(op) if k in vars(args)}
    if "lean-file" in raw:
        if any("=" in Path(path).name for path in raw["lean-file"]):
            raise ValueError("Invalid Lean basename")
        raw["lean-file"] = [f"{Path(path).name}={path}" for path in raw["lean-file"]]
    timeout = int(raw.get("timeout", getattr(args, "cloud_timeout", 1800)))
    if not 60 <= timeout <= 3600:
        raise ValueError("Timeout must be 60 to 3600 seconds")
    outputs = {}
    if getattr(args, "cloud_keep", None):
        outputs["proof"] = Path(args.cloud_keep)
    for field, value in raw.items():
        name = p.output_name(op, field, raw)
        if name and not (field == "ledger" and value == "-"):
            outputs[name] = Path(value)
            raw[field] = True
    if op == "proof.export" and "output" not in raw and "proof" not in outputs:
        outputs["Generated"] = Path("Generated")
    destinations = [path.absolute() for path in outputs.values()]
    if "export.lean" in outputs and raw.get("certs"):
        dest = outputs["export.lean"].absolute()
        destinations.append(dest.with_name(dest.name + ".certs.lean"))
    for path in destinations:
        if not args.no_wait and (path.exists() or path.is_symlink()):
            raise ValueError(f"Output already exists: {path}")
        if destinations.count(path) > 1 or any(
            other in path.parents for other in destinations
        ):
            raise ValueError("Output paths overlap")
    p.validate(op, raw)
    inputs = {}

    def register_path(path):
        file = Path(path)
        if file.suffix not in p.SUFFIXES:
            raise ValueError(f"Unsupported input suffix: {file.suffix}")
        return inputs.setdefault(file, str(len(inputs)).zfill(36))

    def encode(resolve):
        wire = raw.copy()
        for name, value in raw.items():
            if p.is_input(op, name) and value is not True:
                if isinstance(value, list):
                    wire[name] = [p.map_files(op, name, v, resolve) for v in value]
                else:
                    wire[name] = p.map_files(op, name, value, resolve)
        return wire

    preview = encode(register_path)
    if not 1 <= len(inputs) <= 16:
        raise ValueError("Expected 1 to 16 input files")
    p.validate(op, preview)
    if (
        len(
            json.dumps(
                {
                    "operation": op,
                    "arguments": preview,
                    "timeout": timeout,
                    "proof_mode": proof_mode,
                }
            )
        )
        > 16384
    ):
        raise ValueError("Arguments exceed request size limit")
    total = 0
    for file in inputs:
        if not file.is_file() or not 0 < file.stat().st_size <= 16 * 1024**2:
            raise ValueError(f"Expected a file of 1 byte to 16 MiB: {file}")
        total += file.stat().st_size
    if total > 64 * 1024**2:
        raise ValueError("Inputs exceed 64 MiB")
    if "lemmas" in raw:
        names = p.lean_files(raw)

        def check_lemma(path):
            p.rewrite_lemmas(Path(path).read_bytes().decode(), {k: k for k in names})
            return path

        p.map_files(op, "lemmas", raw["lemmas"], check_lemma)
    ids = {file: upload(file) for file in inputs}
    wire = encode(lambda path: ids[Path(path)])
    body = {"operation": op, "timeout": timeout, "proof_mode": proof_mode}
    if (
        op == "equiv.prove"
        and wire.keys() <= {"orig", "cand", "target", "function", "timeout", "keep"}
        and all(wire[k] in ids.values() for k in ("orig", "cand"))
    ):
        body.update(
            original=wire["orig"],
            candidate=wire["cand"],
            target=wire.get("target"),
            function=wire.get("function"),
        )
    else:
        body.update(arguments=wire)
    return body, outputs
