"""Runs the small preset from recorded responses: no key, no network."""
import json
from afterlaunch.config import Settings
from afterlaunch.note import write_note
from afterlaunch.pipeline import collect


def test_mock_collect_matches_shipped_sample():
    rep, cohort = collect(Settings(mode="mock"), "small")
    assert rep["tokens_sampled"] == len(cohort) > 50
    for dex in ("pump-fun", "meteora-dbc"):
        for age in ("1", "5"):
            c = rep["cells"][dex][age]
            assert c["n"] > 0
            for k in ("traded", "liquid", "graduated"):
                if c[k]["p"] is not None:
                    assert c[k]["lo"] <= c[k]["p"] <= c[k]["hi"]
    shipped = json.load(open("docs/data/sample.json"))
    assert shipped["cells"] == rep["cells"]
    note = write_note(rep)
    assert "launched 5 days ago" in note


def test_mints_checked_on_solana():
    rep, _ = collect(Settings(mode="mock"), "small")
    c = rep["cells"]["pump-fun"]["1"]
    assert c["mint_checked"] > 0 and c["mint_authority_revoked"] is not None
