# Wicket Oracle — Static React Site

The front-end of Wicket Oracle is a **pure static React application**. There is no Python web server and no Streamlit: every page renders client-side from JSON files under `public/data/`, which are exported by the nightly pipeline (`pipeline/export_site_data.py`) and committed by the nightly GitHub Actions workflow.

## Stack

- **Vite + React 18 + TypeScript** — build and app shell
- **React Router** — routes mirror the old `st.Page(url_path=...)` values
- **plotly.js-dist-min** — the exact same charting library the Streamlit app used, so figures keep their colors, margins, and layout
- **Custom CSS design system** (`src/styles.css`) — faithful recreation of the Streamlit light theme: 244px secondary-background sidebar, 734px content column, Streamlit-style alerts, metrics, tabs, expanders, data tables, and widgets

## Development

```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # tsc + vite production build → dist/
npm run preview    # serve dist/ locally
```

## Data contract

Each page fetches `/data/<name>.json`. Every file is an envelope exported by `pipeline/export_site_data.py`:

```json
{
  "generated_at": "…ISO timestamp of the pipeline run…",
  "source_run_id": "…pipeline run id (shown as 'run …' captions)…",
  "is_mock": false,
  "app_env": "production",
  "exported_at": "…when the export ran…",
  "data": { }
}
```

`data` is `null` when the underlying cache does not exist; pages then render the same empty states the production Streamlit app showed.

To refresh the bundle locally after running the pipeline:

```bash
python pipeline/export_site_data.py            # writes public/data/
python pipeline/export_site_data.py --out-dir some/dir
```

## Deployment (Cloudflare Pages)

`wrangler.toml` configures the Pages project (`wicket-oracle`, output `dist`). Two supported paths:

**A. CI deploy (repo default):** `.github/workflows/deploy-site.yml` runs `npm ci && npm run build` and `wrangler pages deploy dist` on pushes to `main` that touch `web/**` (including nightly data commits under `web/public/data/`). Requires the repository secrets `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`.

**B. Cloudflare Git integration:** connect the repo in the Cloudflare Pages dashboard with root directory `web`, build command `npm run build`, output directory `dist`.

`public/_redirects` (`/* /index.html 200`) enables deep links to any route; static assets (including `data/*.json`) are always served first.

## Page parity map

| Route | Old Streamlit page |
|---|---|
| `/status` | `predictions.py` status page |
| `/todays-matches` (default) | `pages_app/todays_matches.py` |
| `/live-win-probability` | `pages_app/live_win_probability.py` (scenario model ported to TS) |
| `/match-hub` | `pages_app/match_hub.py` |
| `/value-bets` | `pages_app/value_bets.py` |
| `/player-props` | `pages_app/player_props.py` |
| `/team-deep-dive` | `pages_app/team_deep_dive.py` (computed tabs exported nightly) |
| `/fixtures-table` | `pages_app/fixtures_table.py` |
| `/model-health` | `pages_app/model_health.py` |
| `/matchup-explorer` | `pages_app/matchup_explorer.py` (shrinkage edge ported to TS) |
| `/advanced-intelligence` | `pages_app/advanced_analytics.py` |
| `/leaderboards` | `pages_app/leaderboards.py` |
| `/fantasy-lab` | `pages_app/fantasy_lab.py` (optimizer + captain selector ported to TS) |
| `/statistics` | `pages_app/statistics.py` (profiles exported nightly) |
| `/rivalry-analyzer` | `pages_app/rivalry_analyzer.py` |
| `/performance` | `pages_app/model_performance.py` |

Python-side request-time logic that could not run in a browser (profile shaping, fallback health evaluation, market-policy manifest, seeded research tables) was moved into the nightly export so the numbers the site shows are produced by the same Python code, once per night.
