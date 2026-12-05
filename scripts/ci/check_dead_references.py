#!/usr/bin/env python3
"""Dead references: a repository path named in text must exist.

Two categories:

* ``code``: a ``docs/...md`` path in a tracked non-Markdown file (a comment, docstring,
  string or workflow) must exist. A deleted document must not leave code pointing at it.
* ``markdown``: a backticked repository path in a tracked ``.md`` file (`` `src/x/y.py` ``,
  `` `scripts/ci/z.sh` ``) must exist. Paths with placeholders or globs are skipped.

``--gate`` names the categories whose findings fail the run (default: ``code``); the others
are reported only. Exit status: 1 when a gated category has a finding, else 0.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

TOP_LEVEL = (
    ".github", "alembic", "apps", "clients", "crates", "data", "deploy", "docs", "examples",
    "infra", "packages", "scripts", "src", "tests",
)
DOC_PATH = re.compile(r"(?<![\w./-])(docs/[A-Za-z0-9_.\-/]+?\.md)\b")
_TOPS = "|".join(re.escape(top) for top in TOP_LEVEL)
BACKTICKED = re.compile(rf"`((?:{_TOPS})/[^`\s]+)`")
PLACEHOLDER = re.compile(r"[*?<>{}$\[\]|]|\.\.\.|//|YYYY|NNNN|XXXX")
TEXT_SUFFIXES = (
    ".py", ".ts", ".tsx", ".js", ".mjs", ".rs", ".sh", ".yml", ".yaml", ".toml", ".json",
    ".css", ".html", ".txt", ".cfg", ".ini", ".sql", ".ps1",
)
#: Files whose job is to name paths that may not exist (fixtures, this checker's tests).
SKIP_FILES = frozenset(
    {"scripts/ci/check_dead_references.py", "tests/contract/test_dead_references.py"}
)


def tracked() -> list[str]:
    return subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.split()


def _exists(path: str) -> bool:
    candidate = path.rstrip(".,:;)").split("#", 1)[0].split("::", 1)[0]
    candidate = re.sub(r":[\d,-]+$", "", candidate)
    return (ROOT / candidate).exists()


def _not_ignored(findings: list[tuple[str, str]]) -> list[str]:
    """Drop references to Git-ignored locations (build output, local .env): they never exist
    in a checkout and are named on purpose."""

    if not findings:
        return []
    # A directory-only rule (``clients/*/dist/``) matches a path that does not exist only when
    # it is asked with its trailing slash, so each reference is asked both ways.
    asked = {name for _where, reference in findings for name in (reference, _as_dir(reference))}
    ignored = set(
        subprocess.run(
            ["git", "check-ignore", "--no-index", "--stdin"],
            cwd=ROOT,
            input="\n".join(sorted(asked)) + "\n",
            capture_output=True,
            text=True,
            check=False,
        ).stdout.split()
    )
    return [
        f"{where}: {reference}"
        for where, reference in findings
        if reference not in ignored and _as_dir(reference) not in ignored
    ]


def _as_dir(reference: str) -> str:
    return reference.rstrip("/") + "/"


def code_findings(files: list[str]) -> list[str]:
    found: list[tuple[str, str]] = []
    for path in files:
        if path in SKIP_FILES or not path.endswith(TEXT_SUFFIXES) or path.endswith("-lock.json"):
            continue
        try:
            text = (ROOT / path).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            for match in DOC_PATH.finditer(line):
                if not PLACEHOLDER.search(match.group(1)) and not _exists(match.group(1)):
                    found.append((f"{path}:{number}", match.group(1)))
    return _not_ignored(found)


def markdown_findings(files: list[str]) -> list[str]:
    found: list[tuple[str, str]] = []
    for path in files:
        if not path.endswith(".md"):
            continue
        text = (ROOT / path).read_text(encoding="utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), start=1):
            for match in BACKTICKED.finditer(line):
                reference = match.group(1)
                if not PLACEHOLDER.search(reference) and not _exists(reference):
                    found.append((f"{path}:{number}", reference))
    return _not_ignored(found)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gate", default="code", help="comma-separated: code, markdown")
    parser.add_argument("--quiet", action="store_true", help="print only gated findings")
    args = parser.parse_args(argv)
    gated = {name.strip() for name in args.gate.split(",") if name.strip()}
    files = tracked()
    results = {"code": code_findings(files), "markdown": markdown_findings(files)}
    failed = False
    for category, findings in results.items():
        gate = category in gated
        failed |= gate and bool(findings)
        label = "gated" if gate else "report only"
        print(f"{category} ({label}): {len(findings)} dead reference(s)")
        if gate or not args.quiet:
            for finding in findings:
                print(f"  {finding}")
    if failed:
        print(
            "A path named in a tracked file must exist: a moved or deleted file leaves the "
            "reference pointing nowhere. Fix the path or remove the reference.",
            file=sys.stderr,
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
