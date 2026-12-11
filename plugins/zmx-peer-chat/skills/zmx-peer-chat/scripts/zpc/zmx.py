"""A thin wrapper around the zmx CLI: list sessions with their labels, set labels.

Labels are only ever set with ``zmx set`` on a session that already exists:
``zmx attach --labels`` on a live session overwrites its labels, so this
module never attaches.

A second zmx folder is listed too: ``ZPC_ZMX_EXTRA`` names a command that
selects that folder itself, such as a wrapper that runs agterm-server's
bundled zmx with ``ZMX_DIR`` set to the server's folder. The bundled zmx run
bare, without ``ZMX_DIR``, lists the default folder, so that folder would be
listed twice. The command runs with the inherited environment. A session is
looked up in the default folder first; a second-folder session carries the
command that listed it (``Session.src``), and ``history`` and ``set_labels``
route through it. A name present in both folders is the default folder's.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass, field

from .common import ZpcError

# Fields `zmx ls` prints for every session; any other key=value field is a label.
_BUILTIN = {"name", "pid", "clients", "created", "cwd", "cmd"}

EXTRA_ENV = "ZPC_ZMX_EXTRA"


@dataclass
class Session:
    """One live zmx session as `zmx ls` reports it."""

    name: str
    pid: int | None = None
    labels: dict[str, str] = field(default_factory=dict)
    # The command the session was started with, as `zmx ls` prints it.
    cmd: str | None = None
    # The zmx binary that listed this session; empty for the default folder's.
    src: str = ""


def parse_ls(text: str, src: str = "") -> dict[str, Session]:
    """Parse `zmx ls` output into sessions keyed by name.

    Each line is tab-separated ``key=value`` fields, starting with ``name=``
    (the line may be indented or carry a marker before it). ``src`` is stored
    on every session.

    Raises:
        ZpcError: When a line has no ``name=`` field.
    """
    sessions: dict[str, Session] = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        start = line.find("name=")
        if start < 0:
            raise ZpcError(f"unexpected zmx ls line: {line!r}")
        fields = dict(
            part.split("=", 1) for part in line[start:].split("\t") if "=" in part
        )
        name = fields["name"]
        pid = fields.get("pid", "")
        labels = {k: v for k, v in fields.items() if k not in _BUILTIN}
        sessions[name] = Session(
            name,
            int(pid) if pid.isdigit() else None,
            labels,
            fields.get("cmd"),
            src,
        )
    return sessions


class Zmx:
    """Run zmx commands.

    ``ZPC_ZMX`` overrides the default folder's binary (tests use a fake);
    ``ZPC_ZMX_EXTRA`` names a command that selects a second folder itself
    (a wrapper that sets ``ZMX_DIR``), which is listed with the first.
    """

    def __init__(self, exe: str | None = None, extra: str | None = None) -> None:
        self.exe = exe or os.environ.get("ZPC_ZMX", "zmx")
        self.extra = (extra or os.environ.get(EXTRA_ENV, "")).strip()

    def _run(self, exe: str, *args: str) -> str:
        try:
            done = subprocess.run(
                [exe, *args], capture_output=True, text=True, timeout=10
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ZpcError(f"zmx {args[0]} failed ({exe}): {exc}") from exc
        if done.returncode != 0:
            why = done.stderr.strip() or f"exit {done.returncode}"
            raise ZpcError(f"zmx {args[0]} failed ({exe}): {why}")
        return done.stdout

    def sessions(self) -> dict[str, Session]:
        """Return every live session with its labels, both folders when set.

        Raises:
            ZpcError: When either binary cannot be run or answers a bad
                listing; a broken extra binary fails the whole listing.
        """
        found = parse_ls(self._run(self.exe, "ls"))
        if self.extra:
            for name, s in parse_ls(self._run(self.extra, "ls"), self.extra).items():
                found.setdefault(name, s)
        return found

    def set_labels(self, name: str, labels: dict[str, str], src: str = "") -> None:
        """Merge ``labels`` into the labels of the existing session ``name``.

        ``src`` picks the folder: the binary that listed the session, from
        :meth:`sessions`.
        """
        argv = [f"{k}={v}" for k, v in sorted(labels.items())]
        self._run(src or self.exe, "set", name, *argv)

    def history(self, name: str, src: str = "") -> str:
        """Return the plain-text scrollback of session ``name``."""
        return self._run(src or self.exe, "history", name)
