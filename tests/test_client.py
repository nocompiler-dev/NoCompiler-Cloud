import json
from unittest.mock import Mock

import nocompiler_cloud as cli


def test_upload_no_token(monkeypatch, tmp_path):
    monkeypatch.setenv("NOCOMPILER_API_URL", "https://api.example")
    monkeypatch.setenv("NOCOMPILER_API_TOKEN", "private")
    path = tmp_path / "file.s"
    path.write_bytes(b"abc")
    transfer = Mock(side_effect=[b'{"url":"https://s3.example","id":"abc"}', b""])
    monkeypatch.setattr(cli, "request", transfer)
    assert cli.upload(path) == "abc"
    assert "Authorization" not in transfer.call_args.args[3]


def test_cli_returns_upstream_exit(monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    for name in ("a.s", "b.s"):
        (tmp_path / name).write_text("ret")
    import sys

    monkeypatch.setattr(
        sys, "argv", ["nocompiler-cloud", "equiv", "prove", "a.s", "b.s"]
    )
    monkeypatch.setattr(cli, "upload", lambda path: path.stem)
    monkeypatch.setattr(cli.time, "sleep", lambda _: None)
    report = {"status": "not-established", "remaining_obligations": ["open"]}
    monkeypatch.setattr(
        cli,
        "api",
        Mock(
            side_effect=[
                {"id": "job", "state": "submitted"},
                {"state": "completed", "report": report, "exit_code": 1},
            ]
        ),
    )
    assert cli.main() == 1
    assert json.loads(capsys.readouterr().out) == report


def test_proof_options(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for name in ("left.s", "right.s"):
        (tmp_path / name).write_text("ret")
    import sys

    import pytest

    args = ["nocompiler-cloud", "equiv", "prove", "left.s", "right.s", "--no-wait"]
    submit = Mock(return_value={"id": "job"})
    monkeypatch.setattr(cli, "api", submit)
    upload = Mock(return_value="file")
    monkeypatch.setattr(cli, "upload", upload)
    monkeypatch.setattr(
        sys,
        "argv",
        args
        + [
            "--strategy",
            "path",
            "--pre",
            "a0 <u 8",
            "--pre",
            "a1 <u 9",
            "--kernel-only",
            "--outs",
            "",
        ],
    )
    assert cli.main() == 0
    body = submit.call_args.args[1]
    assert body["arguments"] == {
        "orig": "file",
        "cand": "file",
        "strategy": "path",
        "pre": ["a0 <u 8", "a1 <u 9"],
        "outs": "",
    }
    assert body["proof_mode"] == "kernel"
    # statrs poly16 has 16 coefficients and one scalar input.
    bounds = [f"[x0+{8 * i}]:1" for i in range(16)] + ["d0:0.125"]
    for inputs in (bounds, [f"[x0+{8 * i}]:1" for i in range(128)]):
        flags = [arg for bound in inputs for arg in ("--fp-in", bound)]
        monkeypatch.setattr(sys, "argv", args + ["--approx", "5.45e-7"] + flags)
        assert cli.main() == 0
        assert submit.call_args.args[1]["arguments"]["fp-in"] == inputs
    upload.reset_mock()
    for flags in [
        ["--pre", "a0 <u 8"] * 129,
        ["--pre", " (raw)"],
        ["--fp32"],
        ["--timeout", "1"],
        ["--strategy", "invalid"],
    ]:
        monkeypatch.setattr(sys, "argv", args + flags)
        with pytest.raises(SystemExit):
            cli.run()
    upload.assert_not_called()


def test_mode_on_simple_and_extended_jobs(monkeypatch, tmp_path):
    import sys

    monkeypatch.chdir(tmp_path)
    for name in ("a.s", "b.s"):
        (tmp_path / name).write_text("ret")
    monkeypatch.setattr(cli, "upload", lambda path: path.stem)
    submit = Mock(return_value={"id": "job"})
    monkeypatch.setattr(cli, "api", submit)
    for extra in ([], ["--strategy", "path"]):
        base = ["equiv", "prove", "a.s", "b.s", "--no-wait", *extra]
        for pos in (None, 0, 1, 2, len(base)):
            argv = base.copy()
            if pos is not None:
                argv.insert(pos, "--kernel-only")
            monkeypatch.setattr(sys, "argv", ["nocompiler-cloud", *argv])
            assert cli.run() == 0
            body = submit.call_args.args[1]
            assert ("arguments" in body) == bool(extra)
            assert body["proof_mode"] == ("kernel" if pos is not None else "native")


def test_session_commands(monkeypatch, capsys):
    import sys
    from unittest.mock import call

    sleep = Mock()
    monkeypatch.setattr(cli.time, "sleep", sleep)

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["nocompiler-cloud", "session", *args])
        return cli.run()

    api = Mock(
        side_effect=[
            {"state": s}
            for s in (
                "unprepared",
                "warming",
                "warming",
                "busy",
                "ready",
                "warming",
                "failed",
            )
        ]
    )
    monkeypatch.setattr(cli, "api", api)
    assert run("status") == 0
    assert run("warmup") == 0
    sleep.assert_not_called()
    assert api.call_args_list == [call("session"), call("session/warmup", {})]
    assert run("warmup", "--wait") == 0
    assert run("warmup", "--wait") == 6
    assert sleep.call_count == 3
    assert [
        json.loads(line)["state"] for line in capsys.readouterr().out.splitlines()
    ] == ["unprepared", "warming", "ready", "failed"]


def test_default_api_url_and_override(monkeypatch):
    monkeypatch.delenv("NOCOMPILER_API_URL", raising=False)
    monkeypatch.setenv("NOCOMPILER_API_TOKEN", "test")
    request = Mock(return_value=b"{}")
    monkeypatch.setattr(cli, "request", request)
    cli.api("session")
    assert request.call_args.args[0] == "https://api.nocompiler.dev/v1/session"
    monkeypatch.setenv("NOCOMPILER_API_URL", "https://api.example/")
    cli.api("session")
    assert request.call_args.args[0] == "https://api.example/v1/session"
