"""The implementer launchers refuse a second agent on one working tree and cannot push.

AGENTS rules 13 and 14. The shell test starts each launcher with a stub ``claude`` (no real
agent runs): a second start must refuse, ``git push`` inside the child must fail, and the deny
rules must be on the child's command line.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_implementer_launchers_lock_the_tree_and_cannot_push() -> None:
    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "dev" / "test_implementer_guard.sh")],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ok: deepseek_implementer.sh" in result.stdout
    assert "ok: claude_implementer.sh" in result.stdout
