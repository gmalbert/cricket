/* Port of pages_app/fixtures_table.py — points table, full schedule, and
 * Monte Carlo playoff probabilities with all four inner tabs. */

import { useMemo, useState } from "react";
import { Plot } from "../components/Plot";
import {
  Caption,
  Checkbox,
  Columns,
  DataTable,
  Divider,
  Info,
  Markdown,
  Metric,
  Select,
  Subheader,
  Tabs,
  Title,
} from "../components/ui";
import { useData } from "../data/siteData";
import type {
  MatchImportanceRow,
  PointsTableRow,
  PlayoffProbabilities,
  ScheduleRow,
  TeamResult,
} from "../data/pageTypes";

const QUALIFY_GREEN = "#2ecc71";
const DANGER_RED = "#e74c3c";
const WARNING_ORANGE = "#f39c12";
const NEUTRAL_BLUE = "#3498db";

const POS_COLORS = [
  QUALIFY_GREEN,
  "#27ae60",
  WARNING_ORANGE,
  "#e67e22",
  DANGER_RED,
  "#c0392b",
  "#8e44ad",
  "#2980b9",
  "#1abc9c",
  "#95a5a6",
];

const transparent = { plot_bgcolor: "rgba(0,0,0,0)", paper_bgcolor: "rgba(0,0,0,0)" };

