/* Port of pages_app/match_hub.py — model, market, conditions, props, and
 * historical player matchups in one cached research view. */

import { useMemo, useState } from "react";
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
import { percent } from "../data/format";
import type { FormRow, MatchHub, MatchPreview } from "../data/pageTypes";

function pctValue(value: unknown): string {
  return percent(value);
}

export function MatchHubPage() {
  const hubsEnvelope = useData<{ matches?: Record<string, MatchHub> }>("match_hubs");
  const previews = useData<Record<string, MatchPreview>>("match_previews");

  const hubs = hubsEnvelope.envelope?.data?.matches ?? {};
  const hubIds = useMemo(() => Object.keys(hubs), [hubs]);

  const [matchId, setMatchId] = useState("");
  const selectedId = matchId || hubIds[0] || "";
  const hub = hubs[selectedId];

  const labels = useMemo(() => {
    const entries: Record<string, string> = {};
    for (const [id, value] of Object.entries(hubs)) {
      const match = value.match ?? {};
      entries[id] = `${(match.team1 as string) ?? "TBD"} vs ${(match.team2 as string) ?? "TBD"} — ${(match.venue as string) ?? "Venue TBD"}`;
    }
    return entries;
  }, [hubs]);

  const [tossDecision, setTossDecision] = useState<string | null>(null);

  if (!hub) {
    return (
      <div>
        <Title>🧭 Match Hub</Title>
        <Caption>
          Model, market, conditions, props, and historical player matchups in one cached
          research view.
        </Caption>
        <Info>No Match Hub is cached yet. Run the pipeline to generate one.</Info>
      </div>
    );
  }

  const match = hub.match ?? {};
  const prediction = hub.prediction ?? {};
  const market = hub.market ?? {};
  const team1 = (match.team1 as string) ?? "Team 1";
  const team2 = (match.team2 as string) ?? "Team 2";

  const scenarios = (prediction.toss_scenarios as { decision: string; [key: string]: unknown }[]) ?? [];
  const scenarioDecision =
    tossDecision ?? (scenarios.length > 0 ? scenarios[0].decision : null);
  const selectedScenario = scenarios.find((row) => row.decision === scenarioDecision);

  const preview = previews.envelope?.data?.[selectedId];

  return (
    <div>
      <Title>🧭 Match Hub</Title>
      <Caption>
        Model, market, conditions, props, and historical player matchups in one cached
        research view.
      </Caption>
      <Select
        label="Select match"
        options={hubIds.map((id) => ({ value: id, label: labels[id] ?? id }))}
        value={selectedId}
        onChange={setMatchId}
      />

      <Columns count={4}>
        <Metric label={team1} value={pctValue(prediction.team1_win_prob)} />
        <Metric label={team2} value={pctValue(prediction.team2_win_prob)} />
        <Metric label="Projected total" value={(prediction.predicted_total as number) ?? "N/A"} />
        <Metric label="Market total" value={(market.total_line as number) ?? "N/A"} />
      </Columns>
      <Warning>
        Winner market: disabled · Totals: research-only · Staking: flat paper only
      </Warning>

      {scenarios.length > 0 && !match.toss_winner ? (
        <>
          <Subheader>Playing-XI / toss scenarios</Subheader>
          <div className="wo-widget">
            <label className="wo-widget-label">Assumed toss decision</label>
            <div className="wo-segmented">
              {scenarios.map((row) => (
                <button
                  key={row.decision}
                  type="button"
                  className={row.decision === scenarioDecision ? "active" : ""}
                  onClick={() => setTossDecision(row.decision)}
                >
                  {row.decision}
                </button>
              ))}
            </div>
          </div>
          <Metric
            label={`${team1} scenario probability`}
            value={pctValue(selectedScenario?.team1_probability)}
          />
          {!match.lineup_confirmed ? (
            <Info>Playing XI is unconfirmed; player-level forecasts abstain.</Info>
          ) : null}
        </>
      ) : null}

      <Subheader>Conditions</Subheader>
      <Columns count={4}>
        <Metric label="Venue average" value={(hub.venue?.avg_first_innings as number) ?? "N/A"} />
        <Metric label="Chasing win rate" value={pctValue(hub.venue?.chase_win_rate)} />
        <Metric
          label="Temperature"
          value={hub.weather?.temperature != null ? `${hub.weather?.temperature}°C` : "N/A"}
        />
        <Metric label="Dew" value={hub.weather?.dew_flag ? "Expected" : "Not expected"} />
      </Columns>

      <Subheader>Recent team form</Subheader>
      <Columns count={2}>
        {(["team1", "team2"] as const).map((teamKey, index) => {
          const teamName = index === 0 ? team1 : team2;
          const rows = (hub.team_form?.[teamKey] ?? []) as FormRow[];
          const displayKeys = ["date", "opponent", "result", "score", "opp_score"] as const;
          return (
            <div key={teamKey}>
              <div className="wo-md">
                <strong>{teamName}</strong>
              </div>
              {rows.length === 0 ? (
                <Caption>No recent form cached.</Caption>
              ) : (
                <DataTable
                  rows={rows as unknown as Record<string, unknown>[]}
                  columns={displayKeys.map((key) => ({ key, label: key.replace(/_/g, " ") }))}
                />
              )}
            </div>
          );
        })}
      </Columns>

      <Subheader>Key historical battles</Subheader>
      {(hub.key_rivalries ?? []).length === 0 ? (
        <Info>No confirmed historical player pairings are available for this fixture.</Info>
      ) : (
        <DataTable
          rows={(hub.key_rivalries ?? []) as Record<string, unknown>[]}
          columns={["batter", "bowler", "legal_balls", "runs_off_bat", "dismissals", "score_label", "sample_tier"].map(
            (key) => ({ key, num: ["legal_balls", "runs_off_bat", "dismissals"].includes(key) }),
          )}
        />
      )}

      <Subheader>Top model-vs-market props</Subheader>
      {(hub.top_props ?? []).length === 0 ? (
        <Caption>No player props are cached for this fixture.</Caption>
      ) : (
        <DataTable
          rows={(hub.top_props ?? []) as Record<string, unknown>[]}
          columns={Object.keys((hub.top_props ?? [])[0] ?? {}).map((key) => ({ key }))}
        />
      )}

      {hub.data_status
        ? (() => {
            const unavailable = Object.entries(hub.data_status)
              .filter(([, status]) => status !== "available")
              .map(([name]) => name);
            return unavailable.length > 0 ? (
              <Caption>Unavailable cached inputs: {unavailable.join(", ")}.</Caption>
            ) : null;
          })()
        : null}

      {preview ? (
        <>
          <Subheader>Automated preview</Subheader>
          <div className="wo-md">{preview.text}</div>
          <Caption>
            Provider: {preview.provider ?? "deterministic"}
            {preview.model ? ` · ${preview.model}` : ""}
          </Caption>
        </>
      ) : null}
    </div>
  );
}
