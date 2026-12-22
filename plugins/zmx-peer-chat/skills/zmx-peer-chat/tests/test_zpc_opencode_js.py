"""opencode's two plugin halves, through Node's test runner; skipped without node.

The tests themselves are in ``opencode/tests/zmx-peer-chat.test.mjs``; they use
a fake opencode context and a fake ``zmx-peer-chat`` script.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

TESTS = (
    Path(__file__).resolve().parents[3]
    / "opencode"
    / "tests"
    / "zmx-peer-chat.test.mjs"
)


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_the_opencode_plugin_halves_pass_their_node_tests() -> None:
    done = subprocess.run(
        ["node", "--test", str(TESTS)], capture_output=True, text=True, timeout=120
    )
    assert done.returncode == 0, done.stdout[-4000:] + done.stderr[-2000:]
