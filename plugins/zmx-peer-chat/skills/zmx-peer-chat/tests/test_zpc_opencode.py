"""opencode as the third peer: its role, its mailbox, its session records, its sends.

A group is up to three sessions sharing a pair id, one per role. Claude and
opencode receive through mailboxes of their own; Codex through ``codex
queue``. opencode's tool sends from the zmx session its session record names,
with the record's environment, because opencode 2.x runs tools in a server
that panes share.
"""

from __future__ import annotations

import io
import json
import os
import stat
import time
from pathlib import Path

import pytest
from zpc_fakes import PAIR, THREAD_A, Clock, FakeZmx, labels

from zpc.cli import main
from zpc.common import ZpcError, pair_id
from zpc.mailbox import Mailbox
from zpc.opencode import RECORD_TTL, apply_record_env, read_record, write_record
from zpc.register import adopt, bind, prepare
from zpc.router import send
from zpc.zmx import Session

FOOTER = "\n› Ask Codex to do anything\n\n  model medium · ~/work · zpc-c0dec0de\n"
CLAUDE_INC, CODEX_INC, OPENCODE_INC = "c1a0de00", "c0dec0de", "0c0de000"


def _group(opencodes: int = 1) -> FakeZmx:
    sessions = [
        Session("w-claude", 1, labels("claude", CLAUDE_INC)),
        Session("w-codex", 2, labels("codex", CODEX_INC, thread=THREAD_A)),
    ]
    for n in range(opencodes):
        name = "w-oc" if n == 0 else f"w-oc{n}"
        sessions.append(Session(name, 3 + n, labels("opencode", OPENCODE_INC)))
    return FakeZmx(sessions, {"w-codex": FOOTER})


