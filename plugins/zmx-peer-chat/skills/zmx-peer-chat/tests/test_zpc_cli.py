"""The command line: exit codes and the codex-cli version gate."""

from __future__ import annotations

from pathlib import Path

import pytest
import zpc_fakes  # noqa: F401 - puts the zpc package on sys.path

from zpc.cli import is_tested_codex, main
from zpc.common import TESTED_CODEX_CLI
from zpc.zmx import EXTRA_ENV


@pytest.fixture(autouse=True)
def _no_extra_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep a second zmx folder the host configures out of the tests."""
    monkeypatch.delenv(EXTRA_ENV, raising=False)


@pytest.mark.parametrize(
    ("output", "tested"),
    [
        (f"codex-cli {TESTED_CODEX_CLI}", True),
        (f"codex-cli {TESTED_CODEX_CLI}\n", True),
        (f"codex-cli 1{TESTED_CODEX_CLI}", False),
        (f"codex-cli {TESTED_CODEX_CLI}.1", False),
        ("codex-cli 0.180.0", True),
        ("codex-cli 0.179.0", False),
        ("codex-cli 0.172.0", False),
        ("codex-cli 0.166.0", False),
        ("codex-cli 0.163.0", False),
        ("", False),
    ],
)
def test_only_the_tested_codex_version_passes(output: str, tested: bool) -> None:
    assert is_tested_codex(output) is tested


def test_a_refusal_prints_its_reason_and_exit_code(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("ZPC_MAIL_DIR", str(tmp_path / "mail"))
    monkeypatch.delenv("ZMX_SESSION", raising=False)
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    assert main(["prepare-message", "../escape"]) == 2
    assert "zmx-peer-chat: bad message file name" in capsys.readouterr().err


# register --adopt: label a session that already runs, from inside it.


def _zmx_exe(tmp_path: Path, ls_lines: list[str]) -> Path:
    listing = tmp_path / "ls.txt"
    listing.write_text("".join(f"{line}\n" for line in ls_lines))
    exe = tmp_path / "zmx"
    exe.write_text(
        f'#!/bin/sh\ncase $1 in ls) cat "{listing}" ;; set) exit 0 ;; esac\n'
    )
    exe.chmod(0o755)
    return exe


def _register_env(
    monkeypatch: pytest.MonkeyPatch, exe: Path, tmp_path: Path, session: str | None
) -> None:
    monkeypatch.setenv("ZPC_ZMX", str(exe))
    monkeypatch.setenv("ZPC_MAIL_DIR", str(tmp_path / "mail"))
    monkeypatch.delenv("CODEX_THREAD_ID", raising=False)
    if session is None:
        monkeypatch.delenv("ZMX_SESSION", raising=False)
    else:
        monkeypatch.setenv("ZMX_SESSION", session)


def test_adopt_labels_the_session_of_zmx_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    exe = _zmx_exe(tmp_path, ["  name=w-here\tpid=5\tclients=1\tcmd=agterm-server"])
    _register_env(monkeypatch, exe, tmp_path, "w-here")
    code = main(
        [
            "register",
            "--adopt",
            "--role",
            "claude",
            "--dir",
            str(tmp_path),
            "--foreground",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "zpc.role=claude" in out and "zpc.pair=" in out


def test_adopt_of_a_session_that_is_not_running_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    exe = _zmx_exe(tmp_path, [])
    _register_env(monkeypatch, exe, tmp_path, "w-gone")
    assert (
        main(["register", "--adopt", "--role", "claude", "--dir", str(tmp_path)]) == 2
    )
    assert "w-gone is not running" in capsys.readouterr().err


def test_register_without_adopt_still_needs_a_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    exe = _zmx_exe(tmp_path, [])
    _register_env(monkeypatch, exe, tmp_path, "w-here")
    assert main(["register", "--role", "claude", "--dir", str(tmp_path)]) == 2
    assert "--session" in capsys.readouterr().err
