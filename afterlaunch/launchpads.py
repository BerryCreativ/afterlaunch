"""Launchpads as CoinGecko onchain DEX ids on Solana."""
LAUNCHPADS = [
    ("pump-fun", "Pump.fun"),
    ("letsbonk-fun", "LetsBonk.fun"),
    ("raydium-launchlab", "Raydium LaunchLab"),
    ("meteora-dbc", "Meteora DBC"),
    ("bags-fm", "Bags"),
    ("boop-fun", "Boop"),
    ("moonit", "Moonit"),
    ("heaven", "Heaven"),
]
AGES_DAYS = [1, 2, 3, 4, 5]          # cohort = tokens whose launch pool is this many days old
SLICES_PER_DAY = 12                  # one-hour slices sampled per 24-hour cohort window (every 2 hours)

PRESETS = {
    "full": {"launchpads": [l[0] for l in LAUNCHPADS], "ages": AGES_DAYS, "slices": SLICES_PER_DAY},
    # small: what the recorded fixtures cover, so the pipeline runs with no key
    "small": {"launchpads": ["pump-fun", "meteora-dbc"], "ages": [1, 5], "slices": 2},
}

LABELS = dict(LAUNCHPADS)
