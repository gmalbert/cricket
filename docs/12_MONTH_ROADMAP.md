# Cricket (Wicket Oracle) — 12-Month Feature Roadmap

> Generated: 2026-07-31 | Horizon: August 2026 – July 2027

---

## Executive Summary

This roadmap evolves Wicket Oracle from a T20 IPL-only platform into a multi-format,
multi-competition cricket analytics platform with live ball-by-ball intelligence,
deep player matchup modeling, and advanced fantasy cricket optimization.

---

## Q1 (Aug–Oct 2026) — Multi-Format Expansion

### Feature 1 — T20 World Cup & Big Bash League Integration

Extend the platform beyond IPL to include ICC T20 World Cup, Big Bash League (BBL),
and The Hundred. Reuse Cricsheet data pipeline with league-specific normalization.

```python
# pipeline/fetch_multi_league.py
import requests, zipfile, io, pandas as pd
from pathlib import Path

CRICSHEET_BASE = "https://cricsheet.org/downloads"
LEAGUES = {
    "ipl":     f"{CRICSHEET_BASE}/ipl_json.zip",
    "bbl":     f"{CRICSHEET_BASE}/bbl_json.zip",
    "hundred": f"{CRICSHEET_BASE}/hundred_json.zip",
    "t20wc":   f"{CRICSHEET_BASE}/it20_json.zip",
    "cpl":     f"{CRICSHEET_BASE}/cpl_json.zip",
}
DATA_DIR = Path("data")

def download_league(league: str) -> None:
    url = LEAGUES[league]
    resp = requests.get(url, timeout=60)
    with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
        zf.extractall(DATA_DIR / "raw" / league)
    print(f"Downloaded {league}: {len(list((DATA_DIR/'raw'/league).glob('*.json')))} matches")

def normalize_team_names(df: pd.DataFrame, league: str) -> pd.DataFrame:
    """Map league-specific team names to canonical names."""
    MAPPINGS = {
        "ipl": {"MI": "Mumbai Indians", "CSK": "Chennai Super Kings"},
        "bbl": {"SIX": "Sydney Sixers", "STA": "Melbourne Stars"},
    }
    mapping = MAPPINGS.get(league, {})
    for col in ["batting_team", "bowling_team"]:
        if col in df.columns:
            df[col] = df[col].replace(mapping)
    return df
```

### Feature 2 — Ball-by-Ball Event Predictor (In-Play Model)

Train an XGBoost model to predict the outcome of each ball (dot, single,
boundary, wicket) given the current match state. Use for live win probability.

```python
# pipeline/ball_outcome_model.py
import pandas as pd, numpy as np
from xgboost import XGBClassifier
import joblib
from pathlib import Path

# Ball outcomes: 0=dot, 1=1run, 2=2runs, 3=3runs, 4=four, 5=six, 6=wide/no-ball, 7=wicket
BALL_FEATURES = [
    "over_num", "ball_in_over", "runs_scored_so_far", "wickets_lost",
    "required_run_rate", "current_run_rate", "batting_avg_l10",
    "bowler_economy_l10", "bowler_wicket_rate_l10",
    "is_powerplay", "is_death_overs", "pitch_type_encoded",
]

def train_ball_outcome_model(pbp: pd.DataFrame) -> None:
    X = pbp[BALL_FEATURES].fillna(0)
    y = pbp["ball_outcome_code"]  # 0-7
    model = XGBClassifier(n_estimators=500, max_depth=5, learning_rate=0.05,
                           objective="multi:softprob", num_class=8)
    model.fit(X, y)
    joblib.dump(model, Path("cache/models/ball_outcome_model.joblib"))

def predict_ball_outcomes(ball_state: pd.DataFrame) -> np.ndarray:
    model = joblib.load(Path("cache/models/ball_outcome_model.joblib"))
    return model.predict_proba(ball_state[BALL_FEATURES].fillna(0))
```

