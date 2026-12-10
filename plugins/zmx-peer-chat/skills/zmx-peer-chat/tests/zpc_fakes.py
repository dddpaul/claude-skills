"""Fakes shared by the zmx-peer-chat tests: zmx, the Codex daemon, a byte transport.

Importing this module also puts the plugin's ``scripts`` directory on
``sys.path``, so the tests can import the ``zpc`` package.
"""

from __future__ import annotations

import json
import struct
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from zpc.daemon import DaemonError, ThreadInfo  # noqa: E402
from zpc.zmx import Session  # noqa: E402

PAIR = "dpairfortests0001"
THREAD_A = "01a15a38-0000-7000-8000-00000000000a"
THREAD_B = "01a15a38-0000-7000-8000-00000000000b"
THREAD_C = "01a15a38-0000-7000-8000-00000000000c"
THREAD_E = "01a15a38-0000-7000-8000-00000000000e"


def labels(role: str, inc: str, pair: str = PAIR, **extra: str) -> dict[str, str]:
    """Return the labels a registered session of ``role`` carries."""
    out = {"zpc.pair": pair, "zpc.role": role, "zpc.inc": inc, "zpc.proto": "1"}
    out.update({f"zpc.{k}": v for k, v in extra.items()})
    return out


class FakeZmx:
    """In-memory zmx: sessions with labels, scrollback screens, recorded sets."""

    def __init__(
        self,
        sessions: list[Session] | None = None,
        screens: dict[str, str] | None = None,
    ) -> None:
        self.live = {s.name: s for s in sessions or []}
        self.screens = screens or {}
        # Screens that change, such as a footer that follows a thread's name.
        self.footers: dict[str, Callable[[], str]] = {}
        self.set_calls: list[tuple[str, dict[str, str], str]] = []
        self.history_calls: list[tuple[str, str]] = []

    def sessions(self) -> dict[str, Session]:
        return {
            n: Session(s.name, s.pid, dict(s.labels), s.cmd, s.src)
            for n, s in self.live.items()
        }

    def set_labels(self, name: str, new: dict[str, str], src: str = "") -> None:
        self.set_calls.append((name, dict(new), src))
        self.live[name].labels.update(new)

    def history(self, name: str, src: str = "") -> str:
        self.history_calls.append((name, src))
        if name in self.footers:
            return self.footers[name]()
        return self.screens.get(name, "")


class FakeDaemon:
    """A scripted daemon.

    ``timeline`` holds one thread table per ``loaded_threads`` call; the last
    table repeats. ``read_thread`` answers from the table of the latest call.
    A ``leftovers`` thread is one a killed TUI left unpersisted: until it is
    named, its ``createdAt`` and ``updatedAt`` read as ``wall()`` at the read.
    ``started`` maps a ``loaded_threads`` call number (0 first) to the
    ``thread/started`` notifications (id, cwd) read with it; ``last`` is the
    thread the ``codex resume --last`` query returns, or a list of its answers
    to successive queries, the last one repeating.
    """

    def __init__(
        self,
        timeline: list[dict[str, ThreadInfo]],
        leftovers: set[str] | None = None,
        wall: Callable[[], float] | None = None,
        started: dict[int, list[tuple[str, str]]] | None = None,
        last: str | list[str | None] | None = None,
    ) -> None:
        self.timeline = timeline
        self.calls = 0
        self.table = timeline[0]
        self.names: dict[str, str] = {}
        self.leftovers = set(leftovers or ())
        self.wall = wall
        self.started = started or {}
        self.notes: list[tuple[str, str]] = []
        self.last = last
        self.queries: list[str] = []
        self.closed = False

    def __enter__(self) -> FakeDaemon:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self.closed = True

    def loaded_threads(self) -> list[str]:
        self.table = self.timeline[min(self.calls, len(self.timeline) - 1)]
        self.notes += self.started.get(self.calls, [])
        self.calls += 1
        return list(self.table)

    def started_threads(self) -> list[tuple[str, str]]:
        out, self.notes = self.notes, []
        return out

    def latest_thread(self, cwd: str) -> str | None:
        self.queries.append(cwd)
        if isinstance(self.last, list):
            return self.last[min(len(self.queries), len(self.last)) - 1]
        return self.last

    def read_thread(self, thread_id: str) -> ThreadInfo:
        info = self.table[thread_id]
        if thread_id in self.leftovers and self.wall is not None:
            now = int(self.wall())
            return ThreadInfo(info.id, info.cwd, info.status, info.name, now, now)
        return info

    def set_thread_name(self, thread_id: str, name: str) -> None:
        self.names[thread_id] = name
        self.leftovers.discard(thread_id)  # naming persists it, real times


class LateDaemon:
    """An ``open_daemon`` callable: no daemon for the first ``misses`` opens.

    ``misses`` None means the daemon never comes up.
    """

    def __init__(self, daemon: FakeDaemon | None, misses: int | None) -> None:
        self.daemon = daemon
        self.misses = misses
        self.opens = 0

    def __call__(self) -> FakeDaemon:
        self.opens += 1
        if self.daemon is None or self.misses is None or self.opens <= self.misses:
            raise DaemonError("cannot start codex: no daemon is listening")
        return self.daemon


def tui_footer(daemon: FakeDaemon, shown: str) -> Callable[[], str]:
    """Return a Codex screen whose footer names thread ``shown``, once named."""

    def screen() -> str:
        name = daemon.names.get(shown)
        return "› \n\n  GPT-6.1 medium · ~/work" + (f" · {name}" if name else "")

    return screen


def thread(
    tid: str, cwd: str, updated: int, status: str = "idle", created: int = 1
) -> ThreadInfo:
    """Return a ThreadInfo for the fake daemon's tables."""
    return ThreadInfo(tid, cwd, status, None, created, updated)


class Clock:
    """A fake monotonic clock that ``sleep`` advances."""

    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, dt: float) -> None:
        self.t += dt


class FakeTransport:
    """Bytes the server will send, and a record of what the client wrote."""

    def __init__(self, data: bytes = b"") -> None:
        self.data = data
        self.written = b""
        self.closed = False

    def write(self, data: bytes) -> None:
        self.written += data

    def read(self, n: int, deadline: float) -> bytes:
        if len(self.data) < n:
            raise DaemonError("no answer in time")
        out, self.data = self.data[:n], self.data[n:]
        return out

    def close(self) -> None:
        self.closed = True


def frame(
    payload: bytes | dict[str, Any] | list[Any],
    opcode: int = 1,
    fin: bool = True,
    first: int | None = None,
    masked: bool = False,
) -> bytes:
    """Encode one server frame; ``first`` overrides the first header byte."""
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    b1 = first if first is not None else (0x80 if fin else 0) | opcode
    mask = 0x80 if masked else 0
    n = len(body)
    if n < 126:
        head = struct.pack("!BB", b1, mask | n)
    elif n < 65536:
        head = struct.pack("!BBH", b1, mask | 126, n)
    else:
        head = struct.pack("!BBQ", b1, mask | 127, n)
    return head + (b"\0\0\0\0" if masked else b"") + body
