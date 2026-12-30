"""Reviewed Cloud argument contract. Vendored by both endpoints, never supplied by a job."""

import re

MAX_VALUES_PER_FIELD = 128
SUFFIXES = frozenset(
    [
        ".s",
        ".elf",
        ".so",
        ".a",
        ".o",
        ".rel",
        ".lem",
        ".lean",
        ".cert",
        ".json",
        ".jsonl",
        ".ann",
        ".txt",
        ".toml",
        ".bin",
    ]
)
# Clap argument snapshot. @ positional, ! required, + repeated, ? boolean.
SHAPES = {
    "archive-check": "!@baseline !@candidate !@firmware !@patched_firmware !@verdict write? exclude-start+ replay-proof? cert lemmas outs emit-binding",
    "equiv.cert.convert": "!to !@file target labels-left labels-right",
    "equiv.cert.explain": "!@file target",
    "equiv.cert.explore": "!@file target labels-left labels-right !elf !side block budget emit pack? cert-def cert-module exit-cert exit-labels-right exit-side exit-block",
    "equiv.cert.infer": "!left !right outs zone left-extra+ right-extra+ zone-auto? no-buffer-facts? left-typed right-typed runs seed json?",
    "equiv.cert.pack": "!@file out cert-def cert-module stats?",
    "equiv.cert.queries": "!@file def+ refute?",
    "equiv.cert.refute": "!@file",
    "equiv.cert.relocate": "!@file !side !by labels labels-out header out",
    "equiv.cert.replay": "elf plans range name entry cut+ fuel prune-constants? choose+ seed+ arithmetic? auto-witnesses? resolve-loads? hand-witnesses !out recheck? lean-dir timeout mem",
    "equiv.check": "!@orig object-offset object-size !@cand function scope property keep log infer cert mem timeout outs zone entry-zone pre+ sext range+ region+ lemmas goal-secs goal-rounds strategy no-sty? no-cap? target full-observations? approx contract fp-out+ approx-rel fp-in+ fp-near+ fp32? fp-trip fp-array+ fp-acc fp-lanes fp-unroll fp-aout fp-elem fp-trip-multiple approx-bound? in-place? certificate region-proof+ name module-root lean-dir overwrite? kernel-scans? place+ low-segment patched new-segment? stack-zone require-typed? annotations",
    "equiv.object.inspect": "!@input",
    "equiv.object.patch": "!@original !@candidate offset size !patched",
    "proof.check": "!@file !theorem for expect candidate module-root lean-dir timeout mem json?",
    "proof.export": "!@target @candidate function output namespace modules? keep in-place? certificate region-proof+ name module-root lean-dir overwrite? kernel-scans? place+ low-segment patched new-segment? stack-zone",
    "proof.inspect": "!@file !theorem lean-dir json?",
    "proof.replay": "!@certificate !@output emit-only? lean-dir timeout mem",
    "safe.check": "!@files+ target loops image export-lean certs? lean-dir export-rejected? ledger states? object export-json",
    "safe.prove": "!@files+ target loops image export-lean certs? lean-dir export-rejected? ledger states? object export-json out ledger-from mem timeout log-dir",
    "typed.annotate": "!@skeleton !@spec output",
    "typed.image-proof": "!@elf !start !end namespace output",
    "typed.skeleton": "!@object !function target output",
    "typed.verify-text": "!@file !@object function ann target json?",
}
SHAPES["equiv.prove"] = SHAPES["equiv.check"]

# Unavailable parameters remain visible in the schema for compatibility checks.
BLOCKED = {
    "lean-dir": "the worker owns the Lean project",
    "module-root": "the worker fixes the generated module root",
    "region-proof": "requires preinstalled audited Lean modules",
    "hand-witnesses": "requires preinstalled audited Lean modules",
    "expect": "approved specifications must come from the verifier",
    "recheck": "requires a previously saved local replay directory",
}
INPUTS = {
    "orig",
    "cand",
    "input",
    "original",
    "candidate",
    "file",
    "files",
    "for",
    "image",
    "object",
    "cert",
    "lemmas",
    "lean-file",
    "annotations",
    "contract",
    "elf",
    "labels",
    "labels-left",
    "labels-right",
    "exit-labels-right",
    "exit-cert",
    "left",
    "right",
    "left-typed",
    "right-typed",
    "plans",
    "ledger-from",
    "skeleton",
    "spec",
    "ann",
    "baseline",
    "firmware",
    "patched_firmware",
    "verdict",
}
OUTPUTS = {
    "keep": "proof",
    "log": "run.jsonl",
    "patched": "patched.so",
    "export-lean": "export.lean",
    "export-json": "export.json",
    "ledger": "ledger.json",
    "log-dir": "logs",
    "labels-out": "labels.json",
    "emit-binding": "binding.lean",
    "output": "output.lean",
    "out": "out",
}
CHOICES = {
    "scope": ("function", "region", "program", "deployment"),
    "property": ("equivalence", "refinement"),
    "infer": ("rust", "lean"),
    "side": ("L", "R"),
    "exit-side": ("L", "R"),
    "to": ("lean", "text"),
    "emit": ("values", "replay"),
    "loops": ("natural", "interval"),
}


