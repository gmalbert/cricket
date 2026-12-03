/* Port of predictions.py status_page — the "Status" landing view. */

import { useData } from "../data/siteData";
import type { CompetitionStatusRow, MatchRecord } from "../data/types";
import { statusRows } from "../data/logic";
import { formatEasternTimestamp, isStale } from "../data/format";
import {
  Caption,
  Columns,
  DataTable,
  Info,
  Metric,
  Subheader,
  Title,
} from "../components/ui";

export function StatusPage() {
  const lastUpdated = useData<{ timestamp?: string }>("last_updated");
  const todays = useData<MatchRecord[]>("todays_matches");
  const competitions = useData<{ competitions?: Record<string, CompetitionStatusRow> }>(
    "competition_status",
  );

  const lastMeta = lastUpdated.envelope?.generated_at
    ? lastUpdated.envelope
    : todays.envelope;
  const generatedAt = lastMeta?.generated_at ?? null;
  const stale = isStale(generatedAt ?? undefined, 24);
  const simulated =
    (lastUpdated.envelope?.is_mock ?? false) || (todays.envelope?.is_mock ?? false);

  // Production deployment: the dev-only "Simulated data" branch never applies.
  const statusLabel = stale ? "Needs refresh" : "Live";
  const appEnv = (lastMeta?.app_env ?? "production").replace(/\b\w/g, (c) => c.toUpperCase());
  const hasMatches = Array.isArray(todays.envelope?.data) && todays.envelope.data.length > 0;

  const rows = competitions.envelope?.data?.competitions
    ? statusRows(competitions.envelope.data.competitions)
    : [];

  return (
    <div>
      <Title>Wicket Oracle</Title>
      <div className="wo-md">
        <span className="wo-kicker">Cricket betting analytics · system status</span>
      </div>
      <Columns count={3}>
        <Metric
          label="System"
          value={statusLabel}
          help="Status reflects the most recent cached pipeline output."
        />
        <Metric label="Environment" value={appEnv} />
        <Metric label="Model" value={hasMatches ? "h2h-v1" : "Not available"} />
      </Columns>
      {generatedAt ? (
        <div className="wo-md">
          <strong>Last pipeline update:</strong> {formatEasternTimestamp(generatedAt)}
        </div>
      ) : null}
      {simulated ? (
        <Info>Simulated data was detected in the latest pipeline export.</Info>
      ) : null}
      <Subheader>Competition coverage</Subheader>
      {rows.length > 0 ? (
        <DataTable
          rows={rows}
          columns={[
            { key: "Competition" },
            { key: "Status" },
            { key: "Fixtures", num: true },
            { key: "Markets", num: true },
            { key: "Value bets", num: true },
          ]}
        />
      ) : (
        <Info>No competition status has been cached yet.</Info>
      )}
      <Subheader>What’s where</Subheader>
      <Caption>
        Use the grouped sidebar navigation to move between live matches, betting markets, team/tournament research, and model diagnostics.
      </Caption>
    </div>
  );
}
