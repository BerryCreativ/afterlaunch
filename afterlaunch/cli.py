import argparse
import json
import os
import sys
from datetime import datetime, timezone

from .config import load_settings
from .fetch import FetchError
from .launchpads import LABELS
from .note import pct, write_note
from .pipeline import collect, save_cohort, track

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def table(rep):
    ages = rep["ages"]
    head = f"{'Launchpad':<20}" + "".join(f"{'day ' + str(a):>16}" for a in ages)
    print("Share of sampled tokens still trading (24h volume >= $%d); n in brackets" % rep["thresholds"]["traded_min_usd"])
    print(head)
    rows = list(rep["cells"].items()) + [("all", {str(a): rep["all"][str(a)] for a in ages})]
    for dex, by_age in rows:
        cells = []
        for a in ages:
            c = by_age.get(str(a), {})
            cells.append(f"{pct(c.get('traded', {}).get('p'))} [{c.get('n', 0)}]" if c.get("n") else "-")
        print(f"{LABELS.get(dex, 'All launchpads'):<20}" + "".join(f"{x:>16}" for x in cells))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="afterlaunch", description="Launch survival on Solana, by launchpad.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect", help="sample cohorts and write the dashboard data")
    c.add_argument("--preset", choices=["small", "full"], default=None,
                   help="small = 2 launchpads x 2 ages (runs offline in mock mode); full = every launchpad and age")
    c.add_argument("--mode", choices=["mock", "live"], default=None)
    c.add_argument("--out", default=None)
    c.add_argument("--record", action="store_true", help="save responses to fixtures/ for offline replay")
    c.add_argument("--no-mints", action="store_true", help="skip the Solana mint-account check")
    t = sub.add_parser("track", help="re-check the tokens of an earlier cohort file")
    t.add_argument("cohort")
    t.add_argument("--mode", choices=["mock", "live"], default=None)
    t.add_argument("--out", default=os.path.join(ROOT, "docs", "data", "tracking.json"))
    a = ap.parse_args(argv)
    s = load_settings(a.mode)
    try:
        if a.cmd == "collect":
            preset = a.preset or ("full" if s.mode == "live" else "small")
            out = a.out or os.path.join(ROOT, "docs", "data", "latest.json" if preset == "full" else "sample.json")
            rep, cohort = collect(s, preset, record=a.record, with_mints=not a.no_mints)
            rep["note"] = write_note(rep)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "w", encoding="utf-8") as fh:
                json.dump(rep, fh, indent=1)
            if preset == "full" and s.mode == "live":
                day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                save_cohort(cohort, os.path.join(ROOT, "docs", "data", "cohorts", day + ".json"))
            table(rep)
            print("\n" + rep["note"])
            print(f"\nwrote {os.path.relpath(out)} ({rep['tokens_sampled']} tokens, mode {s.mode}, requests {rep['requests']})")
        else:
            res = track(s, a.cohort)
            hist = []
            if os.path.exists(a.out):
                with open(a.out, encoding="utf-8") as fh:
                    hist = json.load(fh)
            hist.append(res)
            with open(a.out, "w", encoding="utf-8") as fh:
                json.dump(hist, fh, indent=1)
            print(f"tracked {a.cohort}: {sum(c['n'] for d in res['cells'].values() for c in d.values())} tokens -> {a.out}")
    except FetchError as e:
        print("error:", s.redact(e), file=sys.stderr)
        return 2
    return 0
