/* Port of pages_app/matchup_explorer.py — sample-shrunk batter-versus-bowler
 * matchup explorer. */

import { useMemo, useState } from "react";
import {
  Caption,
  Columns,
  Info,
  Metric,
  Progress,
  Select,
  Title,
} from "../components/ui";
import { useData } from "../data/siteData";
import { getMatchupEdge } from "../data/logic";
import { percent } from "../data/format";
import type { AdvancedAnalytics, MatchupRow } from "../data/pageTypes";

export function MatchupExplorerPage() {
  const analytics = useData<AdvancedAnalytics>("advanced_analytics");

  const rows = analytics.envelope?.data?.matchups ?? [];
  const batters = useMemo(
    () => Array.from(new Set(rows.map((row) => row.batter).filter(Boolean) as string[])).sort(),
    [rows],
  );
  const [batter, setBatter] = useState("");
  const activeBatter = batter || batters[0] || "";

  const bowlers = useMemo(
    () =>
      Array.from(
        new Set(rows.filter((row) => row.batter === activeBatter).map((row) => row.bowler).filter(Boolean) as string[]),
      ).sort(),
    [rows, activeBatter],
  );
  const [bowler, setBowler] = useState("");
  const activeBowler = bowler || bowlers[0] || "";

  const edge = getMatchupEdge(activeBatter, activeBowler, rows as MatchupRow[]);

  if (rows.length === 0) {
    return (
      <div>
        <Title>Batter vs Bowler Explorer</Title>
        <Caption>Historical matchup rates with visible empirical-Bayes shrinkage.</Caption>
        <Info>No ball-by-ball matchup database is cached yet.</Info>
      </div>
    );
  }

  return (
    <div>
      <Title>Batter vs Bowler Explorer</Title>
      <Caption>Historical matchup rates with visible empirical-Bayes shrinkage.</Caption>
      <div className="wo-row wo-cols-2">
        <Select label="Batter" options={batters} value={activeBatter} onChange={setBatter} />
        <Select label="Bowler" options={bowlers} value={activeBowler} onChange={setBowler} />
      </div>
      <Columns count={4}>
        <Metric label="Balls" value={edge.balls ?? 0} />
        <Metric label="Raw strike rate" value={edge.strike_rate ?? "N/A"} />
        <Metric label="Shrunk strike rate" value={edge.shrunk_strike_rate ?? "N/A"} />
        <Metric label="Dismissal rate" value={percent(edge.dismissal_rate ?? 0, 1)} />
      </Columns>
      <Progress
        value={edge.sample_weight ?? 0}
        text={`Sample weight: ${percent(edge.sample_weight ?? 0, 0)}`}
      />
      <Caption>
        Sample tier: {edge.sample_tier}. Shrinkage prevents a few deliveries from appearing
        conclusive.
      </Caption>
    </div>
  );
}
