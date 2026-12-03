/* Port of pages_app/rivalry_analyzer.py — historical batter vs bowler
 * matchups with phase splits, recent encounters, and the shot map. */

import { useMemo, useState } from "react";
import { Plot } from "../components/Plot";
import {
  Caption,
  Columns,
  DataTable,
  Info,
  Metric,
  Select,
  Subheader,
  Title,
  Warning,
} from "../components/ui";
import { useData } from "../data/siteData";
import type { PhaseSplit, RivalryRow, ShotLocation } from "../data/pageTypes";

const transparent = { plot_bgcolor: "rgba(0,0,0,0)", paper_bgcolor: "rgba(0,0,0,0)" };

/** pages_app/rivalry_analyzer.py _wagon_wheel. */
function wagonWheel(locations: ShotLocation[]) {
  const colors: Record<number, string> = {
    0: "#94a3b8",
    1: "#60a5fa",
    2: "#60a5fa",
    3: "#60a5fa",
    4: "#22c55e",
    6: "#f59e0b",
  };
  const traces = locations.map((shot) => ({
    type: "scatter",
    mode: "lines+markers",
    x: [0, shot.x],
    y: [0, shot.y],
    line: { color: colors[Number(shot.runs_off_bat ?? 0)] ?? "#94a3b8", width: 2 },
    marker: { size: 4 },
    showlegend: false,
  }));
  const layout = {
    height: 400,
    margin: { l: 10, r: 10, t: 10, b: 10 },
    xaxis: { visible: false, range: [-1.1, 1.1] },
    yaxis: { visible: false, range: [-1.1, 1.1], scaleanchor: "x", scaleratio: 1 },
    shapes: [
      {
        type: "circle",
        x0: -1,
        y0: -1,
        x1: 1,
        y1: 1,
        line: { color: "#94a3b8" },
      },
    ],
  };
  return { traces, layout };
}

export function RivalryAnalyzerPage() {
  const rivalries = useData<{ rivalries?: RivalryRow[]; error?: string }>("rivalries");
  const shotLocations = useData<{ locations?: ShotLocation[] }>("shot_locations");

  const rows = rivalries.envelope?.data?.rivalries ?? [];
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

  const row = rows.find((item) => item.batter === activeBatter && item.bowler === activeBowler);

  if (rows.length === 0) {
    const reason =
      rivalries.envelope?.data?.error ?? "Run the pipeline to build the historical rivalry cache.";
    return (
      <div>
        <Title>⚔️ Batter vs Bowler Rivalries</Title>
        <Caption>
          Historical IPL ball-by-ball matchups. The matchup score is descriptive, not a win
          probability.
        </Caption>
        <Info>Rivalry data is not available yet. {reason}</Info>
      </div>
    );
  }

  const phaseRows = row?.phase_splits
    ? Object.entries(row.phase_splits).map(([phase, split]: [string, PhaseSplit]) => {
        const balls = Number(split.legal_balls ?? 0);
        const runs = Number(split.runs_off_bat ?? 0);
        const strikeRate = balls > 0 ? (100 * (runs / balls)).toFixed(1) : "—";
        return {
          Phase: phase,
          legal_balls: balls,
          runs_off_bat: runs,
          dismissals: Number(split.dismissals ?? 0),
          "Strike rate": strikeRate,
        };
      })
    : [];

  const locations = (shotLocations.envelope?.data?.locations ?? []).filter(
    (location) => location.batter === activeBatter && location.bowler === activeBowler,
  );

  return (
    <div>
      <Title>⚔️ Batter vs Bowler Rivalries</Title>
      <Caption>
        Historical IPL ball-by-ball matchups. The matchup score is descriptive, not a win
        probability.
      </Caption>
      <div className="wo-row wo-cols-2">
        <Select label="Batter" options={batters} value={activeBatter} onChange={setBatter} />
        <Select label="Bowler" options={bowlers} value={activeBowler} onChange={setBowler} />
      </div>

      {row ? (
        <>
          {row.sample_tier === "low" ? (
            <Warning>Low sample: use this as context only, not as an actionable advantage.</Warning>
          ) : null}
          <Columns count={4}>
            <Metric
              label="Runs / legal balls"
              value={`${row.runs_off_bat ?? 0} / ${row.legal_balls ?? 0}`}
            />
            <Metric label="Strike rate" value={(row.strike_rate ?? 0).toFixed(1)} />
            <Metric label="Bowler-credited dismissals" value={Number(row.dismissals ?? 0)} />
            <Metric label="Historical read" value={row.score_label ?? "—"} />
          </Columns>

          <Subheader>By innings phase</Subheader>
          <DataTable
            rows={phaseRows}
            columns={[
              { key: "Phase" },
              { key: "legal_balls", num: true },
              { key: "runs_off_bat", num: true },
              { key: "dismissals", num: true },
              { key: "Strike rate" },
            ]}
          />
          {phaseRows.length > 0 ? (
            <Plot
              data={[
                {
                  type: "bar",
                  x: phaseRows.map((phaseRow) => phaseRow.Phase),
                  y: phaseRows.map((phaseRow) => Number(phaseRow["Strike rate"])),
                  marker: { color: "#3498db" },
                },
              ]}
              layout={{
                ...transparent,
                height: 260,
                yaxis: { title: "Strike rate" },
                margin: { l: 10, r: 10, t: 10, b: 10 },
              }}
            />
          ) : null}

          <Subheader>Recent encounters</Subheader>
          <DataTable
            rows={(row.recent_encounters ?? []) as unknown as Record<string, unknown>[]}
            columns={Object.keys((row.recent_encounters ?? [])[0] ?? {}).map((key) => ({ key }))}
          />

          <Subheader>Shot map</Subheader>
          {locations.length > 0 ? (
            <>
              <Plot data={wagonWheel(locations).traces} layout={wagonWheel(locations).layout} />
              <Caption>
                Shot locations supplied by {locations[0].source ?? "an approved provider"}.
              </Caption>
            </>
          ) : (
            <Info>
              Shot locations are not enabled because no licensed location provider is configured.
            </Info>
          )}
        </>
      ) : null}
    </div>
  );
}
