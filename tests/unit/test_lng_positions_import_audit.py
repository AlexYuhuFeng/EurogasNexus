"""Audit of the LNG positions import (application/lng_positions_import.py)."""

from __future__ import annotations

from datetime import timedelta

from tests.unit.test_lng_positions_import import ETRM, NOW, _load, _session

# The ETRM restates the energy only: no ETA column.
ETRM_ENERGY = (
    "cargo_id,vessel_name,status,load_port,energy_gwh,book_id\n"
    "SAB-0420,Aurora,laden,Sabine Pass,1125,lng-nwe\n"
)


def _kpler(eta: str) -> str:
    return (
        "cargo_id,vessel_name,status,load_port,eta\n"
        f"SAB-0420,Aurora,laden,Sabine Pass,{eta}\n"
    )


def test_an_eta_disagreement_names_the_source_of_the_eta_it_replaces(tmp_path) -> None:
    """An ETRM file without an ETA made the next feed ETA read as overwriting the ETRM's,
    though the ETA it replaced was the feed's own."""

    with _session(tmp_path) as session:
        _load(session, ETRM, "ETRM", NOW - timedelta(days=3))
        first = _load(session, _kpler("2026-12-08T18:00:00Z"), "KPLER", NOW - timedelta(days=2))
        assert [d["eta_before_source"] for d in first["eta_disagreements"]] == ["ETRM"]
        _load(session, ETRM_ENERGY, "ETRM", NOW - timedelta(days=1))
        again = _load(session, _kpler("2026-12-09T06:00:00Z"), "KPLER", NOW)
        assert again["eta_disagreements"] == []