def fields(op):
    if op not in SHAPES:
        raise ValueError("Unsupported Cloud operation")
    shape = {token.strip("!@+?"): token for token in SHAPES[op].split()}
    if "lemmas" in shape:
        shape["lean-file"] = "lean-file+"  # Cloud metadata, never a verifier flag.
    return shape


def restriction(op, name):
    if name == "certificate" and op != "proof.replay":
        return "requires an installed certificate module, use --cert for a file"
    return BLOCKED.get(name)


def is_input(op, name):
    return name in INPUTS or (op, name) in {
        ("proof.export", "target"),
        ("proof.replay", "certificate"),
    }


def output_name(op, name, args=None):
    if op == "archive-check" and name == "candidate" and args and args.get("write"):
        return "candidate.a"
    if op == "proof.replay" and name == "output":
        return "modules"
    if op == "equiv.cert.pack" and name == "out":
        return "packed.lean"
    if op == "equiv.object.patch" and name == "patched":
        return "patched.o"
    return OUTPUTS.get(name)


def map_files(op, name, value, resolve):
    """Rewrite only the path part of a file, selector, mapping or file list."""
    if name == "lean-file":
        alias, _, path = value.partition("=")
        return alias + "=" + str(resolve(path))
    if name == "annotations" and value.count(",") != 1:
        raise ValueError("--annotations needs two files")
    multiple = name in ("annotations", "cert", "lemmas") or (
        name in ("cand", "candidate") and op != "proof.check"
    )
    parts = value.split(",") if multiple else [value]
    result = []
    for part in parts:
        prefix = ""
        if name in ("cert", "lemmas") and "=" in part:
            key, part = part.split("=", 1)
            if not re.fullmatch(r"[A-Za-z0-9_.$:+-]+", key):
                raise ValueError("Invalid function mapping")
            prefix = key + "="
        path, colon, selector = part.partition(":")
        if colon and name == "lemmas":
            raise ValueError("Unexpected lemma selector")
        if colon and not re.fullmatch(r"[A-Za-z0-9_.$,:+-]{1,256}", selector):
            raise ValueError("Invalid input selector")
        if not path:
            raise ValueError("Empty file name")
        result.append(prefix + str(resolve(path)) + colon + selector)
    return ",".join(result)


def lean_files(args):
    files = {}
    for item in args.get("lean-file", []):
        alias, _, key = item.partition("=")
        if not key or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.lean", alias):
            raise ValueError("Expected a simple .lean filename")
        if alias in files:
            raise ValueError("Duplicate --lean-file basename")
        files[alias] = key
    if files and "lemmas" not in args:
        raise ValueError("--lean-file requires --lemmas")
    return files


def rewrite_lemmas(text, names):
    # Match rules.rs sexps: semicolon comments end at LF, atoms at whitespace
    # or parentheses. Never use an atom as a filesystem path.
    if re.search(r"[\x1c-\x1f]", text):
        raise ValueError("Invalid lemma whitespace")
    text = re.sub(r";[^\n]*", "", text)

    def replace(match):
        alias = match[2]
        if alias not in names:
            raise ValueError(
                "Unregistered Lean reference: pass --lean-file for each basename"
            )
        return match[1] + names[alias]

    return re.sub(r"(\(\s*proof\s+lean\s+)([^()\s]+)", replace, text)


