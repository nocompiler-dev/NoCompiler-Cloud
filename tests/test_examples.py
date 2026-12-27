import shlex
import sys
from pathlib import Path

import pytest

import nocompiler_cloud as cli


@pytest.fixture
def example(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("NOCOMPILER_API_URL", raising=False)
    monkeypatch.delenv("NOCOMPILER_API_TOKEN", raising=False)
    monkeypatch.setattr(
        cli, "request", lambda *a, **kw: pytest.fail("Unexpected request")
    )

    def invoke(*args):
        monkeypatch.setattr(sys, "argv", ["nocompiler-cloud", "example", *args])
        return cli.main()

    return invoke


def test_list(example, capsys, tmp_path):
    assert example() == 0
    names = [line.split()[0] for line in capsys.readouterr().out.splitlines()]
    assert {"aarch64-toy", "riscv64-toy"} <= set(names)
    assert names == sorted(cli.samples.catalog())
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("name", cli.samples.catalog())
def test_generate(example, capsys, name):
    assert example(name) == 0
    directory = Path(name)
    assert {p.name for p in directory.iterdir()} == {
        "original.s",
        "candidate.s",
        "README.md",
    }
    folder = cli.samples.catalog()[name]
    target = cli.samples.metadata(folder)["target"]
    assert target in {"riscv64", "aarch64", "thumb"}
    for filename in ("original.s", "candidate.s"):
        data = (directory / filename).read_bytes()
        assert data and data == folder.joinpath(filename).read_bytes()
    cmd = shlex.split(capsys.readouterr().out.splitlines()[-1])
    assert cmd == [
        "nocompiler-cloud",
        "equiv",
        "prove",
        f"{name}/original.s",
        f"{name}/candidate.s",
        "--target",
        target,
        "--keep",
        f"{name}/proof.zip",
    ]
    assert (
        f"original.s candidate.s --target {target}"
        in (directory / "README.md").read_text()
    )


def test_custom_directory_and_no_overwrite(example, capsys):
    path = "subdir/my sample"
    assert example("riscv64-toy", "--output", path) == 0
    assert (
        shlex.split(capsys.readouterr().out.splitlines()[-1])[3] == path + "/original.s"
    )
    original = Path(path) / "original.s"
    original.write_text("edited")
    with pytest.raises(SystemExit) as exc:
        example("aarch64-toy", "--output", path)
    assert exc.value.code == 2
    assert "already exists" in capsys.readouterr().err
    assert original.read_text() == "edited"


def test_unknown_example(example, tmp_path):
    with pytest.raises(SystemExit) as exc:
        example("../unknown")
    assert exc.value.code == 2
    assert not list(tmp_path.iterdir())
