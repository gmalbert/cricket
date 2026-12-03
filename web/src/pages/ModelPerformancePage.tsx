/* Port of pages_app/model_performance.py — evidence-only performance
 * dashboard fed by the reconciled point-in-time ledger. */

import { Plot } from "../components/Plot";
import {
  Caption,
  Columns,
  DataTable,
  ErrorAlert,
  Info,
  Metric,
  Subheader,
  Title,
} from "../components/ui";
import { useData } from "../data/siteData";
import { fixed, percent } from "../data/format";
import type { CalibrationBin, LedgerRow, ModelHealth } from "../data/pageTypes";

function metricText(value: number | null | undefined, percentMode = false): string {
  if (value === null || value === undefined) {
    return "N/A";
  }
  return percentMode ? percent(value, 2) : fixed(value, 4);
}

export function ModelPerformancePage() {
  const ledgerEnvelope = useData<LedgerRow[]>("prediction_log");
  const healthEnvelope = useData<ModelHealth>("model_health");

  const ledger = ledgerEnvelope.envelope?.data ?? [];
  const health = healthEnvelope.envelope?.data ?? {};
  const metrics = health.probability_metrics ?? {};

  const gateRows = Object.entries(health.release_gates ?? {}).map(([market, gate]) => ({
    Market: market.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
    Passed: gate.passed ? "True" : "False",
    Settled: gate.n_settled ?? 0,
    "Forward seasons": (gate.forward_seasons ?? []).length,
    "Mean CLV": gate.mean_clv ?? "—",
    "ROI / unit": gate.roi ?? "—",
    Reasons: (gate.reasons ?? []).join("; "),
  }));

  const bins = metrics.calibration?.bins ?? [];
  const chartRows = bins.map((bin: CalibrationBin) => ({
    "Forecast probability": bin.forecast,
    "Observed frequency": bin.observed,
    Samples: bin.n,
  }));

  const ledgerFields = [
    "forecast_at",
    "match_id",
    "market",
    "market_status",
    "forecast_horizon",
    "probability",
    "captured_price",
    "odds_timestamp",
    "settled",
    "profit",
    "clv",
  ];
  const visibleFields =
    ledger.length > 0 ? ledgerFields.filter((field) => field in ledger[0]) : ledgerFields;

  return (
    <div>
      <Title>Model Performance &amp; Backtesting</Title>
      <ErrorAlert>
        Match-winner publishing is disabled. Totals and in-play remain research-only; props and
        futures are unavailable.
      </ErrorAlert>
      <Caption>
        This dashboard uses only timestamped production forecasts and reconciled outcomes.
        Missing prices or settlements remain missing—no -110 proxy, synthetic ROI, or simulated
        confusion matrix is substituted.
      </Caption>

      <Columns count={5}>
        <Metric label="Ledger rows" value={health.ledger_rows ?? ledger.length} />
        <Metric label="Settled winners" value={health.settled_winners ?? 0} />
        <Metric label="Brier score" value={metricText(metrics.brier)} />
        <Metric label="Log loss" value={metricText(metrics.log_loss)} />
        <Metric label="Mean CLV" value={metricText(health.mean_clv ?? null, true)} />
      </Columns>

      {ledger.length === 0 ? (
        <Info>No point-in-time forecasts have been logged yet. Run the nightly pipeline.</Info>
      ) : !(health.settled_winners ?? 0) ? (
        <Info>Forecasts are logged, but there are not yet reconciled winner outcomes.</Info>
      ) : null}

      <Subheader>Release gates</Subheader>
      {gateRows.length > 0 ? (
        <DataTable
          rows={gateRows}
          columns={[
            { key: "Market" },
            { key: "Passed" },
            { key: "Settled", num: true },
            { key: "Forward seasons", num: true },
            { key: "Mean CLV", num: true },
            { key: "ROI / unit", num: true },
            { key: "Reasons" },
          ]}
        />
      ) : null}

      <Subheader>Observed calibration</Subheader>
      {bins.length > 0 ? (
        <>
          <Plot
            data={[
              {
                type: "scatter",
                mode: "lines",
                x: chartRows.map((row) => row["Forecast probability"]),
                y: chartRows.map((row) => row["Observed frequency"]),
              },
            ]}
            layout={{
              xaxis: { title: "Forecast probability" },
              yaxis: { title: "Observed frequency" },
              margin: { l: 40, r: 20, t: 20, b: 40 },
            }}
          />
          <DataTable
            rows={chartRows as unknown as Record<string, unknown>[]}
            columns={[
              { key: "Forecast probability", num: true },
              { key: "Observed frequency", num: true },
              { key: "Samples", num: true },
            ]}
          />
        </>
      ) : (
        <Info>Calibration appears only after real outcomes have been reconciled.</Info>
      )}

      <Subheader>Point-in-time ledger</Subheader>
      {ledger.length > 0 ? (
        <DataTable
          rows={ledger.slice(-250) as unknown as Record<string, unknown>[]}
          columns={visibleFields.map((key) => ({ key }))}
        />
      ) : null}
    </div>
  );
}