class Queue:
    """Records what a send would hand to ``codex queue``."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def __call__(self, thread: str, message: str) -> None:
        self.calls.append((thread, message))


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("CODEX_THREAD_ID", "ZMX_SESSION", "ZPC_ZMX_EXTRA", "ZMX_DIR"):
        monkeypatch.delenv(name, raising=False)


def _mail(root: Path, role: str, inc: str) -> list[str]:
    return Mailbox(root, PAIR, role).collect(inc).messages


# Sends between the three roles.


def test_claude_sends_into_opencodes_own_mailbox(tmp_path: Path) -> None:
    out = send("opencode", "hello\n", "w-claude", _group(), tmp_path, Queue())
    assert out == "queued"
    assert _mail(tmp_path, "opencode", OPENCODE_INC) == ["Chat from Claude: hello"]
    assert _mail(tmp_path, "claude", CLAUDE_INC) == []


def test_codex_sends_to_opencode_by_its_thread(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CODEX_THREAD_ID", THREAD_A)
    assert send("opencode", "hi", None, _group(), tmp_path, Queue()) == "queued"
    assert _mail(tmp_path, "opencode", OPENCODE_INC) == ["Chat from Codex: hi"]


def test_a_running_opencode_wait_makes_the_send_delivered(tmp_path: Path) -> None:
    Mailbox(tmp_path, PAIR, "opencode")._beat(os.getpid())
    assert send("opencode", "hi", "w-claude", _group(), tmp_path) == "delivered"


def test_opencode_sends_to_claude_with_its_label(tmp_path: Path) -> None:
    assert send("claude", "hi", "w-oc", _group(), tmp_path) == "queued"
    [path] = (tmp_path / PAIR / "inbox").glob("*.msg")
    body = json.loads(path.read_text())
    assert body["from"] == "opencode" and body["text"] == "Chat from opencode: hi"


def test_opencode_sends_to_codex_through_codex_queue(tmp_path: Path) -> None:
    q = Queue()
    assert send("codex", "Chat from opencode: hi", "w-oc", _group(), tmp_path, q) == (
        "queued"
    )
    assert q.calls == [(THREAD_A, "Chat from opencode: hi")]


def test_two_opencode_sessions_in_a_group_refuse(tmp_path: Path) -> None:
    with pytest.raises(ZpcError, match="several opencode sessions") as err:
        send("opencode", "hi", "w-claude", _group(opencodes=2), tmp_path)
    assert err.value.code == 1
    assert not (tmp_path / PAIR / "opencode").exists()


def test_a_pair_without_opencode_refuses_a_send_to_it(tmp_path: Path) -> None:
    with pytest.raises(ZpcError, match="no opencode session is paired"):
        send("opencode", "hi", "w-claude", _group(opencodes=0), tmp_path)


def test_opencode_cannot_send_to_itself(tmp_path: Path) -> None:
    with pytest.raises(ZpcError, match="cannot send to 'opencode'") as err:
        send("opencode", "hi", "w-oc", _group(), tmp_path)
    assert err.value.code == 2


def test_a_record_naming_another_role_refuses(tmp_path: Path) -> None:
    with pytest.raises(ZpcError, match="not the opencode side; nothing was sent"):
        send("codex", "hi", "w-claude", _group(), tmp_path, Queue(), expect="opencode")


# Mailboxes.


def test_opencodes_mailbox_sits_under_the_pair(tmp_path: Path) -> None:
    box = Mailbox(tmp_path, PAIR, "opencode")
    assert box.dir == tmp_path / PAIR / "opencode"
    assert stat.S_IMODE(box.dir.stat().st_mode) == 0o700


def test_codex_has_no_mailbox(tmp_path: Path) -> None:
    with pytest.raises(ZpcError, match="the codex side has no mailbox") as err:
        Mailbox(tmp_path, PAIR, "codex")
    assert err.value.code == 2


# Session records.


def test_a_record_names_the_pane_and_keeps_only_the_routers_environment(
    tmp_path: Path,
) -> None:
    env = {"ZMX_DIR": "/run/zmx-x", "ZPC_ZMX_EXTRA": "/bin/xz", "SECRET": "no"}
    path = write_record(tmp_path, "ses_1", "w-oc", env)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert read_record(tmp_path, ["ses_1"]) == (
        "w-oc",
        {"ZMX_DIR": "/run/zmx-x", "ZPC_ZMX_EXTRA": "/bin/xz"},
    )


def test_a_subagents_session_sends_from_its_parents_pane(tmp_path: Path) -> None:
    write_record(tmp_path, "ses_parent", "w-oc", {})
    assert read_record(tmp_path, ["ses_child", "ses_parent"])[0] == "w-oc"


def test_no_record_refuses(tmp_path: Path) -> None:
    with pytest.raises(ZpcError, match="no zmx session shows this opencode session"):
        read_record(tmp_path, ["ses_none"])


def test_a_bad_session_id_refuses(tmp_path: Path) -> None:
    with pytest.raises(ZpcError) as err:
        write_record(tmp_path, "../ses", "w-oc", {})
    assert err.value.code == 2


def test_the_services_own_zmx_settings_do_not_leak_into_a_send() -> None:
    environ = {"ZMX_DIR": "/svc", "ZPC_ZMX_EXTRA": "/svc-extra", "PATH": "/svc/bin"}
    apply_record_env({"ZPC_ZMX": "/pane/zmx"}, environ)
    assert environ == {"ZPC_ZMX": "/pane/zmx", "PATH": "/svc/bin"}


def test_old_records_are_removed_on_the_next_write(tmp_path: Path) -> None:
    old = write_record(tmp_path, "ses_old", "w-oc", {})
    long_ago = time.time() - RECORD_TTL - 60
    os.utime(old, (long_ago, long_ago))
    write_record(tmp_path, "ses_new", "w-oc", {})
    assert not old.exists()
    assert (tmp_path / "opencode-sessions" / "ses_new").exists()


# The command line, against a zmx script that lists the group.


def _zmx_exe(tmp_path: Path, name: str = "zmx") -> Path:
    rows = [
        ("w-claude", labels("claude", CLAUDE_INC)),
        ("w-codex", labels("codex", CODEX_INC, thread=THREAD_A)),
        ("w-oc", labels("opencode", OPENCODE_INC)),
    ]
    listing = tmp_path / f"{name}-ls.txt"
    listing.write_text(
        "".join(
            "\t".join([f"name={n}", "pid=7", *(f"{k}={v}" for k, v in lab.items())])
            + "\n"
            for n, lab in rows
        )
    )
    exe = tmp_path / name
    exe.write_text(
        f'#!/bin/sh\ncase $1 in ls) cat "{listing}" ;; set) exit 0 ;; esac\n'
    )
    exe.chmod(0o755)
    return exe


@pytest.fixture
def cli_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the CLI at the group's zmx script and a private mail root."""
    monkeypatch.setenv("ZPC_ZMX", str(_zmx_exe(tmp_path)))
    root = tmp_path / "mail"
    root.mkdir()
    root.chmod(0o700)
    monkeypatch.setenv("ZPC_MAIL_DIR", str(root))
    return root


