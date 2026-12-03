/* Port of pages_app/todays_matches.py — format-aware match cards with
 * explicit research-market status. */

import { useMemo, useState } from "react";
import { Plot } from "../components/Plot";
import {
  Caption,
  Columns,
  DataTable,
  Expander,
  Info,
  Metric,
  Select,
  Subheader,
  Title,
  Warning,
  WoTime,
} from "../components/ui";
import { useData } from "../data/siteData";
import { filterToCurrentFixtures } from "../data/logic";
import { formatEasternTimestamp, percentCompact } from "../data/format";
import type {
  CompetitionOption,
  MatchHub,
  MatchRecord,
  ScheduleRow,
} from "../data/pageTypes";

export function TodaysMatchesPage() {
  const todays = useData<MatchRecord[]>("todays_matches");
  const schedule = useData<ScheduleRow[]>("schedule");
  const options = useData<CompetitionOption[]>("competition_options");
  const hubs = useData<{ matches?: Record<string, MatchHub> }>("match_hubs");
  const previews = useData<Record<string, { text?: string; provider?: string; model?: string }>>(
    "match_previews",
  );

  const [competition, setCompetition] = useState("All competitions");

  const competitionNames = useMemo(
    () => ["All competitions", ...(options.envelope?.data ?? []).map((item) => item.name)],
    [options.envelope],
  );

  const matches = useMemo(
    () =>
      filterToCurrentFixtures(
        todays.envelope?.data ?? null,
        schedule.envelope?.data ?? null,
      ),
    [todays.envelope, schedule.envelope],
  );

  const filtered = useMemo(() => {
    if (matches === null) {
      return null;
    }
    if (competition === "All competitions") {
      return matches;
    }
    return matches.filter((match) => match.competition_name === competition);
  }, [matches, competition]);

  const metadata = todays.envelope;
  const simulated = metadata?.is_mock ?? false;
  const generatedAt = metadata?.generated_at ?? null;
  const runId = String(metadata?.source_run_id ?? "N/A");

  return (
    <div>
      <Title>Today’s Matches</Title>
      <Caption>
        Format-aware research forecasts, scenario ranges, and captured market context
      </Caption>
      <Warning>
        Match-winner betting is disabled. Probabilities are research outputs, not betting
        recommendations.
      </Warning>
      {simulated ? <Warning>Simulated development data is being shown.</Warning> : null}
      {generatedAt ? (
        <Caption>
          Updated {formatEasternTimestamp(generatedAt)} · run {runId.slice(0, 8)}
        </Caption>
      ) : null}

      {matches === null ? (
        <Info>No match data is available. Run the pipeline to generate forecasts.</Info>
      ) : (
        <>
          <Select
            label="Competition"
            options={competitionNames}
            value={competition}
            onChange={setCompetition}
          />
          {filtered !== null && filtered.length === 0 ? (
            <Info>No fixtures are scheduled for {competition}.</Info>
          ) : null}
          {(filtered ?? []).map((match, index) => {
            const matchId = String(match.match_id ?? index);
            const hub = hubs.envelope?.data?.matches?.[matchId] ?? null;
            const preview = previews.envelope?.data?.[matchId] ?? null;
            const formatName = String(match.format ?? "T20");
            const horizon = String(match.forecast_horizon ?? "pre_toss").replace(/_/g, " ");
            return (
              <Expander
                key={matchId}
                defaultOpen={index === 0}
                title={`[${match.competition_name ?? "Cricket"}] ${match.team1} vs ${match.team2} · ${formatName} · ${horizon}`}
              >
                <WoTime value={match.time ?? null} label="Scheduled" />
                <Columns count={2} ratio="16-1">
                  <div>
                    <Plot
                      data={[
                        {
                          type: "bar",
                          x: [match.team1, match.team2],
                          y: [match.team1_win_prob * 100, match.team2_win_prob * 100],
                          marker: { color: ["#0e7490", "#64748b"] },
                          text: [
                            percentCompact(match.team1_win_prob),
                            percentCompact(match.team2_win_prob),
                          ],
                          textposition: "auto",
                        },
                      ]}
                      layout={{
                        height: 250,
                        yaxis: { title: "Win probability", range: [0, 100] },
                        margin: { l: 10, r: 10, t: 10, b: 10 },
                      }}
                    />
                    <DataTable
                      rows={[
                        {
                          Team: match.team1,
                          Model: percentCompact(match.team1_win_prob),
                          "Captured implied": match.dk_implied_prob_team1 ?? null,
                          Status: "Disabled",
                        },
                        {
                          Team: match.team2,
                          Model: percentCompact(match.team2_win_prob),
                          "Captured implied": match.dk_implied_prob_team2 ?? null,
                          Status: "Disabled",
                        },
                      ]}
                      columns={[
                        { key: "Team" },
                        { key: "Model" },
                        { key: "Captured implied", format: (value) => (value === null ? "—" : percentCompact(value)) },
                        { key: "Status" },
                      ]}
                    />
                    {match.draftkings_available ? (
                      <Caption>
                        Captured prices are retained for calibration and CLV research only.
                      </Caption>
                    ) : (
                      <Info>
                        No timestamped head-to-head price is cached for this fixture.
                      </Info>
                    )}
                  </div>
                  <div>
                    <Metric
                      label="Projected first innings"
                      value={match.predicted_first_innings ?? "N/A"}
                    />
                    <Metric label="Projected match total" value={match.predicted_total ?? "N/A"} />
                    <Caption>Totals status: research-only</Caption>
                    <Metric
                      label="Pitch"
                      value={String(match.pitch_type ?? "neutral").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}
                    />
                    <Metric
                      label="Dew factor"
                      value={`${Number(match.dew_factor ?? 1.0).toFixed(3)}×`}
                    />
                    {match.temperature !== null && match.temperature !== undefined ? (
                      <Metric label="Temperature" value={`${match.temperature}°C`} />
                    ) : null}
                    {match.humidity !== null && match.humidity !== undefined ? (
                      <Metric label="Humidity" value={`${match.humidity}%`} />
                    ) : null}
                  </div>
                </Columns>

                {Array.isArray(match.toss_scenarios) && match.toss_scenarios.length > 0 && !match.toss_winner ? (
                  <>
                    <Subheader>Pre-toss scenarios</Subheader>
                    <DataTable
                      rows={match.toss_scenarios as unknown as Record<string, unknown>[]}
                      columns={["decision", "team1_probability", "pitch_degradation", "dew_multiplier"].map((key) => ({
                        key,
                        label: key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
                      }))}
                    />
                  </>
                ) : match.toss_winner ? (
                  <Info>
                    {match.toss_winner} won the toss and chose to {match.toss_decision ?? "decide"}.
                  </Info>
                ) : null}
                {!match.lineup_confirmed ? (
                  <Info>
                    Playing XI is unconfirmed; player forecasts follow the abstention path.
                  </Info>
                ) : null}

                {hub?.key_rivalries && hub.key_rivalries.length > 0 ? (
                  <>
                    <Subheader>Historical batter-bowler evidence</Subheader>
                    <DataTable
                      rows={hub.key_rivalries}
                      columns={["batter", "bowler", "legal_balls", "strike_rate", "dismissals", "sample_tier"]
                        .map((key) => ({ key, num: key === "legal_balls" || key === "dismissals" }))}
                    />
                  </>
                ) : null}
                {preview ? (
                  <>
                    <Subheader>Automated preview</Subheader>
                    <div className="wo-md">{preview.text}</div>
                    <Caption>Provider: {preview.provider ?? "deterministic"}</Caption>
                  </>
                ) : null}
              </Expander>
            );
          })}
        </>
      )}
    </div>
  );
}