### Feature 3 — Player vs Player Matchup Database

Build a comprehensive batter-vs-bowler matchup database. Track dismissal
methods, economy rate, and dot-ball percentage for specific matchups.

```python
# pipeline/matchup_database.py
import pandas as pd
from pathlib import Path

def build_bvb_matchup_db(pbp: pd.DataFrame) -> pd.DataFrame:
    """Batter vs Bowler: balls faced, runs, dismissals, SR, economy."""
    matchups = (
        pbp.groupby(["batter", "bowler"])
        .agg(
            balls=("ball", "count"),
            runs=("batsman_runs", "sum"),
            dismissals=("player_dismissed", lambda x: x.notna().sum()),
            fours=("batsman_runs", lambda x: (x == 4).sum()),
            sixes=("batsman_runs", lambda x: (x == 6).sum()),
            dots=("batsman_runs", lambda x: (x == 0).sum()),
        )
        .reset_index()
    )
    matchups["strike_rate"] = matchups["runs"] / matchups["balls"].clip(lower=1) * 100
    matchups["dismissal_rate"] = matchups["dismissals"] / matchups["balls"].clip(lower=1)
    matchups["dot_pct"] = matchups["dots"] / matchups["balls"].clip(lower=1)
    return matchups[matchups["balls"] >= 6]  # Minimum sample

def get_matchup_edge(
    batter: str, bowler: str, matchup_db: pd.DataFrame
) -> dict:
    row = matchup_db[
        (matchup_db["batter"] == batter) & (matchup_db["bowler"] == bowler)
    ]
    if row.empty:
        return {"has_data": False}
    r = row.iloc[0]
    return {
        "has_data": True, "balls": r["balls"],
        "strike_rate": r["strike_rate"],
        "dismissal_rate": r["dismissal_rate"],
        "batter_advantage": r["strike_rate"] > 130,  # above avg T20 SR
    }
```

### Feature 4 — Death Overs Specialist Identification

Identify bowlers who perform disproportionately well or poorly in death overs
(16-20). Flag death overs specialists as premium picks for player props.

```python
# pipeline/death_overs.py
import pandas as pd

def classify_death_over_bowlers(pbp: pd.DataFrame) -> pd.DataFrame:
    """Classify bowlers by death-overs economy vs non-death economy."""
    pbp = pbp.copy()
    pbp["is_death"] = pbp["over_num"] >= 16

    death_stats = (
        pbp[pbp["is_death"]].groupby("bowler")
        .agg(death_balls=("ball", "count"), death_runs=("total_runs", "sum"),
             death_wickets=("player_dismissed", lambda x: x.notna().sum()))
        .reset_index()
    )
    non_death_stats = (
        pbp[~pbp["is_death"]].groupby("bowler")
        .agg(non_death_balls=("ball", "count"), non_death_runs=("total_runs", "sum"))
        .reset_index()
    )
    merged = death_stats.merge(non_death_stats, on="bowler", how="outer")
    merged["death_economy"] = (
        merged["death_runs"] / (merged["death_balls"].clip(lower=1) / 6)
    )
    merged["non_death_economy"] = (
        merged["non_death_runs"] / (merged["non_death_balls"].clip(lower=1) / 6)
    )
    merged["death_specialist"] = (
        merged["death_economy"] < 8.0) & (merged["death_balls"] >= 30
    )
    merged["death_liability"] = (
        merged["death_economy"] > 11.0) & (merged["death_balls"] >= 30
    )
    return merged.sort_values("death_economy")
```

### Feature 5 — Player Injury & Availability Tracker

Monitor ESPNcricinfo and official team social media for injury/availability
updates. Flag missing impact players before updating predictions.

