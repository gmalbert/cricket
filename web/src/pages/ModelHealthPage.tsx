/* Port of pages_app/model_health.py — operational model-health and coverage
 * dashboard. */

import { useData } from "../data/siteData";
import { Columns, DataTable, Info, JsonBlock, Metric, Subheader, Title, Warning } from "../components/ui";
import { fixed, percent } from "../data/format";
import type { DataCoverage, ModelHealth } from "../data/pageTypes";

export function ModelHealthPage() {
  const health = useData<ModelHealth>("model_health");
  const coverage = useData<DataCoverage>("data_coverage");

  const data = health.envelope?.data ?? {};
  const coverageData = coverage.envelope?.data ?? {};
  const status = data.status ?? "NOT RUN";

  const competitions = coverageData.competitions ?? {};
  const coverageRows = Object.entries(competitions).map(([slug, item]) => ({
    Competition: slug,
    ...(item as Record<string, unknown>),
  }));

  const brier = data.probability_metrics?.brier ?? null;
  const clv = data.mean_clv ?? null;

  return (
    <div>
      <Title>Model Health &amp; Coverage</Title>
      <Metric label="Health" value={status} />
      {data.flags && data.flags.length > 0 ? <Warning>{data.flags.join(" · ")}</Warning> : null}
      <Columns count={4}>
        <Metric label="Forecast ledger" value={data.ledger_rows ?? 0} />
        <Metric label="Settled winners" value={data.settled_winners ?? 0} />
        <Metric label="Brier" value={brier !== null ? fixed(brier, 3) : "N/A"} />
        <Metric label="Mean CLV" value={clv !== null ? percent(clv, 2) : "N/A"} />
      </Columns>
      <Subheader>Competition coverage</Subheader>
      {coverageRows.length > 0 ? (
        <DataTable
          rows={coverageRows}
          columns={Object.keys(coverageRows[0]).map((key) => ({ key }))}
        />
      ) : (
        <Info>No competition coverage artifact is cached.</Info>
      )}
      <Subheader>Feed accountability</Subheader>
      <JsonBlock
        value={{
          fixtures: coverageData.fixtures,
          odds_events: coverageData.odds_events,
          predictions_logged: coverageData.predictions_logged,
          abstention_supported: coverageData.abstention_supported,
        }}
      />
    </div>
  );
}
