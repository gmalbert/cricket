# Deployment Guide

> **Architecture (2026-12):** the front-end is a **pure static React site** (`web/`) hosted on **Cloudflare Pages**. There is no Streamlit app and no Python web server. The Python pipeline remains, but it runs **only** as the nightly GitHub Actions data pull; its output is exported to `web/public/data/*.json`, and **Cloudflare's Git integration pulls the repo and rebuilds the site on every push** — no API tokens, no deploy secrets, nothing is uploaded from CI.

## Table of Contents

1. [Overview](#overview)
2. [Environment Overview](#environment-overview)
3. [Local Development](#local-development)
4. [Connect Cloudflare Pages (one-time)](#connect-cloudflare-pages-one-time)
5. [Nightly Data Pipeline](#nightly-data-pipeline)
6. [Environment Variables](#environment-variables)
7. [Post-Deployment Verification](#post-deployment-verification)
8. [Rollback Plan](#rollback-plan)
9. [Monitoring Setup](#monitoring-setup)

## Overview

```
[Cricket APIs] → [Nightly GH workflow: pipeline] → [cache/*.json]
                          ↓
        [pipeline/export_site_data.py] → [web/public/data/*.json] (committed)
                          ↓
        push to main ──────→ Cloudflare Pages Git integration
                              (pulls repo, npm run build, publishes)
```

The deployed artifact is a fully static bundle: HTML/CSS/JS plus JSON data files. There is no runtime server component to monitor or scale; data freshness is bounded by the nightly pipeline schedule.

## Environment Overview

| Aspect | Local development | Production |
|---|---|---|
| Site | `npm run dev` (Vite, hot reload) | Cloudflare Pages Git build of `web/` |
| Pipeline | `python -m pipeline.run_pipeline --skip-cricsheet` | GitHub Actions cron 06:00 UTC |
| Site data | `python pipeline/export_site_data.py` | Export step in nightly workflow |
| API keys | `.env` | GitHub Actions secrets |
| Deploy mechanism | `npm run build && npm run preview` | Cloudflare pulls from GitHub on push |
| Mock data | Allowed when `APP_ENV=development` | Never (`APP_ENV=production`) |

## Local Development

### Prerequisites

- Python 3.11+ (pipeline only)
- Node 24+ (site; `web/.nvmrc` pins it for CI/Cloudflare)

### Setup Steps

1. Clone and enter the repo.
2. **Python pipeline deps:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Site deps:**
   ```bash
   cd web && npm install
   ```
4. **Optional API keys** (`.env`, never commit):
   ```bash
   APP_ENV=development
   ODDS_API_KEY=your_key_here
   CRICKET_DATA_API_KEY=your_key_here
   ```
5. **Run the site:**
   ```bash
   npm run dev     # http://localhost:5173
   ```

### Development Workflow

```bash
# Refresh pipeline caches (skips the big Cricsheet download if fresh)
python -m pipeline.run_pipeline --skip-cricsheet

# Export the static site's data bundle
python pipeline/export_site_data.py

# Rebuild and serve the production bundle
npm run build && npm run preview
```

## Connect Cloudflare Pages (one-time)

**Dashboard path:** https://dash.cloudflare.com → **Workers & Pages** → **Create** → **Pages** tab → **Connect to Git**

1. **Authorize GitHub** — install/authorize the Cloudflare Pages GitHub app and grant it access to `gmalbert/cricket`.
2. **Select the repository** — `gmalbert/cricket`.
3. **Set up the build:**

   | Setting | Value |
   |---|---|
   | Project name | `wicket-oracle` (determines `wicket-oracle.pages.dev`) |
   | Production branch | `main` |
   | Framework preset | Vite (optional; it only prefills the build command) |
   | Root directory | `web` |
   | Build command | `npm run build` |
   | Build output directory | `dist` |

   Optional refinement — under **Advanced**:
   - **Build watch paths:** `web/**` so pushes that only touch Python code don't trigger site rebuilds (the nightly data commits touch `web/public/data/**` and therefore always rebuild, which is exactly what you want).
   - **Environment variables:** none required (`web/.nvmrc` pins the Node version).

4. **Save and Deploy.**

**Ordering note:** the production branch is `main`, which does not contain `web/` until the React conversion branch is merged. Two clean ways to sequence it:

- **Connect first, merge second:** the initial production build of `main` will fail (no `web/` directory yet) — that's harmless and expected. Any push to `react-static-site` then gets a **preview URL** (`<hash>.wicket-oracle.pages.dev`) you can click around before merging. Merging to `main` immediately produces the first successful production deploy.
- **Merge first, connect second:** connect after the branch is on `main` and the first production build succeeds right away.

From then on: every push to `main` is pulled by Cloudflare and republished — **including the nightly pipeline's data commits**, so the site refreshes itself each morning. Non-production branches and PRs get preview deployments automatically.

`web/public/_redirects` (`/* /index.html 200`) is already in the repo and lands in the build output, enabling deep links like `/status` and `/rivalry-analyzer`. If a build ever reports a missing output directory, set the build output to `dist` relative to the root directory (i.e. ensure it is not `web/dist`).

## Nightly Data Pipeline

The nightly workflow (`.github/workflows/nightly.yml`) runs at **06:00 UTC** — before the first match of the day:

1. Fetch Cricsheet / fixtures / odds / weather, run models, reconcile results
2. `python scripts/export_best_bets.py` (Sports Picks Grid artifact)
3. `python pipeline/export_site_data.py` → `web/public/data/`
4. Commit `cache/*.json`, `data_files/best_bets_today.json`, `web/public/data/` and push to `main`
5. Cloudflare Pages sees the push, pulls the repo, rebuilds, and republishes

Required GitHub Actions secrets: `ODDS_API_KEY`, `CRICKET_DATA_API_KEY`. No Cloudflare secrets of any kind.

## Environment Variables

| Variable | Required | Purpose |
|---|---|---|
| `APP_ENV` | Yes | `production` (no mock data) or `development` |
| `ODDS_API_KEY` | Production pipeline | The Odds API access |
| `CRICKET_DATA_API_KEY` | Production pipeline | CricketData.org access |
| `OPENCODE_API_KEY` | Optional | Evidence-based match previews |
| `OPENCODE_PREVIEWS_ENABLED` | Optional | Override preview calls |

Never commit `.env`; use GitHub Actions secrets.

## Post-Deployment Verification

### Verification Checklist

- [ ] `https://wicket-oracle.pages.dev/` loads Today's Matches (the default landing page)
- [ ] Sidebar navigation groups: Live, Markets, Teams & Tournament, Research, Model
- [ ] `/status` shows pipeline update time in Eastern Time
- [ ] `/value-bets` shows Market Release Gates (match-winner disabled)
- [ ] `/performance` shows the ledger and release-gate evidence
- [ ] A deep link like `/rivalry-analyzer` loads directly (SPA fallback)
- [ ] Nightly commit visible in the Cloudflare Pages build log after 06:00 UTC

### Health Check Script

```bash
python scripts/health_check.py
```

Checks pipeline-side data freshness and competition readiness (the site itself is static and cannot fail at runtime beyond its data states).

## Rollback Plan

All rollback happens through git and the dashboard — Cloudflare keeps every build:

1. **Instant:** in Cloudflare Pages → Deployments, click **Rollback to this deployment** on the last good one (no rebuild, immediate).
2. **Data-only rollback:** revert the offending nightly commit —
   ```bash
   git revert <nightly-commit-sha> && git push
   ```
   Cloudflare pulls the revert and republishes the previous good data bundle.
3. **Code rollback:** revert the offending commit on `main` the same way; the rebuild is automatic.

## Monitoring Setup

- **Cloudflare Pages build failures** — visible in the Pages dashboard (deployments list) and via GitHub checks on the repo; Cloudflare can email on failed builds.
- **Nightly pipeline failures** — the nightly workflow's `Notify on failure` step surfaces them; check the run manifest in `cache/run_manifest.json`.
- **Stale data** — the Status page shows "Needs refresh" when the export is older than 24 hours; `scripts/health_check.py` reports the same server-side.

## Support

- [web/README.md](../web/README.md) — site stack, data contract, page parity map
- [docs/RUNBOOK.md](RUNBOOK.md) — operational procedures
- GitHub Issues