```python
# pipeline/availability_tracker.py
import requests, pandas as pd
from bs4 import BeautifulSoup

def scrape_espncricinfo_injuries() -> list[dict]:
    """Scrape ESPNcricinfo injury news for T20 leagues."""
    url = "https://www.espncricinfo.com/cricket-match/live-cricket-scores"
    headers = {"User-Agent": "Mozilla/5.0"}
    resp = requests.get(url, headers=headers, timeout=15)
    soup = BeautifulSoup(resp.text, "lxml")
    # Parse injury articles — simplified stub
    articles = soup.find_all("article", class_="match-info")
    injuries = []
    for art in articles:
        text = art.get_text()
        if any(kw in text.lower() for kw in ["injury", "ruled out", "doubtful", "unavailable"]):
            injuries.append({"headline": art.get_text()[:100], "source": "ESPNcricinfo"})
    return injuries
```

---

## Q2 (Nov 2026 – Jan 2027) — Prediction Model Enhancement

### Feature 6 — Venue Pitch Behavior Classification

Classify each venue's pitch behavior (flat, spin-friendly, fast-bouncy,
seaming). Use as a feature to adjust batting/bowling scores.

```python
# utils/pitch_profiles.py
import pandas as pd

PITCH_TYPES = {
    "Eden Gardens":     {"type": "flat", "pace_advantage": 0.2, "spin_advantage": 0.6},
    "Wankhede Stadium": {"type": "flat", "pace_advantage": 0.3, "spin_advantage": 0.4},
    "Chinnaswamy":      {"type": "flat", "pace_advantage": 0.1, "spin_advantage": 0.3},
    "Chepauk":          {"type": "spin", "pace_advantage": 0.1, "spin_advantage": 0.9},
    "Mohali":           {"type": "pace", "pace_advantage": 0.7, "spin_advantage": 0.3},
    "M. Chinnaswamy":   {"type": "bat_friendly", "pace_advantage": 0.2, "spin_advantage": 0.2},
}

def get_pitch_features(venue: str) -> dict:
    return PITCH_PROFILES.get(venue, {"type": "neutral", "pace_advantage": 0.4, "spin_advantage": 0.4})

def adjust_for_pitch(
    player_type: str, player_form_score: float, pitch: dict
) -> float:
    """Adjust player projected performance based on pitch type."""
    if player_type == "pace_bowler":
        return player_form_score * (1 + pitch["pace_advantage"] * 0.3)
    elif player_type == "spin_bowler":
        return player_form_score * (1 + pitch["spin_advantage"] * 0.3)
    return player_form_score
```

### Feature 7 — Fantasy Cricket Lineup Optimizer (Dream11 / DraftKings)

Optimize an 11-player fantasy cricket lineup using model projected points
within the platform's salary/credit constraints.

```python
# utils/fantasy_optimizer.py
import pulp, pandas as pd

DREAM11_CREDITS = 100.0
POSITIONS = {"WK": 1, "BAT": 3, "AR": 2, "BOWL": 3, "ANY": 2}

def optimize_dream11_lineup(players: pd.DataFrame) -> pd.DataFrame:
    """
    players: [name, role, credits, proj_pts, team]
    Returns optimal 11-player lineup.
    """
    prob = pulp.LpProblem("Dream11", pulp.LpMaximize)
    p_vars = {i: pulp.LpVariable(f"p_{i}", cat="Binary") for i in players.index}

    # Objective
    prob += pulp.lpSum(players.loc[i, "proj_pts"] * p_vars[i] for i in players.index)

    # Credit constraint
    prob += pulp.lpSum(players.loc[i, "credits"] * p_vars[i] for i in players.index) <= DREAM11_CREDITS

    # Exactly 11 players
    prob += pulp.lpSum(p_vars.values()) == 11

    # Max 7 from one team
    for team in players["team"].unique():
        team_idx = players[players["team"] == team].index
        prob += pulp.lpSum(p_vars[i] for i in team_idx) <= 7

    # Min 1 wicketkeeper, 3 batters, 2 allrounders, 3 bowlers
    for role, min_count in [("WK", 1), ("BAT", 3), ("AR", 2), ("BOWL", 3)]:
        role_idx = players[players["role"] == role].index
        prob += pulp.lpSum(p_vars[i] for i in role_idx) >= min_count

    prob.solve(pulp.PULP_CBC_CMD(msg=0))
    selected = [i for i, v in p_vars.items() if pulp.value(v) == 1]
    return players.loc[selected]
```

