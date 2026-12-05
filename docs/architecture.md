# Wicket Oracle — Architecture

## Overview
IPL T20 cricket betting analytics. A nightly GitHub Actions pipeline fetches live data, runs ML models, and writes results to `cache/*.json`. `pipeline/export_site_data.py` materialises the caches into `web/public/data/*.json`, and a **pure static React site** (Cloudflare Pages) renders 15 pages client-side. In production nothing is ever mocked: missing caches render explicit empty states.

## Data Flow
```
CricketData.org (fixtures)   Cricsheet (ball-by-ball)   The Odds API   Open-Meteo (weather)
        ↓                           ↓                         ↓               ↓
pipeline/fetch_fixtures.py   pipeline/fetch_cricsheet.py  fetch_odds.py  fetch_weather.py
        ↓                           ↓                         ↓               ↓
                            pipeline/run_pipeline.py
                                    ↓
                        pipeline/feature_engineering.py
                                    ↓
                            pipeline/run_models.py
                         (XGBoost + LightGBM predictions)
                                    ↓
                            pipeline/monte_carlo.py
                         (10,000-trial playoff simulator)
                                    ↓
                              cache/*.json
                                    ↓
                      pipeline/export_site_data.py
                                    ↓
                      web/public/data/*.json (committed)
                                    ↓
                web/ static React build (Cloudflare Pages)
                  src/pages/*.tsx (15 pages, client-side)
```

## Architecture Rule: Cache-First
- Every page fetches `/data/<key>.json` produced by the nightly export
- Pipeline writes cache; the export reads cache; the site ONLY reads the export
- Mock fallbacks never run in production (the export preserves production nulls)
- Request-time Python logic a browser cannot run (profile shaping, health
  fallbacks, market-policy manifest, seeded research tables) lives in
  `pipeline/export_site_data.py`, so the numbers stay Python-identical

## ML Models
- **XGBoost + LightGBM** predictions (win probability per match)
- Fallback heuristic if model file missing (pipeline never hard-fails)
- Features: team form, venue stats, player stats, weather, H2H history
- Trained models stored in `cache/models/` (gitignored)

## Cache File Registry (`CACHE_FILES` in `utils/cache.py`)
| Key | File | Written by |
|-----|------|-----------|
| `todays_matches` | todays_matches.json | pipeline |
| `player_props` | player_props.json | pipeline |
| `team_form` | team_form.json | fetch_cricsheet |
| `venue_stats` | venue_stats.json | fetch_cricsheet |
| `player_stats` | player_stats.json | fetch_cricsheet |
| `value_bets` | value_bets.json | pipeline |
| `playoff_probabilities` | playoff_probabilities.json | monte_carlo |
| `prediction_log` | prediction_log.json | reconcile_predictions |
| `last_updated` | last_updated.json | pipeline summary |

## API Integrations
| Source | Purpose | Key |
|--------|---------|-----|
| CricketData.org | Live fixtures, schedules | `CRICKET_DATA_API_KEY` |
| The Odds API | DraftKings implied odds | `ODDS_API_KEY` |
| Open-Meteo | Venue weather (no key required) | None |
| Cricsheet | Historical ball-by-ball data | None (public) |

## Key Components
- `web/src/pages/*.tsx` — one component per page (mirrors the old `pages_app/`)
- `web/src/data/*.ts` — static JSON fetch layer + TS ports of request-time logic
- `web/src/styles.css` — Streamlit-look design system (light theme)
- `pipeline/run_pipeline.py` — step orchestrator
- `pipeline/export_site_data.py` — cache → static site JSON bundle (nightly)
- `pipeline/reconcile_predictions.py` — nightly match vs actuals
- `utils/cache.py` — `load_cache()`, `save_cache()`, `cache_exists()`, `cache_status()`

## Nightly Automation
GitHub Actions (`.github/workflows/nightly.yml`) runs at 06:00 UTC daily: `python -m pipeline.run_pipeline --skip-cricsheet`, then `python scripts/export_best_bets.py` and `python pipeline/export_site_data.py`, and commits `cache/*.json` + `web/public/data/` to `main`. Cloudflare Pages (Git integration) pulls that push, builds `web/`, and republishes the static site — no tokens, no CI uploads.
