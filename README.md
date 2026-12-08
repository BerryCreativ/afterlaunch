# Afterlaunch

**How many new Solana tokens are still alive days after launch, by launchpad.** Afterlaunch samples tokens launched 1, 2, 3, 4 and 5 days ago on eight Solana launchpads (Pump.fun, LetsBonk.fun, Raydium LaunchLab, Meteora DBC, Bags, Boop, Moonit and Heaven), checks each one's state today with CoinGecko's onchain API, reads its mint account from Solana mainnet, and turns that into a survival curve with honest error bars and a plain-English summary.

- Live dashboard: https://berrycreativ.github.io/afterlaunch/
- Built for **Long Tail: a Coingecko API Hackathon on Solana**, Analytics, Data & Media track, Dec 2026. All code is new work from Dec 7, 2026.
- By Berry Creative LLC. MIT license.

![Dashboard](docs/img/overview.png)

![By launchpad and age](docs/img/by-launchpad.png)

![Graduation curve](docs/img/graduation-curve.png)

## Why

Launchpads publish launch counts and volume. Nobody publishes how many of those tokens are still around a week later. A trader deciding whether to touch a day-old token, a writer covering launchpad competition, or a launchpad team comparing itself with rivals all need the same number: of the tokens launched here, how many still trade, how many still have real liquidity, and how many ever graduated off the bonding curve.

## What it shows

| Measure | Definition |
|---|---|
| Still trading | Token's 24-hour volume across all pools is at least $100 |
| Still liquid | Token's liquidity summed across all pools is at least $10,000 |
| Market cap ≥ $100k | CoinGecko market cap, or FDV when market cap is missing |
| Graduated | The launchpad's bonding curve completed (CoinGecko `launchpad_details.completed`) |
| Mint checks | From the mint account on Solana: mint authority revoked, freeze authority revoked, Token-2022 program |

Every share comes with a 95% Wilson range, and cells with fewer than 30 tokens are greyed out. The dashboard writes its own summary from the numbers (`afterlaunch/note.py`), so it says what the data means, including when two launchpads can't be told apart.

## How CoinGecko API is used

1. **`GET /onchain/pools/megafilter`** with `networks=solana`, `dexes=<launchpad>`, `sort=pool_created_at_desc` and a one-hour `pool_created_hour_min`/`pool_created_hour_max` window. Twelve one-hour slices (every two hours) per launchpad per age give a spread sample of each day's launches.
2. **`GET /onchain/networks/solana/tokens/multi/{addresses}`** (30 per call) for each token's liquidity across all pools, 24-hour volume, market cap/FDV and `launchpad_details` (graduation). Summing across pools means a token that graduated and moved to a new AMM pool still counts as alive.
3. **`GET /onchain/networks/solana/dexes`** was used to map launchpad DEX ids.

A full run is about 600 CoinGecko requests and takes several minutes on an Analyst key. Data attribution: CoinGecko API and GeckoTerminal, shown on the dashboard.

## How Solana is used

- Every sampled token's **mint account is read from Solana mainnet** with `getMultipleAccounts` (`jsonParsed`, 100 mints per call): mint authority, freeze authority and owning program (SPL Token vs Token-2022). These are shown per launchpad, so you can see which launchpads leave authorities in the creator's hands.
- The whole study is about Solana token launches: the launchpads are Solana programs and the pools are Solana AMM and bonding-curve pools.
- Afterlaunch never signs or sends a transaction and never connects a wallet.

## Run it

Python 3.10+, standard library only (pytest for tests).

```bash
git clone https://github.com/BerryCreativ/afterlaunch && cd afterlaunch

# 1) No key needed: replays recorded API responses for a small sample
python -m afterlaunch collect            # writes docs/data/sample.json and prints the table
python -m pytest -q                      # 10 tests

# 2) Live, full study (needs a CoinGecko paid or hackathon key)
cp .env.example .env                     # set COINGECKO_API_KEY (and optionally SOLANA_RPC_URL)
python -m afterlaunch collect --preset full --mode live    # writes docs/data/latest.json and a cohort file

# 3) Follow the same tokens later (true survival over time)
python -m afterlaunch track docs/data/cohorts/<date>.json --mode live

# 4) View the dashboard
python -m http.server -d docs 8000       # open http://localhost:8000
```

The dashboard reads `docs/data/latest.json`, falling back to the offline sample.

## Method and limits

- **Why stop at day 5.** CoinGecko stops listing most dead bonding-curve pools after about a week (hour slices of Pump.fun pools older than about 10 days come back nearly empty), and in our Dec 7 test run the day-7 cohorts of five launchpads already came back with far fewer pools than their day-1 cohorts, so older cohorts would mostly contain survivors. A cohort is flagged and left out of comparisons when it returns under half the pools of the launchpad's day-1 cohort. The dashboard's data-coverage table shows how many hour slices hit the 20-pool page limit, so you can see the sample is full inside the window.
- **Different ages are different tokens.** A cross-section compares today's 1-day-old tokens with today's 5-day-old tokens. Each live run saves its token list, and `afterlaunch track` re-checks the exact same tokens later, which removes that problem as the data builds up.
- **Each slice takes the newest 20 pools in that hour.** Busy launchpads launch far more than 20 tokens an hour, so the sample is spread across the day, not exhaustive.
- **Volume isn't demand.** Wash trading counts as trading.
- Thresholds live in `afterlaunch/metrics.py`.

## Layout

```
afterlaunch/   pipeline.py (sampling, enrichment, mint checks), metrics.py (pure math), note.py (summary), cli.py
docs/          static dashboard (GitHub Pages) and data/
fixtures/      recorded API responses for the offline sample
tests/         unit tests and an offline end-to-end run
```

## License

MIT, Copyright (c) 2026 Berry Creative LLC. Not investment advice.
