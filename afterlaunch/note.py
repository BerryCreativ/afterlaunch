"""Plain-English summary written from the numbers, so the dashboard says what they mean."""
from .launchpads import LABELS

MIN_N = 30


def pct(x, digits=1):
    return "n/a" if x is None else f"{100 * x:.{digits}f}%"


def write_note(rep):
    ages = rep["ages"]
    last = str(max(ages))
    first = str(min(ages))
    lines = []
    pooled = rep["all"].get(last, {})
    if pooled.get("n"):
        t = pooled["traded"]
        lines.append(f"Across {pooled['n']} comparable sampled tokens launched {last} days ago, {pct(t['p'])} still traded at least "
                     f"${rep['thresholds']['traded_min_usd']:,.0f} in the last 24 hours (95% range {pct(t['lo'])} to {pct(t['hi'])}), "
                     f"and {pct(pooled['liquid']['p'])} held ${rep['thresholds']['liquid_min_usd']:,.0f} or more of liquidity.")
        p1 = rep["all"].get(first, {})
        if p1.get("n") and p1["traded"]["p"] and t["p"] is not None:
            lines.append(f"For tokens {first} day old the same share is {pct(p1['traded']['p'])}, so most launches stop trading within a day or two.")
    ranked = []
    for dex, by_age in rep["cells"].items():
        c = by_age.get(last)
        if c and c["n"] >= MIN_N and c["traded"]["p"] is not None and not c.get("survivor_biased"):
            ranked.append((c["traded"]["p"], dex, c))
    ranked.sort(reverse=True)
    if len(ranked) >= 2 and ranked[0][0] > ranked[-1][0]:
        hi, lo = ranked[0], ranked[-1]
        lines.append(f"By launchpad, {LABELS.get(hi[1], hi[1])} keeps the most tokens alive at day {last} ({pct(hi[0])} of {hi[2]['n']}), "
                     f"and {LABELS.get(lo[1], lo[1])} the fewest ({pct(lo[0])} of {lo[2]['n']}).")
        if hi[2]["traded"]["lo"] is not None and lo[2]["traded"]["hi"] is not None and hi[2]["traded"]["lo"] <= lo[2]["traded"]["hi"]:
            lines.append("Their 95% ranges overlap, so treat that gap as a hint, not a ranking.")
    grads = []
    for dex, c in rep["cells"].items():
        x = c.get(last)
        if x and x["graduated"]["n"] >= MIN_N and x["graduated"]["p"] is not None and not x.get("survivor_biased"):
            grads.append((x["graduated"]["p"], dex, x))
    grads.sort(reverse=True)
    if grads:
        g, dex, x = grads[0]
        name = LABELS.get(dex, dex)
        if g >= 0.5 and (x["liquid"]["p"] or 0) < 0.2:
            mins = x.get("median_grad_minutes")
            when = (f" a median of {mins:.0f} minute{'s' if round(mins) != 1 else ''} after the pool opened" if mins is not None else "")
            lines.append(f"Graduation is a poor signal on {name}: {pct(g)} of its day-{last} tokens are marked graduated,{when}, "
                         f"yet only {pct(x['liquid']['p'])} hold ${rep['thresholds']['liquid_min_usd']:,.0f} of liquidity, so many curves there are set to complete almost at once.")
            rest = [r for r in grads[1:] if r[0] < 0.5]
            if rest and rest[0][0] > 0:
                lines.append(f"The next highest graduation rate is {LABELS.get(rest[0][1], rest[0][1])} at {pct(rest[0][0])}.")
            elif rest:
                lines.append("None of the other launchpads' sampled tokens graduated.")
        elif g == 0:
            lines.append(f"None of the sampled day-{last} tokens graduated off its bonding curve.")
        else:
            lines.append(f"Graduation off the bonding curve is rare: the highest rate in the sample is {name} at {pct(g)}.")
    biased = sorted({LABELS.get(d, d) for d, c in rep["cells"].items() for a, x in c.items() if x.get("survivor_biased")})
    if biased:
        lines.append("Older cohorts for " + ", ".join(biased) + " came back with far fewer pools than their day-1 cohort, "
                     "which points to delisted dead pools, so those cells are left out of the comparison and the all-launchpad totals.")
    thin = [LABELS.get(d, d) for d, c in rep["cells"].items() if all((c.get(str(a)) or {}).get("n", 0) < MIN_N for a in ages)]
    if thin:
        lines.append("Too few launches to judge: " + ", ".join(thin) + ".")
    return " ".join(lines)
