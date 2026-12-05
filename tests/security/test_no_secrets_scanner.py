"""The repository secret scan (scripts/ci/check_no_secrets.py, AGENTS rule 12)."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "ci" / "check_no_secrets.py"

_spec = importlib.util.spec_from_file_location("check_no_secrets", SCRIPT)
assert _spec and _spec.loader
scanner = importlib.util.module_from_spec(_spec)
sys.modules["check_no_secrets"] = scanner
_spec.loader.exec_module(scanner)

# Fake values, assembled so the literal text of this file holds none of them whole.
FAKE_DEEPSEEK = "sk-" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6"
FAKE_AWS = "AKIA" + "Q7XZ2M4N6P8R0T3V"
FAKE_GITHUB = "ghp_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
FAKE_HEADER = "-----BEGIN " + "RSA PRIVATE KEY-----"


def test_known_prefixes_and_private_keys_are_found() -> None:
    assert list(scanner.findings_in_line(f'DEEPSEEK = "{FAKE_DEEPSEEK}"'))
    assert list(scanner.findings_in_line(f"aws_access_key_id = {FAKE_AWS}"))
    assert list(scanner.findings_in_line(f"token: {FAKE_GITHUB}"))
    assert list(scanner.findings_in_line(FAKE_HEADER))


def test_a_high_entropy_value_assigned_to_a_secret_name_is_found() -> None:
    line = 'EUROGAS_NEXUS_SECRET_KEY = "' + "Zq8vR2kLm9Tx4Wp7Hs1Nd6Bf3Gj0Yc5Ae" + '"'
    assert list(scanner.findings_in_line(line)) == [
        "high-entropy value assigned to EUROGAS_NEXUS_SECRET_KEY"
    ]
    unquoted = "DEEPSEEK_API_KEY=" + "Zq8vR2kLm9Tx4Wp7Hs1Nd6Bf3Gj0Yc5AeQ"
    assert list(scanner.findings_in_line(unquoted)) == [
        "high-entropy value assigned to DEEPSEEK_API_KEY"
    ]


def test_readable_and_placeholder_values_pass() -> None:
    for line in (
        'PUBLIC_API_TOKEN = "fixture-public-api-token"',
        'API_KEY = "your-api-key-goes-here-please"',
        'DEEPSEEK_API_KEY = "${DEEPSEEK_API_KEY:-unset-in-this-shell}"',
        'password = os.environ["EUROGAS_NEXUS_DB_PASSWORD_FROM_ENV"]',
        f'DEEPSEEK = "{FAKE_DEEPSEEK}"  # secret-scan: allow',
    ):
        assert list(scanner.findings_in_line(line)) == [], line


def test_scan_lines_names_the_file_and_line() -> None:
    assert scanner.scan_lines("a.env", [(3, f"KEY={FAKE_AWS}")]) == [
        "a.env:3: AWS access key"
    ]


def test_the_tracked_tree_is_clean() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT)], cwd=ROOT, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout + result.stderr
