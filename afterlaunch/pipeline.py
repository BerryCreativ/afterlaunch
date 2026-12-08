"""Collect launch cohorts from CoinGecko's onchain API, enrich them with token data and Solana mint accounts,
and summarise survival by launchpad and age."""
import json
import os
from datetime import datetime, timezone

from .fetch import FetchError, Fetcher
from .launchpads import LABELS, PRESETS
from .metrics import TRADED_MIN_USD, LIQUID_MIN_USD, MCAP_MIN_USD, num, parse_mint, summarise

QUOTES = {"So11111111111111111111111111111111111111112", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
          "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"}
PAGE = 20


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slice_hours(age_days, slices):
    step = max(1, 24 // slices)
    return [24 * age_days + step * i for i in range(slices)]


def sample_cohort(f, dex, age, slices):
    """Newest page of pools in each one-hour slice of the cohort window. Returns (pools, completeness)."""
    pools, full = [], 0
    for h in slice_hours(age, slices):
        data, _ = f.get("coingecko", "/pools/megafilter", {
            "networks": "solana", "dexes": dex, "sort": "pool_created_at_desc", "page": 1,
            "pool_created_hour_min": h, "pool_created_hour_max": h + 1})
        rows = data.get("data") or []
        full += len(rows) >= PAGE
        for x in rows:
            a = x.get("attributes", {})
            base = (x.get("relationships", {}).get("base_token", {}).get("data", {}).get("id") or "").split("_", 1)[-1]
            if not base or base in QUOTES:
                continue
            pools.append({"pool": a.get("address"), "token": base, "pool_created_at": a.get("pool_created_at"),
                          "pool_reserve_usd": num(a.get("reserve_in_usd"))})
    return pools, {"slices": slices, "full_slices": full, "pools": len(pools)}


def enrich_tokens(f, addrs):
    out = {}
    addrs = list(dict.fromkeys(addrs))
    for i in range(0, len(addrs), 30):
        batch = addrs[i:i + 30]
        data, _ = f.get("coingecko", "/networks/solana/tokens/multi/" + ",".join(batch))
        for x in data.get("data") or []:
            a = x.get("attributes", {})
            lp = a.get("launchpad_details")
            out[a.get("address")] = {
                "symbol": a.get("symbol"),
                "volume_h24": num((a.get("volume_usd") or {}).get("h24")),
                "reserve_usd": num(a.get("total_reserve_in_usd")),
                "mcap_usd": num(a.get("market_cap_usd")) or num(a.get("fdv_usd")),
                "graduated": (bool(lp.get("completed")) if isinstance(lp, dict) and lp.get("completed") is not None else None),
                "completed_at": (lp.get("completed_at") if isinstance(lp, dict) else None),
            }
    return out


def mint_accounts(f, addrs):
    out = {}
    addrs = list(dict.fromkeys(addrs))
    for i in range(0, len(addrs), 100):
        batch = addrs[i:i + 100]
        body = {"jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts",
                "params": [batch, {"encoding": "jsonParsed", "commitment": "confirmed"}]}
        try:
            data, _ = f.get("solana-rpc", "rpc", None, body)
        except FetchError:
            continue
        for addr, acct in zip(batch, ((data or {}).get("result") or {}).get("value") or []):
            m = parse_mint(acct)
            if m:
                out[addr] = m
    return out


def _ts(x):
    if not x:
        return None
    x = x.replace("Z", "").split(".")[0]
    try:
        return datetime.strptime(x, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def minutes_between(start, end):
    a, b = _ts(start), _ts(end)
    if not a or not b:
        return None
    return max(0.0, (b - a).total_seconds() / 60)


def build_tokens(pools, info, mints, dex, age):
    toks, seen = [], set()
    for p in pools:
        t = p["token"]
        if t in seen or t not in info:
            continue
        seen.add(t)
        rec = {"address": t, "launchpad": dex, "age_days": age, "pool_created_at": p["pool_created_at"]}
        rec.update(info[t])
        rec["grad_minutes"] = minutes_between(p["pool_created_at"], rec.pop("completed_at", None)) if rec.get("graduated") else None
        rec["mint"] = mints.get(t)
        toks.append(rec)
    return toks


def collect(settings, preset="small", record=False, with_mints=True):
    cfg = PRESETS[preset]
    f = Fetcher(settings, record=record)
    cells, completeness, cohort = {}, {}, []
    for dex in cfg["launchpads"]:
        for age in cfg["ages"]:
            pools, comp = sample_cohort(f, dex, age, cfg["slices"])
            info = enrich_tokens(f, [p["token"] for p in pools]) if pools else {}
            mints = mint_accounts(f, list(info)) if (with_mints and info) else {}
            toks = build_tokens(pools, info, mints, dex, age)
            cells.setdefault(dex, {})[str(age)] = summarise(toks)
            completeness.setdefault(dex, {})[str(age)] = comp
            cohort += toks
    tmp = {"cells": cells, "completeness": completeness}
    flag_survivor_bias(tmp)
    biased = {(d, a) for d, by in cells.items() for a, c in by.items() if c.get("survivor_biased")}
    pooled = {}
    for age in cfg["ages"]:
        pooled[str(age)] = summarise([t for t in cohort if t["age_days"] == age and (t["launchpad"], str(age)) not in biased])
    calls = {}
    for e in f.ledger:
        calls[e["source"]] = calls.get(e["source"], 0) + 1
    return {
        "generated_at": _now(), "mode": settings.mode, "preset": preset,
        "thresholds": {"traded_min_usd": TRADED_MIN_USD, "liquid_min_usd": LIQUID_MIN_USD, "mcap_min_usd": MCAP_MIN_USD},
        "launchpads": [{"id": d, "label": LABELS.get(d, d)} for d in cfg["launchpads"]],
        "ages": cfg["ages"], "slices_per_cohort": cfg["slices"],
        "cells": cells, "all": pooled, "completeness": completeness,
        "requests": calls, "tokens_sampled": len(cohort),
    }, cohort


def flag_survivor_bias(rep, ratio=0.5, from_age=4):
    """CoinGecko drops dead bonding-curve pools after a while. If an older cohort returns far fewer pools than the
    launchpad's youngest cohort, the cell likely holds survivors only, so mark it and keep it out of comparisons."""
    for dex, comp in rep["completeness"].items():
        ages = sorted(comp, key=int)
        base = comp[ages[0]]["pools"] if ages else 0
        for a in ages:
            cell = rep["cells"][dex][a]
            cell["survivor_biased"] = bool(base and int(a) >= from_age and comp[a]["pools"] < ratio * base)
    return rep


def save_cohort(cohort, path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    slim = [{"address": t["address"], "launchpad": t["launchpad"], "age_days": t["age_days"],
             "pool_created_at": t["pool_created_at"]} for t in cohort]
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(slim, fh)


def track(settings, cohort_path, record=False):
    """Re-check the same tokens from an earlier cohort file. Ages move forward with the calendar, so this
    follows each token instead of comparing different tokens at different ages."""
    with open(cohort_path, encoding="utf-8") as fh:
        cohort = json.load(fh)
    f = Fetcher(settings, record=record)
    info = enrich_tokens(f, [t["address"] for t in cohort])
    now = datetime.now(timezone.utc)
    rows = {}
    for t in cohort:
        created = datetime.strptime(t["pool_created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        rec = dict(t)
        rec["age_now_days"] = round((now - created).total_seconds() / 86400, 1)
        rec.update(info.get(t["address"], {"volume_h24": 0.0, "reserve_usd": 0.0, "mcap_usd": 0.0, "graduated": None}))
        rec.pop("completed_at", None)
        rows.setdefault(t["launchpad"], {}).setdefault(str(t["age_days"]), []).append(rec)
    out = {"checked_at": _now(), "cohort_file": os.path.basename(cohort_path), "cells": {}}
    for dex, by_age in rows.items():
        for age, toks in by_age.items():
            s = summarise(toks)
            s["median_age_now_days"] = sorted(r["age_now_days"] for r in toks)[len(toks) // 2]
            out["cells"].setdefault(dex, {})[age] = s
    return out
