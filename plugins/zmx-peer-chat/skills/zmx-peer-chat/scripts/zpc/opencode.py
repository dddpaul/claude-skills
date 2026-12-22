"""opencode's session records: which zmx session an opencode session belongs to.

opencode 2.x runs its tools in a server that panes share, with the
environment of whichever pane started it, so a tool cannot tell its pane from
``ZMX_SESSION``. The TUI half of the plugin runs in the pane: each time it
shows an opencode session or posts into one, it runs ``opencode-record``,
which writes that session's record. The server half's ``zmx_peer_chat`` tool
then sends with ``send --opencode-session <id>``, and the record names the
zmx session to send from, with the environment the router needs to find it.

Layout under the mail root::

    <root>/opencode-sessions/<opencode session id>   JSON: {"session", "env", "written"}
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from pathlib import Path

from .common import ZpcError, check_token
from .mailbox import _private_dir

RECORDS = "opencode-sessions"
# A record no pane refreshed for this long belongs to a session nobody shows.
RECORD_TTL = 30 * 86400
# The environment that tells the router where the pane's zmx session lives:
# the zmx folder and binary the pane uses, and a second folder to list.
RECORD_ENV = ("ZMX_DIR", "ZPC_ZMX", "ZPC_ZMX_EXTRA", "PATH")
# The names that choose which zmx folders the router lists: a pane that had
# none of one must not inherit the service's value of it.
ROUTE_ENV = ("ZMX_DIR", "ZPC_ZMX", "ZPC_ZMX_EXTRA")


def _records(root: Path) -> Path:
    return _private_dir(root / RECORDS)


def write_record(
    root: Path,
    opencode_session: str,
    zmx_session: str,
    env: Mapping[str, str],
    now: Callable[[], float] = time.time,
) -> Path:
    """Write the record of ``opencode_session``; return its path.

    The record is written whole and renamed into place, so a reader never
    sees half of one. Records older than ``RECORD_TTL`` are removed.

    Args:
        root: The mail root.
        opencode_session: The opencode session id.
        zmx_session: The zmx session of the pane that shows it.
        env: The environment to keep; only ``RECORD_ENV`` names are kept.
        now: The wall clock, overridable for tests.
    """
    check_token(opencode_session, "opencode session id")
    check_token(zmx_session, "session name")
    records = _records(root)
    prune(records, now())
    body = {
        "session": zmx_session,
        "env": {k: env[k] for k in RECORD_ENV if env.get(k)},
        "written": now(),
    }
    path = records / opencode_session
    tmp = records / f".{opencode_session}.{os.getpid()}.part"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(body, f)
    os.replace(tmp, path)
    return path


def read_record(root: Path, ids: Sequence[str]) -> tuple[str, dict[str, str]]:
    """Return the zmx session and environment of the first id that has a record.

    ``ids`` lists the calling opencode session first, then its parents, so a
    subagent's session sends from the pane that shows its parent.

    Raises:
        ZpcError: When no id has a readable record (1); nothing is sent then.
    """
    records = _records(root)
    for opencode_session in ids:
        check_token(opencode_session, "opencode session id")
        try:
            body = json.loads((records / opencode_session).read_text(encoding="utf-8"))
            session, env = body["session"], body["env"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if not isinstance(session, str) or not isinstance(env, dict):
            continue
        check_token(session, "session name")
        return session, {
            k: v for k, v in env.items() if k in RECORD_ENV and isinstance(v, str)
        }
    raise ZpcError(
        "no zmx session shows this opencode session (its TUI plugin is not "
        "loaded, or opencode runs outside a registered pane); nothing was sent"
    )


def apply_record_env(env: Mapping[str, str], environ: MutableMapping[str, str]) -> None:
    """Make ``environ`` the pane's for the router: the record's values win.

    A ``ROUTE_ENV`` name the record lacks is removed, so the shared service's
    own value of it (from whichever pane started the service) is not used.
    ``PATH`` is replaced only when the record has one.
    """
    for name in ROUTE_ENV:
        if name not in env:
            environ.pop(name, None)
    environ.update(env)


def prune(records: Path, now: float) -> None:
    """Remove the records of ``records`` older than ``RECORD_TTL``."""
    for path in records.iterdir():
        try:
            if now - path.stat().st_mtime > RECORD_TTL:
                path.unlink()
        except OSError:
            pass
