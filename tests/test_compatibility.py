import argparse
import io
import json
import zipfile
from importlib.resources import files
from unittest.mock import Mock

import pytest

from nocompiler_cloud import artifacts, commands, protocol


def test_all_public_verification_commands_and_arguments_accounted_for():
    schema = json.loads(files("nocompiler_cloud").joinpath("options.json").read_text())
    expected = {}
    for key, node in schema.items():
        if (
            node.get("hidden")
            or not node["args"]
            or key.split(" ")[0] in ("analyze", "compile")
            or key == "proof bind"
        ):
            continue
        tokens = []
        for arg in node["args"]:
            if arg.get("hidden"):
                continue
            suffix = {None: "", "append": "+", "store_true": "?"}[arg.get("action")]
            tokens.append(
                "!" * arg.get("required", False)
                + "@" * arg.get("positional", False)
                + arg["name"]
                + suffix
            )
        expected[key.replace(" ", ".")] = " ".join(tokens)
    assert expected == protocol.SHAPES


@pytest.fixture
def parse(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in (
        "a.s",
        "b.s",
        "a.o",
        "b.o",
        "a.elf",
        "p.lean",
        "a.rel",
        "b.lem",
        "spec.json",
        "a.a",
        "b.a",
        "b.elf",
    ):
        (tmp_path / name).write_text("test")
    parser = argparse.ArgumentParser()
    commands.register(parser.add_subparsers(required=True))
    return lambda cmd: parser.parse_args(cmd.split())


@pytest.mark.parametrize(
    ("cmd", "expected"),
    [
        (
            "equiv check a.o:F b.o:G --offset 4 --size 8 --cert F=a.rel --lemmas b.lem",
            [
                "id-a.o:F",
                "id-b.o:G",
                "--object-offset=4",
                "--object-size=8",
                "--cert=F=id-a.rel",
                "--lemmas=id-b.lem",
            ],
        ),
        (
            "equiv prove a.elf b.elf --annotations a.s,b.s --in-place --patched final.elf",
            ["--annotations=id-a.s,id-b.s", "--in-place", "--patched=patched.so"],
        ),
        (
            "safe prove a.s:A,B b.s --ledger - --out saved.jsonl",
            ["id-a.s:A,B", "id-b.s", "--ledger=-", "--out=out"],
        ),
        (
            "safe check a.s --image a.elf --export-lean foo.lean --certs",
            ["--image=id-a.elf", "--export-lean=export.lean", "--certs"],
        ),
        (
            "proof check p.lean --theorem A.b --for a.elf:F --candidate b.s:G",
            ["id-p.lean", "--theorem=A.b", "--for=id-a.elf:F", "--candidate=id-b.s:G"],
        ),
        ("proof inspect p.lean --theorem A.b --json", ["id-p.lean", "--json"]),
        (
            "proof replay p.lean folder --emit-only",
            ["id-p.lean", "modules", "--emit-only"],
        ),
        ("proof export a.elf:F -o my.lean", ["id-a.elf:F", "--output=output.lean"]),
        ("equiv cert queries p.lean --def A B", ["--def=A", "--def=B"]),
        (
            "typed annotate a.s spec.json -o typed.s",
            ["id-a.s", "id-spec.json", "--output=output.lean"],
        ),
        (
            "archive-check a.a new.a a.elf b.elf spec.json --write",
            ["id-a.a", "candidate.a", "--write"],
        ),
    ],
)
def test_round_trip(parse, cmd, expected):
    body, _ = commands.prepare(parse(cmd), lambda path: "id-" + path.name)
    argv = protocol.invocation(body["operation"], body["arguments"], str, str)
    assert body["proof_mode"] == "native"
    assert "--kernel-only" not in argv
    assert set(expected) <= set(argv)


@pytest.mark.parametrize(
    "flags",
    [
        "--lean-dir /tmp",
        "--module-root Bad",
        "--region-proof F=T",
        "--certificate A",
        "--cert missing.rel",
        "--mem 8G",
        "--keep a.s",
    ],
)
def test_reject_before_upload(parse, flags):
    upload = Mock()
    with pytest.raises(ValueError):
        commands.prepare(parse("equiv prove a.s b.s " + flags), upload)
    upload.assert_not_called()


def test_save(tmp_path):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("outputs/export.lean", "theorem")
        archive.writestr("outputs/export.lean.certs.lean", "cert")
        archive.writestr("outputs/modules/A.lean", "module")
    artifacts.save(
        data.getvalue(),
        {"export.lean": tmp_path / "foo.lean", "modules": tmp_path / "saved"},
    )
    assert (tmp_path / "foo.lean").read_text() == "theorem"
    assert (tmp_path / "foo.lean.certs.lean").read_text() == "cert"
    assert (tmp_path / "saved/A.lean").read_text() == "module"
    with zipfile.ZipFile(data, "a") as archive:
        archive.writestr("../outside", "bad")
    with pytest.raises(ValueError):
        artifacts.save(data.getvalue(), {"proof": tmp_path / "proof"})
    assert not (tmp_path / "outside").exists()


def test_explicit_lean_files(parse, tmp_path):
    (tmp_path / "b.lem").write_text(
        "(goal a (proof lean p.lean A))\n(goal b (proof lean b.lean B))"
    )
    (tmp_path / "b.lean").write_text("test")
    args = parse(
        "equiv prove a.s b.s --lemmas b.lem --lean-file ./p.lean --lean-file b.lean"
    )
    body, _ = commands.prepare(args, lambda p: "id-" + p.name)
    assert body["arguments"]["lean-file"] == ["p.lean=id-p.lean", "b.lean=id-b.lean"]


@pytest.mark.parametrize(
    "flags",
    [
        "--lemmas b.lem",
        "--lean-file p.lean",
        "--lemmas b.lem --lean-file p.lean --lean-file p.lean",
        "--lemmas b.lem --lean-file a.s",
    ],
)
def test_lean_rejection_before_upload(flags, parse, tmp_path):
    (tmp_path / "b.lem").write_text("(goal a (proof lean p.lean A))")
    upload = Mock()
    with pytest.raises(ValueError):
        commands.prepare(parse("equiv prove a.s b.s " + flags), upload)
    upload.assert_not_called()
