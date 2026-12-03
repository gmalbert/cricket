/* Port of pages_app/team_deep_dive.py — per-team form, phases, venue record,
 * and head-to-head. Computed research tabs come from the nightly export
 * (team_deep_dive.json); live form comes from the team_form cache. */
import { useMemo, useState } from "react";
import { Plot } from "../components/Plot";
import {
  Columns,
  DataTable,
  Divider,
  Markdown,
  Metric,
  Select,
  Subheader,
  Tabs,
  Title,
} from "../components/ui";
import { useData } from "../data/siteData";
import { IPL_TEAMS_2026, FormEntry } from "../data/staticData";
import type {
  TeamDeepDiveComputed,
} from "../data/pageTypes";

const TAB_LABELS = ["Form Table", "Phase Breakdown", "Venue Record", "Head-to-Head"];

/** utils.data.get_team_form row shaping (production: cached rows or empty). */
function toFormRows(raw: unknown): FormEntry[] {
  if (!Array.isArray(raw)) {
    return [];
  }
  return raw.slice(0, 10).map((entry, index) => {
    const row = (entry ?? {}) as Record<string, unknown>;
    return {
      match: index + 1,
      opponent: String(row.opponent ?? "Unknown"),
      result: String(row.result ?? "W"),
      score: Number(row.score ?? 160),
      opp_score: Number(row.opp_score ?? 155),
      powerplay_runs: Number(row.powerplay_runs || 52),
      death_economy: Number(row.death_economy || 10.2),
      date: String(row.date ?? ""),
    };
  });
}

