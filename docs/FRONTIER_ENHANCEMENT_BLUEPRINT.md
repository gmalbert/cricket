# Frontier Enhancement Blueprint

Current documentation covers production, expansion, deployment, the Wicket Oracle specification, standard models, calibration, and operations. The following work targets cricket's format dependence and within-match state.

## Model enhancements

- A hierarchical format model sharing player/team strength across Test, ODI, T20, domestic, and international competitions without assuming they are interchangeable.
- Ball-by-ball win probability with innings, target, wickets, resources, batter/bowler pair, phase, venue, and weather state.
- Player-role embeddings learned from batting position, phase usage, bowling type, and matchup history.
- Pitch degradation and toss decisions modeled as scenarios, especially for Tests.
- Competing-risk availability for rain, abandonment, injury, and DLS intervention.

```python
def resources(overs_left, wickets_left, format_overs):
    phase = 1 - overs_left / format_overs
    return {"phase": phase, "wickets_left": wickets_left,
            "pressure": phase / max(wickets_left, 1)}
```

## Data additions

Ingest ball-by-ball feeds (Cricsheet where covered), squad announcements, playing XI timestamps, toss, pitch/ground dimensions, boundary size, weather radar snapshots, travel/rest, and timestamped prices. Create stable IDs for renamed teams and players. Maintain coverage metadata by competition and season.

```sql
CREATE TABLE delivery (
  match_id TEXT, innings INT, over_no INT, ball_no INT,
  batter_id TEXT, bowler_id TEXT, runs INT, wicket_type TEXT,
  event_time TIMESTAMP, available_time TIMESTAMP, source TEXT,
  PRIMARY KEY (match_id, innings, over_no, ball_no)
);
```

## Product additions

- Format-aware match cards and explanations.
- Playing-XI/toss scenario switcher before confirmation.
- Live chase trajectory with uncertainty bands and DLS par.
- Batter-v-bowler matchup explorer with sample-size shrinkage visible.
- Data coverage and stale-feed badges per competition.

## Validation

Use competition- and time-forward validation, leaving entire tournaments out. Measure log loss, Brier decomposition, calibration, CRPS for score distributions, and CLV by format and prediction horizon. Evaluate rain/DLS, debutants, neutral venues, and sparse domestic competitions separately. Require an abstention path when lineup or ball-by-ball coverage is insufficient.
