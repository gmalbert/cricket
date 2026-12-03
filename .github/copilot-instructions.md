# Wicket Oracle — Copilot Instructions

## What this project is

IPL T20 cricket betting analytics. A nightly GitHub Actions pipeline fetches live data, runs ML models, and writes results to `cache/*.json`. `pipeline/export_site_data.py` materialises those caches into `web/public/data/*.json`, and a **pure static React site** (`web/`, hosted on Cloudflare Pages) renders 16 pages client-side. In production nothing is ever mocked: missing caches render explicit empty states.

## Key architecture rules

- **Export-first, always.** Every page fetches `/data/<key>.json` produced by `pipeline/export_site_data.py`. Never call an API or run heavy computation in the browser.
- **No mock data in production.** The export preserves nulls when caches are missing; pages render empty states.
- **Pipeline writes cache; the export reads cache; the site only reads the export.** Nothing in `web/` writes to disk.
- **One file per page.** Each `web/src/pages/*.tsx` component mirrors one page; shared Streamlit-style primitives live in `web/src/components/ui.tsx`.
- **Request-time Python logic belongs in the export.** If a value needs Python (profile shaping, health fallbacks, seeded research tables), compute it in `pipeline/export_site_data.py` — do not hand-port it approximately into JS unless it must be interactive (see `web/src/data/frontierModels.ts`, `matchup edge`, `fantasy optimizer` ports).

## Project layout

```
web/                    # Static React site (Cloudflare Pages)
  src/pages/            # One component per page (mirrors the old pages_app/)
  src/components/       # ui.tsx (Streamlit-look primitives), Plot.tsx, Sidebar.tsx
  src/data/            # JSON fetch layer + TS ports of interactive Python logic
  public/data/         # Site data bundle exported nightly by the pipeline
pipeline/               # Data pipeline (runs nightly in GitHub Actions)
  run_pipeline.py       # Step orchestrator
  export_site_data.py   # cache/*.json → web/public/data/*.json
  fetch_cricsheet.py    # Historical ball-by-ball → team_form, player_stats, venue_stats
  fetch_fixtures.py     # CricketData.org → today's fixtures + schedule
  fetch_odds.py         # The Odds API → DraftKings implied probabilities
  fetch_weather.py      # Open-Meteo (no key) → venue weather
  feature_engineering.py
  run_models.py         # XGBoost + LightGBM predictions
  monte_carlo.py        # 10,000-trial playoff simulator
  reconcile_predictions.py  # Nightly: match predictions to actual results
utils/
  cache.py              # load_cache / save_cache / cache_exists / cache_status
  data.py               # IPL team/venue constants + roster data
cache/                  # Runtime JSON outputs (committed for the static site)
.github/workflows/
  nightly.yml           # Pipeline + export + commit at 06:00 UTC daily
  deploy-site.yml       # Builds web/ and deploys to Cloudflare Pages
  ci.yml                # Python tests + web build verification
```

## Cache file registry

All known cache keys are declared in `CACHE_FILES` in `utils/cache.py`. Add new cache files there before using them, and add any site-consumed cache to `VERBATIM_EXPORTS` in `pipeline/export_site_data.py` so it reaches `web/public/data/`.

## Data conventions

- **Team names.** Use Cricsheet spellings in historical data (e.g. `"Royal Challengers Bangalore"` for pre-2024, `"Royal Challengers Bengaluru"` for 2024+). Normalise to the current name when displaying.
- **Match IDs.** Format: `"TEAM1_vs_TEAM2_YYYY-MM-DD"` (lowercase, underscores).
- **Win probabilities.** Always a float 0–1. `team1_win_prob + team2_win_prob == 1.0`.
- **Dates/times.** Store as ISO 8601 strings. Timestamps in cache include UTC offset or `Z` suffix.
- **Serialisation.** `json.dump(..., default=str)` is used everywhere — pandas Timestamps serialise to strings automatically.
- **Site data envelopes.** Each `web/public/data/*.json` keeps the cache metadata (`generated_at`, `source_run_id`, `is_mock`, `app_env`) plus an unwrapped `data` field so the site can show the same captions the app always showed.

## Web conventions

- Routes mirror the old `st.Page(url_path=...)` values; Today's Matches is the default landing page (also served at `/`).
- Use the primitives in `web/src/components/ui.tsx` (`Title`, `Caption`, `Metric`, `Info/Warning/ErrorAlert`, `DataTable`, `Tabs`, `Expander`, `Select`, …) instead of ad-hoc markup; they implement the design system in `src/styles.css`.
- Charts use the `Plot` wrapper (`components/Plot.tsx`) with layout objects copied from the Python figures so visuals stay identical.
- TypeScript is strict; `npm run build` must pass (`tsc -b && vite build`).

## Pipeline conventions

- Each `step_*` function in `run_pipeline.py` returns clean Python objects (lists/dicts), never writes to disk itself.
- Pipeline steps must not raise unhandled exceptions — wrap in try/except, log the error, and return a safe empty value.
- `--skip-cricsheet` reuses the existing parquet if it is less than 23 hours old.
- `--dry-run` skips all disk writes and is safe to run in CI for smoke tests.
- After the pipeline, always run `python pipeline/export_site_data.py` so the site bundle reflects the new caches.

## ML models

- Trained models are stored in `cache/models/` (gitignored).
- If a model file is missing, `run_models.py` falls back to heuristic predictions so the pipeline never hard-fails.
- Feature vectors are built by `feature_engineering.py` and keyed on `match_id`.

## Environment variables

| Variable | Purpose |
|---|---|
| `ODDS_API_KEY` | The Odds API — DraftKings lines |
| `CRICKET_DATA_API_KEY` | CricketData.org — live fixtures |
| `CLOUDFLARE_API_TOKEN` | Cloudflare Pages deploys (CI) |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account (CI) |

Weather (Open-Meteo) needs no key. Missing keys produce warnings, not errors — the pipeline continues with empty data for that step.

## GitHub Actions

The nightly workflow (`.github/workflows/nightly.yml`) runs `python -m pipeline.run_pipeline --skip-cricsheet`, then the best-bets and site-data exports, and commits updated `cache/*.json` + `web/public/data/` back to `main`. The push triggers `deploy-site.yml`, which builds the site and deploys to Cloudflare Pages. Do not add steps that push to other branches or modify source files.