### Feature 8 — Dew Factor Adjustment (Evening Games)

Dew significantly affects second-innings bowling in evening T20 matches.
Quantify the dew impact on scoring totals and adjust model output.

```python
# utils/dew_factor.py
import pandas as pd, numpy as np

DEW_HUMID_THRESHOLD = 70  # humidity % above which dew is likely

def compute_dew_factor(match_time: str, humidity: float, venue: str) -> float:
    """Return dew-effect multiplier for second-innings batting target."""
    is_evening = _is_evening_match(match_time)
    if not is_evening or humidity < DEW_HUMID_THRESHOLD:
        return 1.0

    # Historical: dew typically adds ~8-12 runs to second-innings targets
    dew_effect = min(0.10, (humidity - DEW_HUMID_THRESHOLD) / 100 * 0.5)

    # Venue-specific factors (some venues worse than others)
    venue_mult = {"Eden Gardens": 1.3, "Wankhede": 1.2, "Chepauk": 1.1}.get(venue, 1.0)
    return 1.0 + dew_effect * venue_mult

def _is_evening_match(match_time: str) -> bool:
    """Returns True if match starts at/after 7 PM local time."""
    try:
        hour = int(match_time.split("T")[1][:2])
        return hour >= 19
    except Exception:
        return True  # default to evening
```

### Feature 9 — Captain / Vice-Captain Multiplier Optimizer

For fantasy cricket captain selection, model which player gives the
best expected points × multiplier (2x captain, 1.5x VC).

```python
# utils/captain_selector.py
import pandas as pd, numpy as np
from itertools import combinations

def select_optimal_captain(
    lineup: pd.DataFrame, n_lineups: int = 5
) -> list[dict]:
    """
    Return top captain/VC combinations by expected value.
    lineup: [player, role, proj_pts, captain_floor, captain_ceiling]
    """
    combos = []
    for cap_idx, vc_idx in combinations(lineup.index, 2):
        cap = lineup.loc[cap_idx]
        vc = lineup.loc[vc_idx]
        # Expected total with captain and VC boost
        ev = (lineup["proj_pts"].sum()
              + cap["proj_pts"] * 1.0   # +100% for captain
              + vc["proj_pts"] * 0.5)   # +50% for VC
        combos.append({
            "captain": cap["player"], "vc": vc["player"],
            "cap_proj": cap["proj_pts"], "vc_proj": vc["proj_pts"],
            "total_ev": ev,
        })
    return sorted(combos, key=lambda x: -x["total_ev"])[:n_lineups]
```

### Feature 10 — Multi-Season Team Strength Model

Train a team-level rating system (similar to Elo) tracking strength across
IPL seasons. Use for match win probability and value bet identification.

```python
# pipeline/team_elo.py
import pandas as pd, numpy as np
from pathlib import Path

K_FACTOR = 32
INITIAL_ELO = 1500

def build_team_elo(match_results: pd.DataFrame) -> pd.DataFrame:
    """Build Elo rating history for all teams across all seasons."""
    elo = {}
    records = []
    match_results = match_results.sort_values("match_date")

    for _, row in match_results.iterrows():
        home, away = row["team1"], row["team2"]
        winner = row["winner"]

        elo_h = elo.get(home, INITIAL_ELO)
        elo_a = elo.get(away, INITIAL_ELO)

        exp_h = 1 / (1 + 10 ** ((elo_a - elo_h) / 400))
        actual_h = 1.0 if winner == home else 0.0

        elo[home] = elo_h + K_FACTOR * (actual_h - exp_h)
        elo[away] = elo_a + K_FACTOR * ((1 - actual_h) - (1 - exp_h))

        records.append({
            "match_id": row.get("match_id"), "date": row["match_date"],
            "home_team": home, "away_team": away,
            "home_elo_post": elo[home], "away_elo_post": elo[away],
        })

    return pd.DataFrame(records)

def predict_win_probability(team1_elo: float, team2_elo: float) -> float:
    return 1 / (1 + 10 ** ((team2_elo - team1_elo) / 400))
```

