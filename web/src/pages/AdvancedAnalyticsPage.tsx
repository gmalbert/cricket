/* Port of pages_app/advanced_analytics.py — auction, death-over,
 * venue-position, toss, and finals research tables. */

import { useState } from "react";
import { Caption, DataTable, Expander, Info, Tabs, Title } from "../components/ui";
import { useData } from "../data/siteData";
import type { AdvancedAnalytics } from "../data/pageTypes";

const TAB_LABELS = ["Death Overs", "Auction Value", "Venue Positions", "Toss", "Finals"];
const TAB_KEYS = [
  "death_overs",
  "auction_values",
  "venue_batting_positions",
  "toss_advantage",
  "stadium_finals",
] as const;

export function AdvancedAnalyticsPage() {
  const analytics = useData<AdvancedAnalytics>("advanced_analytics");
  const [active, setActive] = useState(0);

  const data = analytics.envelope?.data ?? {};
  const rows = (data[TAB_KEYS[active]] ?? []) as Record<string, unknown>[];

  return (
    <div>
      <Title>Advanced Cricket Intelligence</Title>
      <Tabs labels={TAB_LABELS} active={active} onChange={setActive} />
      {rows.length === 0 ? (
        <Info>No verified rows are cached for this analysis.</Info>
      ) : (
        <DataTable rows={rows} columns={Object.keys(rows[0]).map((key) => ({ key }))} />
      )}
      {data.errors && data.errors.length > 0 ? (
        <Expander title="Coverage notes">
          {data.errors.map((error, index) => (
            <Caption key={index}>{error}</Caption>
          ))}
        </Expander>
      ) : null}
    </div>
  );
}
