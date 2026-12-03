/* Port of pages_app/live_win_probability.py — cached live chase trajectory
 * with the interactive scenario model. */

import { useMemo, useState } from "react";
import { Plot } from "../components/Plot";
import {
  Caption,
  Columns,
  DataTable,
  Info,
  Metric,
  NumberInput,
  Select,
  Title,
} from "../components/ui";
import { useData } from "../data/siteData";
import { ballByBallWinProbability, chaseInterval90 } from "../data/frontierModels";
import type { LiveScoreboardEvent, LiveWinRow } from "../data/pageTypes";

function intervalChart(rows: LiveWinRow[]) {
  return [
    {
      type: "scatter",
      mode: "lines",
      x: rows.map((row) => row.over),
      y: rows.map((row) => (row.upper_90 ?? 0) * 100),
      line: { width: 0 },
      showlegend: false,
    },
    {
      type: "scatter",
      mode: "lines",
      x: rows.map((row) => row.over),
      y: rows.map((row) => (row.lower_90 ?? 0) * 100),
      fill: "tonexty",
      line: { width: 0 },
      fillcolor: "rgba(14,116,144,.16)",
      name: "90% interval",
    },
    {
      type: "scatter",
      mode: "lines",
      x: rows.map((row) => row.over),
      y: rows.map((row) => (row.win_probability ?? 0) * 100),
      name: "Batting side",
      line: { color: "#0e7490", width: 3 },
    },
  ];
}

const intervalLayout = {
  height: 390,
  yaxis: { title: "Win probability", range: [0, 100] },
  xaxis: { title: "Over" },
  margin: { l: 10, r: 10, t: 20, b: 10 },
};

export function LiveWinProbabilityPage() {
  const cached = useData<Record<string, LiveWinRow[]>>("live_win_probability");
  const scoreboard = useData<{ events?: LiveScoreboardEvent[] }>("live_scoreboard");

  const cacheKeys = useMemo(
    () => Object.keys(cached.envelope?.data ?? {}),
    [cached.envelope],
  );
  const [liveMatch, setLiveMatch] = useState<string>("");
  const selected = liveMatch || cacheKeys[0] || "";
  const rows = cached.envelope?.data?.[selected];

  // Scenario model inputs (Streamlit defaults: 10 over, 85/3, target 171).
  const [innings, setInnings] = useState(1);
  const [over, setOver] = useState(10);
  const [score, setScore] = useState(85);
  const [wickets, setWickets] = useState(3);
  const [target, setTarget] = useState(171);

  const state = {
    innings,
    over,
    score,
    wickets,
    target: innings === 2 ? target : null,
    format: "T20",
  };
  const point = ballByBallWinProbability(state);
  const interval = chaseInterval90(state);

  return (
    <div>
      <Title>Live Win Probability</Title>
      <Caption>
        Ball-state probability with uncertainty and DLS context. Research-only; feed latency
        is not a betting signal.
      </Caption>

      {rows && rows.length > 0 ? (
        <>
          <Select
            label="Live match"
            options={cacheKeys}
            value={selected}
            onChange={setLiveMatch}
          />
          <Plot data={intervalChart(rows)} layout={intervalLayout} />
          <DataTable
            rows={rows as unknown as Record<string, unknown>[]}
            columns={[
              { key: "innings", num: true },
              { key: "over", num: true },
              { key: "score", num: true },
              { key: "wickets", num: true },
              { key: "win_probability" },
              { key: "lower_90" },
              { key: "upper_90" },
              { key: "dls_par" },
            ]}
          />
        </>
      ) : (
        <>
          {(scoreboard.envelope?.data?.events ?? []).map((event, index) => (
            <div key={index}>
              <div className="wo-md">
                <strong>{event.name ?? "Live match"}</strong> · {event.status ?? "unknown"}
              </div>
              <DataTable
                rows={event.teams ?? []}
                columns={Object.keys(event.teams?.[0] ?? {}).map((key) => ({ key }))}
              />
            </div>
          ))}
          <Info>No live delivery feed is cached. Use the scenario below to inspect the live-state model.</Info>
          <Columns count={4}>
            <Select label="Innings" options={["1", "2"]} value={String(innings)} onChange={(v) => setInnings(Number(v))} />
            <NumberInput label="Over" value={over} min={0} max={50} step={0.1} onChange={setOver} />
            <NumberInput label="Score" value={score} min={0} onChange={setScore} />
            <NumberInput label="Wickets" value={wickets} min={0} max={10} onChange={setWickets} />
          </Columns>
          <NumberInput
            label="Target (second innings)"
            value={target}
            min={0}
            onChange={setTarget}
          />
          <Metric
            label="Batting-side win probability"
            value={`${(point * 100).toFixed(1)}%`}
          />
          <Caption>
            90% model interval: {(interval.lower_90 * 100).toFixed(1)}%–
            {(interval.upper_90 * 100).toFixed(1)}%
          </Caption>
        </>
      )}
    </div>
  );
}
