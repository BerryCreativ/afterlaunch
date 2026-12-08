"""Pure functions: classify a token and summarise a cohort. No network here."""
import math

TRADED_MIN_USD = 100.0        # 24h volume at or above this counts as "still trading"
LIQUID_MIN_USD = 10_000.0     # total liquidity across all of the token's pools
MCAP_MIN_USD = 100_000.0
TOKEN_2022 = "TokenzQdBNbLqP5VEhdkAS6EPFLC1tNjSXSsCN6EXd5S"


def num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def wilson(k, n, z=1.96):
    """95% Wilson score interval for k successes out of n. Returns (lo, hi) as fractions."""
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    lo, hi = max(0.0, c - h), min(1.0, c + h)
    # exact ends at k=0 and k=n (the formula leaves float dust there)
    return (0.0 if k == 0 else min(lo, p), 1.0 if k == n else max(hi, p))


def classify(tok):
    """tok: dict with volume_h24, reserve_usd, mcap_usd, graduated (True/False/None)."""
    vol = num(tok.get("volume_h24")) or 0.0
    res = num(tok.get("reserve_usd")) or 0.0
    mc = num(tok.get("mcap_usd")) or 0.0
    return {
        "traded": vol >= TRADED_MIN_USD,
        "liquid": res >= LIQUID_MIN_USD,
        "mcap100k": mc >= MCAP_MIN_USD,
        "graduated": tok.get("graduated"),
    }


def median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def share(flags, key):
    vals = [f[key] for f in flags if f[key] is not None]
    k, n = sum(1 for v in vals if v), len(vals)
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "p": (k / n if n else None), "lo": lo, "hi": hi}


def summarise(tokens):
    flags = [classify(t) for t in tokens]
    out = {"n": len(tokens)}
    for key in ("traded", "liquid", "mcap100k", "graduated"):
        out[key] = share(flags, key)
    out["median_reserve_usd"] = median([num(t.get("reserve_usd")) for t in tokens])
    out["median_volume_h24"] = median([num(t.get("volume_h24")) for t in tokens])
    out["median_grad_minutes"] = median([t.get("grad_minutes") for t in tokens if t.get("graduated")])
    mints = [t for t in tokens if t.get("mint")]
    out["mint_checked"] = len(mints)
    for key in ("mint_authority_revoked", "freeze_authority_revoked", "token_2022"):
        vals = [t["mint"][key] for t in mints if t["mint"].get(key) is not None]
        out[key] = (sum(1 for v in vals if v) / len(vals)) if vals else None
    return out


def parse_mint(acct):
    """acct: one entry of getMultipleAccounts(jsonParsed). Returns flags or None."""
    if not acct:
        return None
    owner = acct.get("owner", "")
    data = acct.get("data")
    if not isinstance(data, dict):
        return None
    info = (data.get("parsed") or {}).get("info") or {}
    if (data.get("parsed") or {}).get("type") != "mint":
        return None
    return {
        "mint_authority_revoked": info.get("mintAuthority") is None,
        "freeze_authority_revoked": info.get("freezeAuthority") is None,
        "token_2022": owner == TOKEN_2022,
        "decimals": info.get("decimals"),
    }
