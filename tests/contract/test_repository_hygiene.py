"""Repository hygiene: no legacy agent hand-off files or text."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_repository_has_no_legacy_handoff_surface() -> None:
    legacy_prefix = "CLAU" + "DE_CODE"
    forbidden_names = [
        f"{legacy_prefix}_START_HERE.md",
        f"{legacy_prefix}_DELIVERY_BRIEF.md",
        f"{legacy_prefix}_EXECUTION_PLAYBOOK.md",
        f"{legacy_prefix}_GOAL_MODE.md",
        f"{legacy_prefix}_IMPLEMENTATION_DIRECTIVES.md",
        f"{legacy_prefix}_MASTER_EXECUTION_INDEX.md",
        f"{legacy_prefix}_START_PROMPTS.md",
        "OFFLINE_" + legacy_prefix + "_GUIDE.md",
        "WORKTREE" + "_HANDOFF.md",
    ]

    # One walk that skips scratch and vendored trees. ``ROOT.rglob`` also descended into
    # ``.tmp_work``, where parallel tests create and delete directories, and failed with
    # FileNotFoundError when one vanished mid-walk (twice in the pre-push gate, 2026-12-03).
    skipped = {".git", ".tmp_work", "node_modules", "target", "dist", "__pycache__"}
    found: list[str] = []
    for _directory, subdirectories, files in os.walk(ROOT):
        subdirectories[:] = [name for name in subdirectories if name not in skipped]
        found.extend(name for name in files if name in forbidden_names)
    assert not found

    searchable = [ROOT / "README.md", ROOT / "PROJECT_DIRECTORY.md", ROOT / "docs", ROOT / "data"]
    matches: list[str] = []
    for target in searchable:
        if not target.exists():
            continue
        files = [target] if target.is_file() else target.rglob("*.md")
        for file_path in files:
            if "node_modules" in file_path.parts:
                continue
            content = file_path.read_text(encoding="utf-8")
            lowered = content.lower()
            if "clau" + "de code" in lowered or legacy_prefix in content:
                matches.append(str(file_path.relative_to(ROOT)))

    assert matches == []