export function FixturesTablePage() {
  const pointsEnvelope = useData<PointsTableRow[]>("points_table");
  const scheduleEnvelope = useData<ScheduleRow[]>("schedule");
  const playoffsEnvelope = useData<PlayoffProbabilities>("playoff_probabilities");

  const [activeTab, setActiveTab] = useState(0);
  const [filterTeam, setFilterTeam] = useState("All Teams");
  const [showUpcoming, setShowUpcoming] = useState(false);

  const points = pointsEnvelope.envelope?.data ?? [];
  const schedule = scheduleEnvelope.envelope?.data ?? [];
  const mc = playoffsEnvelope.envelope?.data ?? null;

  const pointsColumns = ["Pos", "Team", "P", "W", "L", "NRR", "Pts"];
  const pointsSchemaOk =
    points.length > 0 && pointsColumns.every((column) => column in points[0]);

  const allTeams = useMemo(() => {
    const teams = new Set<string>();
    for (const row of schedule) {
      if (row.team1) teams.add(row.team1);
      if (row.team2) teams.add(row.team2);
    }
    return Array.from(teams).sort();
  }, [schedule]);

  const filteredSchedule = useMemo(() => {
    let rows = schedule;
    if (filterTeam !== "All Teams") {
      rows = rows.filter((row) => row.team1 === filterTeam || row.team2 === filterTeam);
    }
    if (showUpcoming) {
      rows = rows.filter((row) => !row.played);
    }
    return rows.map((row) => {
      let prediction: string;
      if (row.played && row.winner) {
        prediction = `✅ ${row.winner}`;
      } else {
        const p1 = row.team1_win_prob ?? 0.5;
        const p2 = row.team2_win_prob ?? 0.5;
        prediction = `🏏 ${(p1 * 100).toFixed(0)}% / ${(p2 * 100).toFixed(0)}%`;
      }
      return {
        "#": row.match,
        Date: row.date,
        "Team 1": row.team1,
        "Team 2": row.team2,
        Venue: row.venue,
        "Prediction / Result": prediction,
      };
    });
  }, [schedule, filterTeam, showUpcoming]);

  const scheduleSchemaOk =
    schedule.length > 0 &&
    ["match", "date", "team1", "team2", "venue", "played"].every((column) => column in schedule[0]);

  const teamResults = useMemo(
    () => [...(mc?.team_results ?? [])].sort((a, b) => b.qualify_prob - a.qualify_prob),
    [mc],
  );

  const [innerTab, setInnerTab] = useState(0);
  const [detailTeam, setDetailTeam] = useState("");

  const teamsList = (mc?.team_results ?? []).map((row) => row.team);
  const activeDetailTeam = detailTeam || teamsList[0] || "";
  const detailRow: TeamResult | undefined = (mc?.team_results ?? []).find(
    (row) => row.team === activeDetailTeam,
  );
  const matchImportance = (mc?.match_importance ?? []) as MatchImportanceRow[];

  return (
    <div>
      <Title>📅 Fixtures &amp; Tournament Table</Title>
      <Tabs
        labels={["Points Table", "Full Schedule", "Playoff Probabilities"]}
        active={activeTab}
        onChange={setActiveTab}
      />

      {activeTab === 0 ? (
        <>
          <Subheader>IPL 2026 Points Table</Subheader>
          {points.length === 0 ? (
            <Info>
              📭 No points-table data available. Run the data pipeline to generate the points
              table.
            </Info>
          ) : !pointsSchemaOk ? (
            <Info>The cached points table has an unexpected schema.</Info>
          ) : (
            <>
              <DataTable
                rows={points as unknown as Record<string, unknown>[]}
                columns={pointsColumns.map((key) => ({ key, num: key !== "Team" }))}
                rowClass={(row) => (Number(row.Pos) <= 4 ? "wo-cell-playoff" : "")}
              />
              <Caption>🟢 Green = Playoff qualification zone (Top 4)</Caption>
            </>
          )}
        </>
      ) : null}

      {activeTab === 1 ? (
        <>
          <Subheader>Full IPL 2026 Schedule</Subheader>
          {schedule.length === 0 ? (
            <Info>📭 No schedule data available. Run the data pipeline to generate it.</Info>
          ) : !scheduleSchemaOk ? (
            <Info>The cached schedule has an unexpected schema.</Info>
          ) : (
            <>
              <Select
                label="Filter by Team"
                options={["All Teams", ...allTeams]}
                value={filterTeam}
                onChange={setFilterTeam}
              />
              <Checkbox
                label="Show only upcoming matches"
                checked={showUpcoming}
                onChange={setShowUpcoming}
              />
              <DataTable
                rows={filteredSchedule as unknown as Record<string, unknown>[]}
                columns={[
                  { key: "#", num: true },
                  { key: "Date" },
                  { key: "Team 1" },
                  { key: "Team 2" },
                  { key: "Venue" },
                  { key: "Prediction / Result" },
                ]}
              />
            </>
          )}
        </>
      ) : null}

      {activeTab === 2 ? (
        <>
          {mc ? null : <Info>No cached simulation found — run the nightly pipeline to use real data.</Info>}
          {!mc || !mc.team_results || mc.team_results.length === 0 ? (
            <Info>Simulation failed — no results available.</Info>
          ) : (
            <>
              <Columns count={3}>
                <Metric label="Simulations Run" value={(mc.n_simulations ?? 0).toLocaleString()} />
                <Metric label="Remaining Matches" value={mc.remaining_matches ?? 0} />
                <Metric label="Teams Tracked" value={mc.team_results?.length ?? 0} />
              </Columns>
              <Divider />
              <Tabs
                labels={["Qualification Odds", "Title Race", "Position Distribution", "Match Importance"]}
                active={innerTab}
                onChange={setInnerTab}
              />

              {innerTab === 0 ? (
                <>
                  <Subheader>Playoff Qualification Probability</Subheader>
                  <Plot
                    data={[
                      {
                        type: "bar",
                        x: teamResults.map((row) => row.team),
                        y: teamResults.map((row) => row.qualify_prob * 100),
                        marker: {
                          color: teamResults.map((row) =>
                            row.qualify_prob >= 0.6
                              ? QUALIFY_GREEN
                              : row.qualify_prob >= 0.35
                                ? WARNING_ORANGE
                                : DANGER_RED,
                          ),
                        },
                        text: teamResults.map((row) => `${(row.qualify_prob * 100).toFixed(1)}%`),
                        textposition: "auto",
                      },
                    ]}
                    layout={{
                      ...transparent,
                      yaxis: { title: "Qualification Probability (%)", range: [0, 105] },
                      xaxis: { tickangle: -30 },
                      height: 420,
                      shapes: [
                        {
                          type: "line",
                          y0: 50,
                          y1: 50,
                          xref: "paper",
                          x0: 0,
                          x1: 1,
                          line: { dash: "dash", color: "gray" },
                        },
                      ],
                      annotations: [
                        {
                          text: "50% line",
                          xref: "paper",
                          x: 1,
                          y: 50,
                          showarrow: false,
                          xanchor: "right",
                        },
                      ],
                    }}
                  />
                  <DataTable
                    rows={teamResults.map((row) => ({
                      Team: row.team,
                      "Current Pts": row.current_pts ?? 0,
                      "Games Left": row.games_remaining ?? 0,
                      "Qualify %": `${(row.qualify_prob * 100).toFixed(1)}%`,
                      "Avg Finish": (row.avg_finish ?? 0).toFixed(2),
                      "Avg Final Pts": (row.avg_final_pts ?? 0).toFixed(1),
                    }))}
                    columns={[
                      { key: "Team" },
                      { key: "Current Pts", num: true },
                      { key: "Games Left", num: true },
                      { key: "Qualify %" },
                      { key: "Avg Finish" },
                      { key: "Avg Final Pts" },
                    ]}
                    rowClass={(row) =>
                      parseFloat(String(row["Qualify %"])) >= 60
                        ? "wo-cell-qualify"
                        : parseFloat(String(row["Qualify %"])) <= 15
                          ? "wo-cell-danger"
                          : ""
                    }
                  />
                  <Subheader>Qualification Status</Subheader>
                  {(mc.team_results ?? []).map((row) => {
                    const qp = row.qualify_prob;
                    const gr = row.games_remaining ?? 0;
                    let status: string;
                    if (qp >= 0.99) {
                      status = "🏆 **Qualified** (effectively guaranteed)";
                    } else if (qp >= 0.75) {
                      status = `🟢 Strong position — ${(qp * 100).toFixed(0)}% chance`;
                    } else if (qp >= 0.4) {
                      status = `🟡 In contention — ${(qp * 100).toFixed(0)}% chance, ${gr} games left`;
                    } else if (qp > 0.05) {
                      status = `🔴 Long shot — ${(qp * 100).toFixed(0)}% chance`;
                    } else {
                      status = "⬛ Effectively eliminated";
                    }
                    return <Markdown key={row.team} text={`**${row.team}** — ${status}`} />;
                  })}
                </>
              ) : null}

              {innerTab === 1 ? (
                <>
                  <Subheader>
                    Tournament Title Probability (Finishing #1 in League Stage)
                  </Subheader>
                  <Plot
                    data={[
                      {
                        type: "bar",
                        x: teamResults.map((row) => row.team),
                        y: teamResults.map((row) => row.title_prob * 100),
                        marker: { color: NEUTRAL_BLUE },
                        text: teamResults.map((row) => `${(row.title_prob * 100).toFixed(1)}%`),
                        textposition: "auto",
                      },
                    ]}
                    layout={{
                      ...transparent,
                      yaxis: { title: "Title Probability (%)" },
                      xaxis: { tickangle: -30 },
                      height: 380,
                    }}
                  />
                  <DataTable
                    rows={(mc.team_results ?? []).map((row) => ({
                      Team: row.team,
                      "Qualify %": `${(row.qualify_prob * 100).toFixed(1)}%`,
                      "Title %": `${(row.title_prob * 100).toFixed(1)}%`,
                      Pts: row.current_pts ?? 0,
                      "Games Left": row.games_remaining ?? 0,
                      "Avg Finish": (row.avg_finish ?? 0).toFixed(2),
                    }))}
                    columns={[
                      { key: "Team" },
                      { key: "Qualify %" },
                      { key: "Title %" },
                      { key: "Pts", num: true },
                      { key: "Games Left", num: true },
                      { key: "Avg Finish" },
                    ]}
                  />
                </>
              ) : null}

              {innerTab === 2 ? (
                <>
                  <Subheader>Finishing Position Distribution</Subheader>
                  <Caption>
                    Stacked bars show how often each team finishes in each position across all
                    simulations.
                  </Caption>
                  <Plot
                    data={[1, 2, 3, 4, 5].map((pos) => ({
                      type: "bar",
                      name: `#${pos}`,
                      x: teamsList,
                      y: (mc.team_results ?? []).map((row) => row.position_dist?.[`P${pos}`] ?? 0),
                      marker: { color: POS_COLORS[pos - 1] },
                    }))}
                    layout={{
                      ...transparent,
                      barmode: "stack",
                      yaxis: { title: "Probability (%)" },
                      xaxis: { tickangle: -30 },
                      height: 420,
                      legend: { title: { text: "Position" } },
                    }}
                  />
                  <Select
                    label="Detailed view for team:"
                    options={teamsList}
                    value={activeDetailTeam}
                    onChange={setDetailTeam}
                  />
                  {detailRow ? (
                    <>
                      <Columns count={4}>
                        <Metric label="Qualify Prob" value={`${(detailRow.qualify_prob * 100).toFixed(1)}%`} />
                        <Metric label="Title Prob" value={`${(detailRow.title_prob * 100).toFixed(1)}%`} />
                        <Metric label="Avg Finish" value={(detailRow.avg_finish ?? 0).toFixed(2)} />
                        <Metric label="Avg Final Pts" value={(detailRow.avg_final_pts ?? 0).toFixed(1)} />
                      </Columns>
                      <DataTable
                        rows={Object.entries(detailRow.position_dist ?? {})
                          .sort(([a], [b]) => a.localeCompare(b))
                          .map(([key, value]) => ({
                            Position: `#${key.slice(1)}`,
                            Probability: `${value.toFixed(1)}%`,
                          }))}
                        columns={[{ key: "Position" }, { key: "Probability" }]}
                      />
                    </>
                  ) : null}
                </>
              ) : null}

              {innerTab === 3 ? (
                <>
                  <Subheader>Match Importance Ranking</Subheader>
                  <Caption>
                    Importance = average swing in playoff qualification probability when
                    forcing each team to win. Higher = more playoff-critical.
                  </Caption>
                  {matchImportance.length === 0 ? (
                    <Info>No remaining match importance data available.</Info>
                  ) : (
                    <>
                      <Plot
                        data={[
                          {
                            type: "bar",
                            x: matchImportance
                              .slice(0, 10)
                              .map((row) => `${row.team1} vs ${row.team2}`),
                            y: matchImportance.slice(0, 10).map((row) => (row.importance ?? 0) * 100),
                            marker: {
                              color: matchImportance.slice(0, 10).map((row) =>
                                (row.importance ?? 0) > 0.15
                                  ? QUALIFY_GREEN
                                  : (row.importance ?? 0) > 0.08
                                    ? WARNING_ORANGE
                                    : NEUTRAL_BLUE,
                              ),
                            },
                            text: matchImportance
                              .slice(0, 10)
                              .map((row) => `${((row.importance ?? 0) * 100).toFixed(1)}%`),
                            textposition: "auto",
                          },
                        ]}
                        layout={{
                          ...transparent,
                          yaxis: { title: "Importance Score (%)" },
                          xaxis: { tickangle: -35 },
                          height: 380,
                        }}
                      />
                      <DataTable
                        rows={matchImportance.map((row) => ({
                          "#": row.match,
                          Date: row.date,
                          "Team 1": row.team1,
                          "Team 2": row.team2,
                          Importance: `${((row.importance ?? 0) * 100).toFixed(1)}%`,
                          "T1 Qualify Swing": `${((row.t1_swing ?? 0) * 100).toFixed(1)}%`,
                          "T2 Qualify Swing": `${((row.t2_swing ?? 0) * 100).toFixed(1)}%`,
                        }))}
                        columns={[
                          { key: "#", num: true },
                          { key: "Date" },
                          { key: "Team 1" },
                          { key: "Team 2" },
                          { key: "Importance" },
                          { key: "T1 Qualify Swing" },
                          { key: "T2 Qualify Swing" },
                        ]}
                      />
                      {mc?.methodology ? (
                        <Markdown text={`*${mc.methodology}*`} />
                      ) : null}
                    </>
                  )}
                </>
              ) : null}
            </>
          )}
        </>
      ) : null}
    </div>
  );
}