---

## Q3 (Feb–Apr 2027) — Dashboard & Analytics

### Feature 11 — Live Match Win Probability Chart

During a live IPL match, display a ball-by-ball win probability chart
for both teams. Update every delivery via ESPNcricinfo API.

```python
# pages_app/live_win_probability.py
import streamlit as st, plotly.go as go, requests, time
import pandas as pd

CRICINFO_API = "https://site.api.espn.com/apis/site/v2/sports/cricket/ipl/scoreboard"

def fetch_live_cricket() -> dict:
    resp = requests.get(CRICINFO_API, timeout=10)
    return resp.json()

def render_live_win_prob() -> None:
    st.title("🏏 Live Win Probability")
    data = fetch_live_cricket()
    events = data.get("events", [])
    if not events:
        st.info("No live cricket matches.")
        return

    for event in events:
        teams = [c["team"]["displayName"] for c in event.get("competitions", [{}])[0].get("competitors", [])]
        scores = [c.get("score", "0") for c in event.get("competitions", [{}])[0].get("competitors", [])]
        st.subheader(f"{teams[0]} vs {teams[1]}")
        col1, col2 = st.columns(2)
        col1.metric(teams[0], scores[0])
        col2.metric(teams[1], scores[1])
```

### Feature 12 — Auction Analytics: IPL Player Value Model

Analyze IPL auction dynamics. Model player value based on SG equivalent
metrics, age, and historical IPL performance. Surface undervalued players.

```python
# utils/auction_value.py
import pandas as pd

def compute_player_auction_value(player_stats: pd.DataFrame) -> pd.DataFrame:
    """
    Estimate player's auction value based on:
    - Recent T20 performance (SR, economy, wickets)
    - International experience (caps)
    - Age factor (players 24-28 = peak value)
    """
    df = player_stats.copy()
    
    # Role-specific scoring
    def value_score(row):
        role = row.get("role", "BAT")
        age = row.get("age", 28)
        age_factor = max(0.5, 1.0 - abs(age - 26) * 0.05)
        
        if role in ["BAT", "WK"]:
            raw = row.get("avg_t20_sr", 120) / 130 * 60 + row.get("avg_t20_avg", 25) / 30 * 40
        elif role == "BOWL":
            raw = max(0, (9 - row.get("avg_t20_economy", 8.5)) / 3 * 60) + \
                  row.get("avg_t20_wickets_per_game", 1.5) / 2 * 40
        else:  # All-rounder
            raw = (row.get("avg_t20_sr", 120) / 130 * 30 + 
                   max(0, (9 - row.get("avg_t20_economy", 8.5)) / 3 * 30) +
                   row.get("avg_t20_wickets_per_game", 1) / 2 * 20 +
                   row.get("avg_t20_avg", 20) / 25 * 20)
        return raw * age_factor

    df["model_value_cr"] = df.apply(value_score, axis=1)
    df["value_rank"] = df["model_value_cr"].rank(ascending=False).astype(int)
    return df.sort_values("model_value_cr", ascending=False)
```

### Feature 13 — Powerplay vs Death Overs Score Predictor

Separate models for powerplay (overs 1-6) and death overs (16-20) scoring.
Surface bets on powerplay over/under and death overs totals.

