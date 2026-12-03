# Deployment Guide

> **Architecture change (2026-12):** the front-end is now a **pure static React site** (`web/`) hosted on **Cloudflare Pages**. There is no Streamlit app and no Python web server. The Python pipeline remains, but it runs **only** as the nightly GitHub Actions data pull; its output is exported to `web/public/data/*.json` and the static site is redeployed.

## Table of Contents

1. [Overview](#overview)
2. [Environment Overview](#environment-overview)
3. [Local Development](#local-development)
4. [Production Deployment (Cloudflare Pages)](#production-deployment-cloudflare-pages)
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
        [deploy-site.yml] → npm run build → Cloudflare Pages (static)
```

The deployed artifact is a fully static bundle: HTML/CSS/JS plus JSON data files. There is no runtime server component to monitor or scale; data freshness is bounded by the nightly pipeline schedule.

## Environment Overview

| Aspect | Local development | Production |
|---|---|---|
| Site | `npm run dev` (Vite, hot reload) | Cloudflare Pages static build |
| Pipeline | `python -m pipeline.run_pipeline --skip-cricsheet` | GitHub Actions cron 06:00 UTC |
| Site data | `python pipeline/export_site_data.py` | Export step in nightly workflow |
| API keys | `.env` | GitHub Actions secrets |
| Mock data | Allowed when `APP_ENV=development` | Never (`APP_ENV=production`) |

## Local Development

### Prerequisites

- Python 3.11+ (pipeline only)
- Node 24+ (site)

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

## Production Deployment (Cloudflare Pages)

### Option A — GitHub Actions (wired by default)

1. Create a Cloudflare API token with **Cloudflare Pages: Edit** permission.
2. Add repository secrets (Settings → Secrets and variables → Actions):
   - `CLOUDFLARE_API_TOKEN`
   - `CLOUDFLARE_ACCOUNT_ID`
3. Push to `main` touching anything under `web/**`.

`.github/workflows/deploy-site.yml` runs `npm ci`, `npm run build`, and
`wrangler pages deploy dist --project-name=wicket-oracle --branch=main`.
Nightly data commits under `web/public/data/` trigger the same deploy, so the published site always reflects the latest pipeline run.

### Option B — Cloudflare Pages Git integration

In the Cloudflare dashboard: **Workers & Pages → Create → Pages → Connect to Git**, then:

| Setting | Value |
|---|---|
| Root directory | `web` |
| Build command | `npm run build` |
| Build output directory | `dist` |

`web/wrangler.toml` and `web/public/_redirects` (SPA fallback for deep links) are already in the repo.

### First-run checklist

- [ ] Cloudflare Pages project named `wicket-oracle` exists
- [ ] Secrets set (Option A) or Git integration configured (Option B)
- [ ] `web/public/data/site_meta.json` committed with a current `generated_at`
- [ ] Deep links work (e.g. `https://<your-site>.pages.dev/status`)

## Nightly Data Pipeline

The nightly workflow (`.github/workflows/nightly.yml`) runs at **06:00 UTC** — before the first match of the day:

1. Fetch Cricsheet / fixtures / odds / weather, run models, reconcile results
2. `python scripts/export_best_bets.py` (Sports Picks Grid artifact)
3. `python pipeline/export_site_data.py` → `web/public/data/`
4. Commit `cache/*.json`, `data_files/best_bets_today.json`, `web/public/data/` and push
5. The push triggers `deploy-site.yml`, publishing fresh data

Required GitHub Actions secrets: `ODDS_API_KEY`, `CRICKET_DATA_API_KEY` (plus the Cloudflare pair above for Option A).

## Environment Variables

| Variable | Required | Purpose |
|---|---|---|
| `APP_ENV` | Yes | `production` (no mock data) or `development` |
| `ODDS_API_KEY` | Production pipeline | The Odds API access |
| `CRICKET_DATA_API_KEY` | Production pipeline | CricketData.org access |
| `OPENCODE_API_KEY` | Optional | Evidence-based match previews |
| `OPENCODE_PREVIEWS_ENABLED` | Optional | Override preview calls |
| `CLOUDFLARE_API_TOKEN` | Option A deploy | Pages: Edit permission |
| `CLOUDFLARE_ACCOUNT_ID` | Option A deploy | Cloudflare account |

Never commit `.env`; use GitHub Actions secrets.

## Post-Deployment Verification

### Verification Checklist

- [ ] `https://<site>/` loads Today's Matches (the default landing page)
- [ ] Sidebar navigation groups: Live, Markets, Teams & Tournament, Research, Model
- [ ] `/status` shows pipeline update time in Eastern Time
- [ ] `/value-bets` shows Market Release Gates (match-winner disabled)
- [ ] `/performance` shows the ledger and release-gate evidence
- [ ] A deep link like `/rivalry-analyzer` loads directly (SPA fallback)
- [ ] Nightly commit visible in git log after 06:00 UTC

### Health Check Script

```bash
python scripts/health_check.py
```

Checks pipeline-side data freshness and competition readiness (the site itself is static and cannot fail at runtime beyond its data states).

## Rollback Plan

### Immediate rollback

1. In Cloudflare Pages → Deployments, pin the previous deployment (instant, no rebuild).
2. If bad data was published, revert the offending nightly commit:
   ```bash
   git revert <nightly-commit-sha> && git push
   ```
   The deploy workflow republishes the previous good data bundle.

### Gradual rollback

Re-run the export against the last good cache locally, commit, and push:
```bash
git checkout <last-good-commit> -- cache/ web/public/data/
git commit -m "chore: restore last good site data" && git push
```

## Monitoring Setup

- **Cloudflare Pages deploy failures** — the `deploy-site` workflow fails loudly in GitHub Actions; Pages also emails on failed Git-integration builds.
- **Nightly pipeline failures** — the nightly workflow's `Notify on failure` step surfaces them; check the run manifest in `cache/run_manifest.json`.
- **Stale data** — the Status page shows "Needs refresh" when the export is older than 24 hours; `scripts/health_check.py` reports the same server-side.

## Support

- [web/README.md](../web/README.md) — site stack, data contract, page parity map
- [docs/RUNBOOK.md](RUNBOOK.md) — operational procedures
- GitHub Issues
