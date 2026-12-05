#!/usr/bin/env python3
"""Refuse secrets in the repository (AGENTS rule 12).

Scans every tracked file (default), or only the lines added by a range of commits
(``--range BASE..HEAD``, what the pre-push hook passes for the commits being pushed). It looks
for private-key headers, well-known provider key prefixes, and high-entropy values assigned to
a name that ends in KEY, TOKEN, SECRET or PASSWORD. Test fixtures that hold made-up values are
listed in ``ALLOWED_PATHS`` with a reason; a single line can carry ``secret-scan: allow``.

Exit status: 0 when nothing is found, 1 with one line per finding otherwise.
"""

from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PRIVATE_KEY = re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----")

#: Provider key formats that are unambiguous on their own.
KNOWN_PREFIXES = {
    "AWS access key": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})\b"),
    "GitLab token": re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    "Google API key": re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    "Anthropic key": re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    "OpenAI-style key (OpenAI, DeepSeek)": re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}\b"),
    "Stripe live key": re.compile(r"\b[rs]k_live_[A-Za-z0-9]{20,}\b"),
}

ASSIGNMENT = re.compile(
    r"""(?ix)
    \b([A-Z0-9_]*(?:API_?KEY|ACCESS_?KEY|PRIVATE_?KEY|SECRET(?:_?KEY)?|TOKEN|PASSWORD|PASSWD))\b
    ["']?\s*(?::=|=|:)\s*
    (?:[A-Za-z_]+\()?          # an optional constructor, e.g. SecretStr(
    (?:["']([^"'\s]{20,})["']|([A-Za-z0-9+/_=-]{20,})(?=\s|$|[;,\]}]))
    """
)

#: Values that are obviously not a secret, even when long.
PLACEHOLDER = re.compile(
    r"(?i)example|placeholder|changeme|change-me|dummy|fake|test|sample|redacted|xxxx|\*\*\*|"
    r"\$\{|\{\{|<[a-z_-]+>|your[-_]|replace[-_]?me|not[-_]a[-_]secret"
)

ENTROPY_THRESHOLD = 3.5

#: Lower-case words joined by hyphens or underscores ("ci-integration-public-api-token"): a
#: readable fixture value, not a generated key.
WORDS = re.compile(r"^[a-z]+(?:[-_.][a-z0-9]+)+$")

#: Paths whose values are made-up test material. Path prefix -> reason.
ALLOWED_PATHS: dict[str, str] = {
    "scripts/ci/check_no_secrets.py": "the scanner's own patterns",
    "tests/security/test_no_secrets_scanner.py": "the scanner's test feeds it fake secrets",
    "scripts/ci/fixtures/release.env": "a CI-only key derived from a fixed string; it protects "
    "nothing (said in the file)",
    "tests/release/test_customer_initialization.py": "a generated Fernet key used only by tests",
    "tests/security/test_demo_profile.py": "the same test-only Fernet key",
    "tests/unit/test_preflight.py": "the same test-only Fernet key",
    "tests/unit/test_start_public_demo.py": "the same test-only Fernet key",
    "tests/release/test_deployment_roles.py": "a PEM header around the words 'preflight test "
    "fixture'",
    "tests/unit/test_small_desk_diagnostics.py": "a truncated PEM the diagnostics bundle must "
    "redact",
}

INLINE_ALLOW = "secret-scan: allow"

BINARY_SUFFIXES = frozenset(
    {".png", ".jpg", ".jpeg", ".gif", ".ico", ".icns", ".pdf", ".woff", ".woff2", ".ttf",
     ".otf", ".zip", ".gz", ".xlsx", ".docx", ".pptx", ".parquet", ".pyc", ".wasm", ".bin",
     ".webp", ".mp4", ".pbf", ".mbtiles", ".sqlite", ".db"}
)


def entropy(value: str) -> float:
    counts = {char: value.count(char) for char in set(value)}
    return -sum(n / len(value) * math.log2(n / len(value)) for n in counts.values())


def findings_in_line(line: str) -> Iterator[str]:
    if INLINE_ALLOW in line:
        return
    if PRIVATE_KEY.search(line):
        yield "private key header"
    for name, pattern in KNOWN_PREFIXES.items():
        match = pattern.search(line)
        if match and not PLACEHOLDER.search(match.group(0)):
            yield name
    for match in ASSIGNMENT.finditer(line):
        value = match.group(2) or match.group(3)
        if PLACEHOLDER.search(value) or WORDS.match(value) or entropy(value) < ENTROPY_THRESHOLD:
            continue
        # A reference to another variable, a path, a URL or a dotted name is not a value.
        if value.startswith(("os.", "env.", "process.", "http", "/", "./")) or value.count(".") > 2:
            continue
        yield f"high-entropy value assigned to {match.group(1)}"


def _allowed(path: str) -> bool:
    return any(path == prefix or path.startswith(prefix) for prefix in ALLOWED_PATHS)


def _scannable(path: str) -> bool:
    return Path(path).suffix.lower() not in BINARY_SUFFIXES and not _allowed(path)


def scan_lines(path: str, lines: Iterable[tuple[int, str]]) -> list[str]:
    out: list[str] = []
    for number, line in lines:
        for finding in findings_in_line(line):
            out.append(f"{path}:{number}: {finding}")
    return out


def scan_tracked() -> list[str]:
    paths = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode().split("\0")
    out: list[str] = []
    for path in filter(None, paths):
        if not _scannable(path):
            continue
        file = ROOT / path
        if not file.is_file() or file.stat().st_size > 5_000_000:
            continue
        try:
            text = file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        out.extend(scan_lines(path, enumerate(text.splitlines(), start=1)))
    return out


def scan_range(revision_range: str) -> list[str]:
    diff = subprocess.run(
        ["git", "log", "-p", "--no-color", "--unified=0", "--format=", revision_range],
        cwd=ROOT, capture_output=True, check=True,
    ).stdout.decode("utf-8", errors="replace")
    out: list[str] = []
    path = ""
    number = 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("@@"):
            match = re.search(r"\+(\d+)", line)
            number = int(match.group(1)) if match else 0
        elif line.startswith("+") and path and _scannable(path):
            out.extend(scan_lines(path, [(number, line[1:])]))
            number += 1
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--range", help="scan only the lines added by BASE..HEAD")
    args = parser.parse_args(argv)
    found = scan_range(args.range) if args.range else scan_tracked()
    for line in found:
        print(line)
    if found:
        print(
            "Secrets must never be committed (AGENTS rule 12): keep keys in the environment or a "
            "secret store. A made-up fixture value goes in ALLOWED_PATHS with a reason, or its "
            f"line carries '{INLINE_ALLOW}'.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