```python
# pipeline/phase_models.py
import pandas as pd, numpy as np
from xgboost import XGBRegressor
import joblib
from pathlib import Path

POWERPLAY_FEATURES = [
    "batting_team_pp_avg_l10", "bowling_team_pp_avg_conceded_l10",
    "opening_bat1_sr_l10", "opening_bat2_sr_l10",
    "opening_bowl1_economy_l10", "pitch_type_encoded",
    "toss_winner_batting", "venue_pp_avg",
]

def train_phase_model(df: pd.DataFrame, phase: str) -> None:
    assert phase in ["powerplay", "death"]
    feature_cols = POWERPLAY_FEATURES if phase == "powerplay" else DEATH_FEATURES
    X = df[feature_cols].fillna(df[feature_cols].median())
    y = df[f"{phase}_runs"]
    model = XGBRegressor(n_estimators=400, max_depth=4, learning_rate=0.05)
    model.fit(X, y)
    joblib.dump(model, Path(f"cache/models/{phase}_model.joblib"))
```

### Feature 14 — Player Momentum Score

Compute a momentum score for each player across the last 3 matches:
weighted recent performance with exponential decay.

```python
# utils/momentum.py
import pandas as pd, numpy as np

def compute_player_momentum(
    player: str, match_log: pd.DataFrame, n: int = 5
) -> float:
    """Exponentially weighted recent performance score."""
    recent = (
        match_log[match_log["player"] == player]
        .sort_values("match_date", ascending=False)
        .head(n)
    )
    if recent.empty:
        return 50.0  # neutral

    weights = np.exp(-0.5 * np.arange(len(recent)))
    weights /= weights.sum()

    # Score: bat = runs * SR factor, bowl = wickets / economy
    scores = []
    for _, row in recent.iterrows():
        if row.get("role", "BAT") in ["BAT", "WK"]:
            s = (row.get("runs", 0) * (row.get("sr", 100) / 100)) / 50 * 100
        else:
            wickets = row.get("wickets", 0)
            economy = row.get("economy", 8)
            s = (wickets * 30 + max(0, (9 - economy) * 10))
        scores.append(min(100, s))

    return float(np.average(scores, weights=weights))
```

### Feature 15 — Venue-Specific Batting Lineup Impact

Different IPL venues produce different top-order vs lower-order contributions.
Adjust player projections based on batting position + venue dynamics.

```python
# utils/venue_batting_position.py
import pandas as pd

def build_batting_position_venue_matrix(pbp: pd.DataFrame) -> pd.DataFrame:
    """Avg runs per batting position per venue."""
    pbp["batting_position"] = pbp.groupby(["match_id", "batting_team"]).cumcount() + 1
    matrix = (
        pbp.groupby(["venue", "batting_position"])
        .agg(avg_runs=("batsman_runs", "mean"), avg_sr=("batsman_runs", lambda x: x.sum() / len(x) * 100))
        .reset_index()
    )
    return matrix

def get_position_venue_adjustment(
    position: int, venue: str, matrix: pd.DataFrame, league_avg_by_pos: dict
) -> float:
    row = matrix[(matrix["batting_position"] == position) & (matrix["venue"] == venue)]
    if row.empty:
        return 0.0
    venue_avg = row.iloc[0]["avg_runs"]
    league_avg = league_avg_by_pos.get(position, 20.0)
    return (venue_avg - league_avg) / league_avg  # proportional adjustment
```

---

## Q4 (May–Jul 2027) — Automation & Advanced Intelligence

### Feature 16 — Automated Match Previews (AI-Generated)

Generate detailed AI match previews before each fixture. Include head-to-head,
current form, weather, and model probabilities.

