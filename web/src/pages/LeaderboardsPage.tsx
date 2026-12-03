/* Port of pages_app/leaderboards.py — season leaderboards. */

import { useState } from "react";
import { DataTable, Info, Tabs, Title } from "../components/ui";
import { useData } from "../data/siteData";
import type { Leaderboards } from "../data/pageTypes";

const TAB_LABELS = ["Orange Cap", "Purple Cap", "Most Sixes", "Best Economy"];
const TAB_KEYS = ["orange_cap", "purple_cap", "most_sixes", "best_economy"] as const;

export function LeaderboardsPage() {
  const leaderboards = useData<Leaderboards>("leaderboards");
  const [active, setActive] = useState(0);

  const data = leaderboards.envelope?.data ?? {};
  const rows = (data[TAB_KEYS[active]] ?? []) as Record<string, unknown>[];

  return (
    <div>
      <Title>Season Leaderboards</Title>
      <Tabs labels={TAB_LABELS} active={active} onChange={setActive} />
      {rows.length === 0 ? (
        <Info>No verified leaderboard rows are cached for this category.</Info>
      ) : (
        <DataTable rows={rows} columns={Object.keys(rows[0]).map((key) => ({ key }))} />
      )}
    </div>
  );
}
