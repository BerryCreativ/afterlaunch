import math
from afterlaunch.metrics import classify, parse_mint, summarise, wilson, median, TOKEN_2022
from afterlaunch.pipeline import slice_hours, build_tokens


def test_wilson_bounds():
    lo, hi = wilson(0, 50)
    assert lo == 0.0 and 0.06 < hi < 0.08
    lo, hi = wilson(50, 50)
    assert hi == 1.0 and 0.92 < lo < 0.94
    lo, hi = wilson(10, 100)
    assert lo < 0.10 < hi
    assert wilson(0, 0) == (None, None)


def test_classify_thresholds():
    c = classify({"volume_h24": 100, "reserve_usd": 9999.9, "mcap_usd": "100000", "graduated": None})
    assert c == {"traded": True, "liquid": False, "mcap100k": True, "graduated": None}
    c = classify({"volume_h24": None, "reserve_usd": "nan", "mcap_usd": None, "graduated": False})
    assert not c["traded"] and not c["liquid"] and c["graduated"] is False


def test_summarise_skips_unknown_graduation():
    toks = [{"volume_h24": 500, "reserve_usd": 20000, "mcap_usd": 0, "graduated": True},
            {"volume_h24": 0, "reserve_usd": 10, "mcap_usd": 0, "graduated": None},
            {"volume_h24": 0, "reserve_usd": 10, "mcap_usd": 0, "graduated": False}]
    s = summarise(toks)
    assert s["n"] == 3
    assert s["traded"]["k"] == 1 and s["traded"]["n"] == 3
    assert s["graduated"]["n"] == 2 and s["graduated"]["p"] == 0.5
    assert s["median_reserve_usd"] == 10


def test_median():
    assert median([3, None, 1, 2]) == 2
    assert median([1, 2, 3, 4]) == 2.5
    assert median([]) is None


def test_parse_mint():
    acct = {"owner": TOKEN_2022, "data": {"parsed": {"type": "mint", "info": {"mintAuthority": None, "freezeAuthority": "X", "decimals": 6}}}}
    m = parse_mint(acct)
    assert m["mint_authority_revoked"] and not m["freeze_authority_revoked"] and m["token_2022"]
    assert parse_mint(None) is None
    assert parse_mint({"owner": "x", "data": ["base64", "base64"]}) is None


def test_slice_hours_cover_window():
    hs = slice_hours(7, 12)
    assert hs[0] == 168 and hs[-1] == 190 and len(hs) == 12
    assert slice_hours(1, 2) == [24, 36]


def test_build_tokens_dedupes_and_needs_info():
    pools = [{"token": "A", "pool_created_at": "t"}, {"token": "A", "pool_created_at": "t"}, {"token": "B", "pool_created_at": "t"}]
    toks = build_tokens(pools, {"A": {"volume_h24": 1}}, {}, "pump-fun", 1)
    assert [t["address"] for t in toks] == ["A"]


def test_flag_survivor_bias():
    from afterlaunch.pipeline import flag_survivor_bias
    rep = {"completeness": {"x": {"1": {"pools": 200}, "5": {"pools": 150}, "7": {"pools": 30}}},
           "cells": {"x": {"1": {}, "5": {}, "7": {}}}}
    flag_survivor_bias(rep)
    assert [rep["cells"]["x"][a]["survivor_biased"] for a in ("1", "5", "7")] == [False, False, True]