def test_status_in_opencode_lists_claude_and_codex(
    cli_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ZMX_SESSION", "w-oc")
    assert main(["status"]) == 0
    out = capsys.readouterr().out
    assert "peer: w-claude (claude)" in out and "peer: w-codex (codex)" in out
    assert "  zpc.role=opencode" in out
    assert "waiting: no" in out and "opencode waiting: no" in out


def test_opencode_record_writes_the_panes_record(
    cli_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ZMX_SESSION", "w-oc")
    monkeypatch.setenv("ZMX_DIR", "/run/zmx-pane")
    assert main(["opencode-record", "--opencode-session", "ses_1"]) == 0
    session, env = read_record(cli_env, ["ses_1"])
    assert session == "w-oc" and env["ZMX_DIR"] == "/run/zmx-pane"


def test_opencode_record_refuses_outside_an_opencode_session(
    cli_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ZMX_SESSION", "w-claude")
    assert main(["opencode-record", "--opencode-session", "ses_1"]) == 2
    assert "not opencode" in capsys.readouterr().err


def test_send_from_an_opencode_session_uses_its_records_pane_and_environment(
    tmp_path: Path,
    cli_env: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # The service's own environment names no usable zmx and a broken second
    # folder; the record names the pane's zmx and no second folder.
    real = os.environ["ZPC_ZMX"]
    monkeypatch.setenv("ZPC_ZMX", str(tmp_path / "missing-zmx"))
    monkeypatch.setenv("ZPC_ZMX_EXTRA", str(tmp_path / "missing-extra-zmx"))
    write_record(cli_env, "ses_parent", "w-oc", {"ZPC_ZMX": real})
    monkeypatch.setattr("sys.stdin", io.StringIO("hello from opencode\n"))
    args = ["send", "--to", "claude", "--stdin"]
    args += ["--opencode-session", "ses_child", "--opencode-session", "ses_parent"]
    assert main(args) == 0
    assert capsys.readouterr().out.strip() == "queued"
    assert _mail(cli_env, "claude", CLAUDE_INC) == [
        "Chat from opencode: hello from opencode"
    ]


def test_send_takes_either_session_or_opencode_session(
    cli_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO("hi"))
    args = ["send", "--to", "claude", "--stdin", "--session", "w-oc"]
    assert main([*args, "--opencode-session", "ses_1"]) == 2
    assert "exclude each other" in capsys.readouterr().err


def test_wait_json_hands_opencode_its_mail(
    cli_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    Mailbox(cli_env, PAIR, "opencode").deliver(
        "Chat from Claude: hi", "claude", OPENCODE_INC
    )
    monkeypatch.setenv("ZMX_SESSION", "w-oc")
    monkeypatch.setattr("zpc.cli.opencode_ancestor", lambda: os.getpid())
    assert main(["wait", "--json", "--seconds", "1"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out == {
        "outcome": "mail",
        "messages": ["Chat from Claude: hi"],
        "quarantined": [],
    }


def test_wait_json_reports_a_timeout(
    cli_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ZMX_SESSION", "w-oc")
    monkeypatch.setattr("zpc.cli.opencode_ancestor", lambda: os.getpid())
    assert main(["wait", "--json", "--seconds", "0"]) == 0
    assert json.loads(capsys.readouterr().out)["outcome"] == "timeout"


def test_the_codex_side_has_no_wait(
    cli_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("ZMX_SESSION", "w-codex")
    assert main(["wait", "--json", "--seconds", "0"]) == 2
    assert "receives through codex queue" in capsys.readouterr().err


def test_collect_takes_opencodes_mail(
    cli_env: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    Mailbox(cli_env, PAIR, "opencode").deliver(
        "Chat from Codex: done", "codex", OPENCODE_INC
    )
    monkeypatch.setenv("ZMX_SESSION", "w-oc")
    assert main(["collect"]) == 0
    assert capsys.readouterr().out.strip() == "Chat from Codex: done"


# Registration.


def test_register_adopt_labels_an_opencode_session_without_a_thread(
    tmp_path: Path,
) -> None:
    zmx = FakeZmx([Session("w-oc", 3, {})])

    def no_daemon() -> None:
        raise AssertionError("opencode never opens the Codex daemon")

    reg = adopt("opencode", "w-oc", str(tmp_path), None, zmx, tmp_path, no_daemon)
    got = bind(reg, zmx, no_daemon, 1)
    assert got["zpc.role"] == "opencode" and "zpc.thread" not in got
    assert [name for name, _, _ in zmx.set_calls] == ["w-oc"]


def test_register_cli_takes_the_opencode_role(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    listing = tmp_path / "ls.txt"
    listing.write_text("  name=w-oc\tpid=5\tclients=1\tcmd=agterm-server\n")
    exe = tmp_path / "zmx-bare"
    exe.write_text(
        f'#!/bin/sh\ncase $1 in ls) cat "{listing}" ;; set) exit 0 ;; esac\n'
    )
    exe.chmod(0o755)
    monkeypatch.setenv("ZPC_ZMX", str(exe))
    monkeypatch.setenv("ZPC_MAIL_DIR", str(tmp_path / "mail"))
    monkeypatch.setenv("ZMX_SESSION", "w-oc")
    args = ["register", "--adopt", "--role", "opencode", "--dir", str(tmp_path)]
    assert main([*args, "--foreground"]) == 0
    out = capsys.readouterr().out
    assert "zpc.role=opencode" in out and "zpc.thread" not in out


def test_register_opencode_then_status_shows_the_claude_and_the_codex(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # One FakeZmx for both steps: a Claude and a Codex registered for the
    # directory, then register labels the opencode session from the same
    # directory alone, and status in it lists the other two.
    work = tmp_path / "work"
    work.mkdir()
    group = pair_id(str(work))
    zmx = FakeZmx(
        [
            Session("w-claude", 1, labels("claude", CLAUDE_INC, pair=group)),
            Session(
                "w-codex", 2, labels("codex", CODEX_INC, pair=group, thread=THREAD_A)
            ),
            Session("w-oc", 3, {}),
        ]
    )

    def no_daemon() -> None:
        raise AssertionError("opencode never opens the Codex daemon")

    reg = adopt("opencode", "w-oc", str(work), None, zmx, tmp_path, no_daemon)
    bind(reg, zmx, no_daemon, 1)
    assert zmx.live["w-oc"].labels["zpc.role"] == "opencode"
    assert zmx.live["w-oc"].labels["zpc.pair"] == group

    root = tmp_path / "mail"
    root.mkdir(mode=0o700)
    monkeypatch.setenv("ZPC_MAIL_DIR", str(root))
    monkeypatch.setenv("ZMX_SESSION", "w-oc")
    monkeypatch.setattr("zpc.cli.Zmx", lambda: zmx)
    assert main(["status"]) == 0
    out = capsys.readouterr().out
    assert "session: w-oc" in out
    assert "peer: w-claude (claude)" in out and "peer: w-codex (codex)" in out


def test_register_labels_a_new_opencode_session_when_it_appears(tmp_path: Path) -> None:
    # The launcher's path: register before the session exists, bind once it does.
    zmx, clock = FakeZmx(), Clock()

    def no_daemon() -> None:
        raise AssertionError("opencode never opens the Codex daemon")

    reg = prepare("opencode", "w-oc", str(tmp_path), None, zmx, tmp_path, no_daemon)
    assert reg is not None
    zmx.live["w-oc"] = Session("w-oc", 3)
    try:
        got = bind(reg, zmx, no_daemon, 10, clock.sleep, clock.now)
    finally:
        assert reg.lock is not None
        reg.lock.close()
    assert got["zpc.role"] == "opencode" and "zpc.thread" not in got
    assert got["zpc.pair"] == pair_id(str(tmp_path))
    assert [name for name, _, _ in zmx.set_calls] == ["w-oc"]