export function TeamDeepDivePage() {
  const teamForm = useData<Record<string, unknown[]>>("team_form");
  const computed = useData<Record<string, TeamDeepDiveComputed>>("team_deep_dive");

  const [team, setTeam] = useState(IPL_TEAMS_2026[0]);
  const [activeTab, setActiveTab] = useState(0);
  const [opponent, setOpponent] = useState<string>("");

  const form = useMemo(
    () => toFormRows(teamForm.envelope?.data?.[team]),
    [teamForm.envelope, team],
  );

  const wins = form.filter((row) => row.result === "W").length;
  const avgScore = form.length > 0 ? Math.trunc(form.reduce((total, row) => total + row.score, 0) / form.length) : null;
  const avgPowerplay =
    form.length > 0 ? Math.trunc(form.reduce((total, row) => total + row.powerplay_runs, 0) / form.length) : null;
  const avgDeath =
    form.length > 0
      ? (form.reduce((total, row) => total + row.death_economy, 0) / form.length).toFixed(2)
      : "N/A";

  const teamComputed = computed.envelope?.data?.[team];
  const opponents = IPL_TEAMS_2026.filter((name) => name !== team);
  const activeOpponent = opponent || opponents[0];
  const h2hRows = teamComputed?.h2h?.[activeOpponent] ?? [];
  const h2hWins = h2hRows.filter((row) => row.Result === "W").length;

  return (
    <div>
      <Title>📊 Team Deep Dive</Title>
      <Select
        label="Select Team"
        options={IPL_TEAMS_2026}
        value={team}
        onChange={(value) => {
          setTeam(value);
          setOpponent("");
        }}
      />
      <Divider />
      <Columns count={4}>
        <Metric label="Last 10 Win Rate" value={`${wins}/10`} />
        <Metric label="Avg Score" value={avgScore ?? "N/A"} />
        <Metric label="Avg Powerplay Runs" value={avgPowerplay ?? "N/A"} />
        <Metric label="Death Overs Economy" value={avgDeath} />
      </Columns>
      <Divider />
      <Tabs labels={TAB_LABELS} active={activeTab} onChange={setActiveTab} />

      {activeTab === 0 ? (
        <>
          <Subheader>Last 10 T20 Results</Subheader>
          <DataTable
            rows={form as unknown as Record<string, unknown>[]}
            columns={[
              { key: "date", label: "Date" },
              { key: "opponent", label: "Opponent" },
              { key: "result", label: "Result", cellClass: (value) => (value === "W" ? "wo-cell-w" : value === "L" ? "wo-cell-l" : "") },
              { key: "score", label: "Score", num: true },
              { key: "opp_score", label: "Opp Score", num: true },
              { key: "powerplay_runs", label: "Powerplay Runs", num: true },
              { key: "death_economy", label: "Death Economy", num: true },
            ]}
          />
        </>
      ) : null}

      {activeTab === 1 ? (
        <>
          <Subheader>Phase-by-Phase Scoring Breakdown</Subheader>
          {teamComputed ? (
            <>
              <Plot
                data={[
                  {
                    type: "bar",
                    name: "Avg Runs",
                    x: teamComputed.phase_breakdown.phases,
                    y: teamComputed.phase_breakdown.avg_runs,
                    marker: { color: "#3498db" },
                  },
                  {
                    type: "bar",
                    name: "Avg Wickets",
                    x: teamComputed.phase_breakdown.phases,
                    y: teamComputed.phase_breakdown.avg_wickets,
                    marker: { color: "#e74c3c" },
                  },
                ]}
                layout={{
                  barmode: "group",
                  height: 350,
                  plot_bgcolor: "rgba(0,0,0,0)",
                  paper_bgcolor: "rgba(0,0,0,0)",
                }}
              />
              <Columns count={2}>
                <div>
                  <Markdown text="**Batting Phase Averages**" />
                  <DataTable
                    rows={teamComputed.phase_breakdown.phases.map((phase, index) => ({
                      Phase: phase,
                      "Avg Runs": teamComputed.phase_breakdown.avg_runs[index],
                      "Avg Wickets": teamComputed.phase_breakdown.avg_wickets[index],
                    }))}
                    columns={[
                      { key: "Phase" },
                      { key: "Avg Runs", num: true },
                      { key: "Avg Wickets", num: true },
                    ]}
                  />
                </div>
                <div>
                  <Markdown text="**Economy Rate by Phase (Bowling)**" />
                  <DataTable
                    rows={teamComputed.phase_breakdown.phases.map((phase, index) => ({
                      Phase: phase,
                      Economy: teamComputed.phase_breakdown.bowling_economy[index],
                    }))}
                    columns={[{ key: "Phase" }, { key: "Economy", num: true }]}
                  />
                </div>
              </Columns>
            </>
          ) : (
            <DataTable rows={[]} columns={[{ key: "Phase" }]} />
          )}
        </>
      ) : null}

      {activeTab === 2 ? (
        <>
          <Subheader>Venue Record</Subheader>
          <DataTable
            rows={Object.entries(teamComputed?.venue_records ?? {}).map(([venue, record]) => ({
              Venue: venue,
              ...record,
            }))}
            columns={[
              { key: "Venue" },
              { key: "Played", num: true },
              { key: "Won", num: true },
              { key: "Lost", num: true },
              { key: "Win%" },
              { key: "Avg Score", num: true },
            ]}
          />
        </>
      ) : null}

      {activeTab === 3 ? (
        <>
          <Subheader>Head-to-Head vs All Teams (Last 10 T20s)</Subheader>
          <Select label="Select Opponent" options={opponents} value={activeOpponent} onChange={setOpponent} />
          <Markdown
            text={`**${team}** leads **${activeOpponent}**: ${h2hWins}–${10 - h2hWins}`}
          />
          <DataTable
            rows={h2hRows.map((row) => ({
              Date: row.Date,
              Result: row.Result,
              [`${team} Score`]: row.team_score,
              [`${activeOpponent} Score`]: row.opp_score,
              Venue: row.Venue,
            }))}
            columns={[
              { key: "Date" },
              { key: "Result", cellClass: (value) => (value === "W" ? "wo-cell-w" : value === "L" ? "wo-cell-l" : "") },
              { key: `${team} Score`, num: true },
              { key: `${activeOpponent} Score`, num: true },
              { key: "Venue" },
            ]}
          />
        </>
      ) : null}
    </div>
  );
}
