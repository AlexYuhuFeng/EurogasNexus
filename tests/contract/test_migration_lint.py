"""Alembic migration lint: one head, a downgrade everywhere, and guarded destruction.

1. The revisions form one linear chain with a single head (two heads mean two branches that
   were never merged, and ``alembic upgrade head`` refuses).
2. Every migration defines ``downgrade()``. A downgrade that does nothing is declared
   ``no-op``; one that cannot undo is declared ``irreversible`` and raises.
3. A migration that drops a table or column in ``upgrade()`` destroys records: it is declared
   ``irreversible`` or ``conditional`` and its downgrade raises.
4. From ``GUARD_FROM_REVISION`` on, a downgrade that drops a table or column refuses while it
   holds rows (it raises, as the 0101/0102 guards do): user records are decision evidence and
   a downgrade must not delete them silently. Older migrations are not rewritten; their
   unguarded downgrades are counted below.

Reversibility declarations themselves are checked by ``test_migration_reversibility.py``.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSIONS = ROOT / "alembic" / "versions"
MIGRATIONS = sorted(VERSIONS.glob("*.py"))

GUARD_FROM_REVISION = "0101_regas_auction_cases"

#: Older downgrades that drop tables or columns without a guard (they predate the rule).
UNGUARDED_BEFORE_THE_RULE = 82

#: Upgrades that drop a table although declared reversible. revision -> reason.
UPGRADE_DROP_EXCEPTIONS: dict[str, str] = {
    "0016_drop_business_ontology_terms": "the dropped table held seeded reference terms, not "
    "user records; the downgrade recreates it empty",
}

DROP = re.compile(r"\b(?:op|batch_op|batch)\.(drop_table|drop_column)\(")


def _module(path: Path) -> tuple[str, ast.Module, dict[str, object]]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    values: dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            target, value = node.targets[0].id, node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
            target, value = node.target.id, node.value
        else:
            continue
        try:
            values[target] = ast.literal_eval(value)
        except ValueError:
            values[target] = None
    return source, tree, values


def _function(tree: ast.Module, name: str) -> ast.FunctionDef | None:
    return next(
        (node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name),
        None,
    )


def _guarded(source: str, function: ast.FunctionDef) -> bool:
    """The function raises itself or calls a module helper that raises (``_refusal``)."""

    if any(isinstance(node, ast.Raise) for node in ast.walk(function)):
        return True
    return "_refusal(" in (ast.get_source_segment(source, function) or "")


def test_the_revisions_form_one_chain_with_a_single_head() -> None:
    revisions: dict[str, object] = {}
    for path in MIGRATIONS:
        _source, _tree, values = _module(path)
        assert isinstance(values.get("revision"), str), f"{path.name}: no revision id"
        revisions[values["revision"]] = values.get("down_revision")
    roots = [rev for rev, down in revisions.items() if down is None]
    assert len(roots) == 1, f"more than one base revision: {roots}"
    parents = [down for down in revisions.values() if down is not None]
    assert all(isinstance(down, str) for down in parents), "a merge revision needs review"
    missing = sorted(down for down in parents if down not in revisions)
    assert not missing, f"down_revision names a revision that does not exist: {missing}"
    heads = sorted(set(revisions) - set(parents))
    assert len(heads) == 1, (
        f"Alembic has {len(heads)} heads {heads}: two migrations name the same parent; chain "
        "the newer one after the other"
    )
    assert len(parents) == len(set(parents)), "two migrations share a parent"


def test_every_migration_has_a_downgrade_or_an_explicit_refusal() -> None:
    problems: list[str] = []
    for path in MIGRATIONS:
        source, tree, values = _module(path)
        downgrade = _function(tree, "downgrade")
        if downgrade is None:
            problems.append(f"{path.name}: no downgrade()")
            continue
        body = [
            node
            for node in downgrade.body
            if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant))
        ]
        empty = all(isinstance(node, ast.Pass) for node in body)
        declared = values.get("reversibility")
        if empty and declared != "no-op":
            problems.append(f"{path.name}: downgrade() does nothing but is declared {declared}")
        if declared == "irreversible" and not _guarded(source, downgrade):
            problems.append(f"{path.name}: declared irreversible but downgrade() does not refuse")
    assert not problems, problems


def test_an_upgrade_that_drops_records_is_declared_and_refuses_to_go_back() -> None:
    problems: list[str] = []
    for path in MIGRATIONS:
        source, tree, values = _module(path)
        upgrade = _function(tree, "upgrade")
        downgrade = _function(tree, "downgrade")
        assert upgrade is not None and downgrade is not None, path.name
        if not DROP.search(ast.get_source_segment(source, upgrade) or ""):
            continue
        if path.stem in UPGRADE_DROP_EXCEPTIONS:
            continue
        if values.get("reversibility") not in {"irreversible", "conditional"}:
            problems.append(f"{path.name}: drops in upgrade() but is declared reversible")
        if not _guarded(source, downgrade):
            problems.append(f"{path.name}: drops in upgrade() but downgrade() does not refuse")
    assert not problems, problems


def test_a_downgrade_that_drops_user_records_refuses_while_rows_are_held() -> None:
    unguarded_old = 0
    problems: list[str] = []
    for path in MIGRATIONS:
        source, tree, _values = _module(path)
        downgrade = _function(tree, "downgrade")
        assert downgrade is not None, path.name
        if not DROP.search(ast.get_source_segment(source, downgrade) or ""):
            continue
        if _guarded(source, downgrade):
            continue
        if path.stem < GUARD_FROM_REVISION:
            unguarded_old += 1
        else:
            problems.append(path.name)
    assert not problems, (
        "A downgrade that drops a table or column deletes the records in it: it refuses while "
        "rows are held (raise, as 0101/0102 do), so going back means restoring a backup. "
        f"Unguarded: {problems}"
    )
    assert unguarded_old == UNGUARDED_BEFORE_THE_RULE, (
        f"{unguarded_old} unguarded downgrades before {GUARD_FROM_REVISION}; old migrations are "
        "not rewritten, so the count only changes when one is removed: update it"
    )