```python
# pipeline/ai_preview.py
import os, json
from openai import OpenAI

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

def generate_match_preview(match_data: dict) -> str:
    prompt = f"""
    Write a 150-word T20 cricket match preview for:
    {match_data['team1']} vs {match_data['team2']} at {match_data['venue']}
    
    Current form: {match_data.get('team1_form', 'N/A')} vs {match_data.get('team2_form', 'N/A')}
    Key players: {match_data.get('team1_key_player', 'TBD')} / {match_data.get('team2_key_player', 'TBD')}
    Model win prob: {match_data['team1']} {match_data.get('win_prob_t1', 0.5):.1%}
    Weather: {match_data.get('weather', 'Clear, 28°C')}
    
    Include: pitch conditions, key matchups, toss importance, and betting recommendation.
    """
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=200, temperature=0.6,
    )
    return resp.choices[0].message.content
```

### Feature 17 — Playoff Probability Tracker (Points Table Simulator)

Daily Monte Carlo simulation of remaining IPL league stage. Output
playoff qualification probability for each team.

```python
# pipeline/playoffs_simulator.py
import numpy as np, pandas as pd
from collections import defaultdict

def simulate_ipl_season(
    remaining_matches: pd.DataFrame,
    current_table: pd.DataFrame,
    team_elo: dict,
    n_sim: int = 10_000,
) -> pd.DataFrame:
    teams = current_table["team"].tolist()
    playoff_counts = defaultdict(int)
    nrr_adjust = {t: 0.0 for t in teams}

    for _ in range(n_sim):
        pts = current_table.set_index("team")["points"].to_dict()
        for _, match in remaining_matches.iterrows():
            t1, t2 = match["team1"], match["team2"]
            elo1 = team_elo.get(t1, 1500)
            elo2 = team_elo.get(t2, 1500)
            p1_win = 1 / (1 + 10 ** ((elo2 - elo1) / 400))
            if np.random.random() < p1_win:
                pts[t1] = pts.get(t1, 0) + 2
            else:
                pts[t2] = pts.get(t2, 0) + 2

        top4 = sorted(pts, key=pts.get, reverse=True)[:4]
        for t in top4:
            playoff_counts[t] += 1

    return pd.DataFrame([
        {"team": t, "playoff_pct": playoff_counts[t] / n_sim}
        for t in teams
    ]).sort_values("playoff_pct", ascending=False)
```

### Feature 18 — Wicket Probability by Bowler vs Batting Lineup

For each bowler, compute expected wicket probability against each specific
batter in the opposing lineup. Enable pre-match wicket-taker prop bets.

```python
# utils/wicket_props.py
import pandas as pd, numpy as np

def compute_wicket_prob(
    bowler: str, batter: str,
    matchup_db: pd.DataFrame,
    base_wicket_rate: float = 0.055,
) -> float:
    """
    Compute P(bowler dismisses batter on any given ball).
    Uses matchup history if available, falls back to career rates.
    """
    matchup = matchup_db[
        (matchup_db["bowler"] == bowler) & (matchup_db["batter"] == batter)
    ]
    if not matchup.empty and matchup.iloc[0]["balls"] >= 12:
        return matchup.iloc[0]["dismissal_rate"]

    # Career bowler dismissal rate vs similar batters
    bowler_career = matchup_db[matchup_db["bowler"] == bowler]
    if not bowler_career.empty:
        return float(bowler_career["dismissal_rate"].mean())
    return base_wicket_rate
```

### Feature 19 — Toss Advantage Calculator by Venue

Compute toss advantage (bat vs field) at each venue using historical data.
Adjust predicted win probability based on toss decision.

```python
# utils/toss_analysis.py
import pandas as pd

def compute_toss_advantage(results: pd.DataFrame) -> pd.DataFrame:
    """Win rate when batting first vs chasing at each venue."""
    bat_first = results[results["toss_decision"] == "bat"].groupby("venue")["won"].mean()
    chase = results[results["toss_decision"] == "field"].groupby("venue")["won"].mean()
    toss_df = pd.DataFrame({
        "bat_first_win_rate": bat_first, "chase_win_rate": chase
    }).reset_index()
    toss_df["bat_first_advantage"] = toss_df["bat_first_win_rate"] - 0.5
    toss_df["optimal_toss_decision"] = toss_df["bat_first_advantage"].apply(
        lambda x: "bat" if x > 0.05 else ("field" if x < -0.05 else "neutral")
    )
    return toss_df
```

