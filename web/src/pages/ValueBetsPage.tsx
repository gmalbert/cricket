/* Port of pages_app/value_bets.py — release-gated betting market status. */

import { useData } from "../data/siteData";
import {
  Caption,
  DataTable,
  ErrorAlert,
  Info,
  Subheader,
  Title,
} from "../components/ui";
import { formatEasternTimestamp } from "../data/format";
import type { ModelHealth } from "../data/pageTypes";

type PolicyItem = {
  market?: string;
  status?: string;
  staking?: string;
  reason?: string;
};

export function ValueBetsPage() {
  const policy = useData<Record<string, PolicyItem>>("market_policy");
  const health = useData<ModelHealth>("model_health");

  const cachedPolicy = policy.envelope?.data ?? {};
  const rows = Object.entries(cachedPolicy).map(([name, item]) => ({
    Market: name.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
    Status: String(item.status ?? "unavailable").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
    Staking: String(item.staking ?? "none").replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
    Reason: item.reason ?? "",
  }));

  const gates = health.envelope?.data?.release_gates ?? {};
  const gateRows = Object.entries(gates).map(([market, gate]) => ({
    Market: market.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
    Passed: gate.passed ? "True" : "False",
    Settled: gate.n_settled ?? 0,
    "Forward seasons": (gate.forward_seasons ?? []).length,
    "Mean CLV": gate.mean_clv ?? "—",
    "Blocking reasons": (gate.reasons ?? []).join("; "),
  }));

  const generatedAt = policy.envelope?.generated_at ?? null;

  return (
    <div>
      <Title>Market Release Gates</Title>
      <Caption>Research forecasts are separated from betting recommendations.</Caption>
      <ErrorAlert>
        Match-winner betting is disabled after two negative forward seasons. No Kelly staking
        is published.
      </ErrorAlert>
      <Info>
        Totals and in-play outputs are research-only with flat paper stakes; player props are
        unavailable until XI and price coverage are confirmed.
      </Info>

      <DataTable
        rows={rows}
        columns={[
          { key: "Market" },
          { key: "Status" },
          { key: "Staking" },
          { key: "Reason" },
        ]}
      />

      {Object.keys(gates).length > 0 ? (
        <>
          <Subheader>Validation evidence</Subheader>
          <DataTable
            rows={gateRows}
            columns={[
              { key: "Market" },
              { key: "Passed" },
              { key: "Settled", num: true },
              { key: "Forward seasons", num: true },
              { key: "Mean CLV", num: true },
              { key: "Blocking reasons" },
            ]}
          />
        </>
      ) : null}
      {generatedAt ? (
        <Caption>Policy artifact updated {formatEasternTimestamp(generatedAt)}.</Caption>
      ) : null}
      {rows.length === 0 ? <Info>No market policy has been exported.</Info> : null}
    </div>
  );
}
