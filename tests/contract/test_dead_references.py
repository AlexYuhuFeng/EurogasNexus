"""Dead references (scripts/ci/check_dead_references.py): a path named in a file must exist.

The code category (``docs/...md`` named in code, comments, docstrings and workflows) is gated;
the markdown category (backticked repository paths in ``.md`` files) is reported only until the
documentation pruning lands.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "ci" / "check_dead_references.py"

_spec = importlib.util.spec_from_file_location("check_dead_references", SCRIPT)
assert _spec and _spec.loader
checker = importlib.util.module_from_spec(_spec)
sys.modules["check_dead_references"] = checker
_spec.loader.exec_module(checker)


def test_a_reference_to_a_missing_document_is_found(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(checker, "ROOT", tmp_path)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "here.md").write_text("x", encoding="utf-8")
    (tmp_path / "a.py").write_text(
        "# see docs/here.md and docs/gone.md\n", encoding="utf-8"
    )
    (tmp_path / "b.md").write_text(
        "Run `scripts/ci/gone.py`, not `src/x/<name>.py`.\n", encoding="utf-8"
    )
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    assert checker.code_findings(["a.py"]) == ["a.py:1: docs/gone.md"]
    assert checker.markdown_findings(["b.md"]) == ["b.md:1: scripts/ci/gone.py"]


def test_no_code_names_a_missing_document() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--gate", "code", "--quiet"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