def validate(op, args):
    shape = fields(op)
    if not isinstance(args, dict) or not args.keys() <= shape.keys():
        raise ValueError("Unknown arguments")
    for name, token in shape.items():
        if name not in args:
            if token.startswith("!"):
                raise ValueError(f"Missing {name}")
            continue
        reason = restriction(op, name)
        if reason:
            raise ValueError(f"--{name} is unavailable on Cloud: {reason}")
        value = args[name]
        if token.endswith("?") or output_name(op, name, args):
            if name == "ledger" and value == "-":
                continue
            if value is not True:
                raise ValueError(f"Expected an enabled switch or output for {name}")
            continue
        values = value if token.endswith("+") else [value]
        if not isinstance(values, list) or not 1 <= len(values) <= MAX_VALUES_PER_FIELD:
            raise ValueError(f"Expected 1 to {MAX_VALUES_PER_FIELD} values for {name}")
        for text in values:
            if (
                not isinstance(text, str)
                or not text.isprintable()
                or len(text) > 2048
                or (not text.strip() and name != "outs")
            ):
                raise ValueError(f"Invalid {name}")
            if name in CHOICES and text not in CHOICES[name]:
                raise ValueError(f"Invalid {name}")
            if name == "strategy" and not all(
                re.fullmatch(r"(?:[\w.$:]+=)?(?:auto|dag|path|bitvector|bv)", part)
                for part in text.split(",")
            ):
                raise ValueError("Invalid strategy")
            if name == "pre" and text.lstrip().startswith("("):
                raise ValueError("--pre accepts certificate expressions only")
            if name in (
                "name",
                "namespace",
                "theorem",
                "cert-def",
                "cert-module",
            ) and not re.fullmatch(
                r"[A-Za-z_][A-Za-z0-9_']*(?:\.[A-Za-z_][A-Za-z0-9_']*)*", text
            ):
                raise ValueError(f"Invalid {name}")
            if name == "function" and not re.fullmatch(
                r"[A-Za-z0-9_.$][A-Za-z0-9_.$:,=+-]*", text
            ):
                raise ValueError("Invalid function")
            if name == "mem" and not re.fullmatch(
                r"[1-4][Gg]|(?:[1-9][0-9]{0,2}|[123][0-9]{3}|40[0-8][0-9]|409[0-6])[Mm]",
                text,
            ):
                raise ValueError("Use a positive memory limit up to 4G")
            if name == "timeout" and not (text.isdecimal() and 60 <= int(text) <= 3600):
                raise ValueError("Timeout must be 60 to 3600 seconds")
            if not is_input(op, name) and (
                "/" in text
                and name not in ("pre", "seed", "approx", "approx-rel")
                and not name.startswith("fp-")
                or "\\" in text
            ):
                raise ValueError(f"Unexpected path for {name}")
    lean_files(args)
    if (
        "target" in args
        and op != "proof.export"
        and args["target"]
        not in (
            "riscv64",
            "aarch64",
            "thumb",
            "armv7em",
            "thumbv7em",
            "armv7m",
            "cortex-m",
        )
    ):
        raise ValueError("Invalid target")
    if op in ("equiv.check", "equiv.prove"):
        if any(k.startswith(("fp", "approx-")) for k in args) and not (
            {"approx", "contract"} & args.keys()
        ):
            raise ValueError("FP options require --approx or --contract")
        if "approx" in args and (
            args.get("target") not in (None, "aarch64")
            or args.keys() & {"pre", "region"}
        ):
            raise ValueError("Incompatible --approx options")
        if "full-observations" in args and (
            args.get("target") not in (None, "aarch64")
            or args.keys()
            & {
                "outs",
                "pre",
                "region",
                "approx",
                "infer",
                "zone",
                "entry-zone",
                "no-sty",
            }
            or args.get("strategy", "auto") not in ("auto", "path")
        ):
            raise ValueError("Incompatible exact proof options")
    if op == "proof.check" and "candidate" in args and "for" not in args:
        raise ValueError("--for and --candidate must be used together")


def invocation(
    op, arguments, resolve, output, *, proof_mode="native", resolve_lemma=None
):
    """Both the API and worker reconstruct argv from trusted field names."""
    validate(op, arguments)
    args = arguments.copy()
    shape = fields(op)
    argv = ["nocompiler", *op.split(".")]
    if proof_mode == "kernel":
        argv.append("--kernel-only")
    elif proof_mode != "native":
        raise ValueError("Invalid proof mode")
    if "mem" in shape:
        args.setdefault("mem", "4G")
    if "timeout" in shape:
        args.setdefault("timeout", "1800")
    if op == "equiv.prove":
        args.setdefault("keep", True)
    for name, token in shape.items():
        if name not in args:
            continue
        if token.endswith("?"):
            argv.append("--" + name)
            continue
        for value in args[name] if token.endswith("+") else [args[name]]:
            if name == "lean-file":
                resolve(value.partition("=")[2])
                continue
            if name == "lemmas" and resolve_lemma:
                value = map_files(op, name, value, resolve_lemma)
            elif output_name(op, name, args) and value is True:
                value = str(output(output_name(op, name, args)))
            elif is_input(op, name):
                value = map_files(op, name, value, resolve)
            argv.append(value if "@" in token else f"--{name}={value}")
    return argv