### Feature 20 — Season Leaderboards: Most Sixes, Fastest Fifties, Purple Cap Race

Live-updating leaderboards for key IPL tracking metrics.
Visualize with animated bar charts and milestone alerts.

```python
# pages_app/leaderboards.py
import streamlit as st, pandas as pd

def render_leaderboards(match_data: dict, player_stats: pd.DataFrame) -> None:
    st.title("🏆 IPL Season Leaderboards")
    tab1, tab2, tab3, tab4 = st.tabs(["Orange Cap", "Purple Cap", "Most Sixes", "Best Economy"])

    with tab1:
        top_scorers = player_stats.sort_values("total_runs", ascending=False).head(10)
        st.dataframe(top_scorers[["player", "team", "total_runs", "avg", "sr"]], width="stretch")

    with tab2:
        top_wickets = player_stats.sort_values("total_wickets", ascending=False).head(10)
        st.dataframe(top_wickets[["player", "team", "total_wickets", "economy", "avg"]], width="stretch")

    with tab3:
        most_sixes = player_stats.sort_values("total_sixes", ascending=False).head(10)
        st.dataframe(most_sixes[["player", "team", "total_sixes", "sr"]], width="stretch")

    with tab4:
        best_eco = player_stats[player_stats["overs_bowled"] >= 10].sort_values("economy").head(10)
        st.dataframe(best_eco[["player", "team", "economy", "total_wickets", "overs_bowled"]], width="stretch")
```

### Feature 21 — Historical Head-to-Head Stadium Finals

Track IPL Final history at each venue. Display winning patterns (batting
first, chasing, key players in finals) for historical context.

### Feature 22 — Model Health Monitor

Daily automated check: compare model calibration, CLV (implied probability
quality), and data freshness. Alert when degradation detected.

```python
# pipeline/model_health.py
import pandas as pd, numpy as np
from pathlib import Path
from utils.cache import load_cache, save_cache

def run_health_check() -> dict:
    """Run daily model health checks."""
    results = load_cache("todays_matches")
    if results is None:
        return {"status": "ERROR", "message": "No match data in cache"}

    preds = load_cache("prediction_log")
    if preds is None or len(preds) < 10:
        return {"status": "WARNING", "message": "Insufficient prediction history"}

    df = pd.DataFrame(preds[-100:])  # last 100 predictions
    if "actual_winner" in df.columns and df["actual_winner"].notna().sum() >= 20:
        settled = df[df["actual_winner"].notna()]
        accuracy = (settled["predicted_winner"] == settled["actual_winner"]).mean()
        calibration_error = abs(settled["win_prob"].mean() - accuracy)
        status = "HEALTHY" if calibration_error < 0.10 else "DEGRADED"
        return {
            "status": status,
            "accuracy": round(accuracy, 3),
            "calibration_error": round(calibration_error, 3),
            "n_settled": len(settled),
        }
    return {"status": "INSUFFICIENT_DATA", "n_unsettled": len(df)}
```

---

## Timeline Summary

| Quarter | Focus | Key Deliverables |
|---------|-------|-----------------|
| Q1 Aug–Oct 2026 | Multi-format | BBL/T20WC/CPL, ball-outcome model, matchup DB, death overs, availability tracker |
| Q2 Nov 2026–Jan 2027 | Model enhancement | Pitch profiles, DFS optimizer, dew factor, captain selector, team Elo |
| Q3 Feb–Apr 2027 | Dashboard | Live WP chart, auction analytics, phase models, momentum score, venue-batting matrix |
| Q4 May–Jul 2027 | Automation | AI previews, playoffs simulator, wicket props, toss advantage, leaderboards, model health |
