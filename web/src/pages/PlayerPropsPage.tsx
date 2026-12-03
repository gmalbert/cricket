/* Port of pages_app/player_props.py — lineup-gated player distribution
 * research. */

import { useMemo, useState } from "react";
import { Caption, DataTable, Info, Select, Title, Warning } from "../components/ui";
import { useData } from "../data/siteData";
import { filterToCurrentFixtures } from "../data/logic";
import type { MatchRecord, PlayerProp, ScheduleRow } from "../data/pageTypes";

export function PlayerPropsPage() {
  const todays = useData<MatchRecord[]>("todays_matches");
  const schedule = useData<ScheduleRow[]>("schedule");
  const propsCache = useData<PlayerProp[]>("player_props");

  const matches = useMemo(
    () => filterToCurrentFixtures(todays.envelope?.data ?? null, schedule.envelope?.data ?? null),
    [todays.envelope, schedule.envelope],
  );

  const labels = useMemo(
    () => (matches ?? []).map((match) => `${match.team1} vs ${match.team2}`),
    [matches],
  );
  const [selectedLabel, setSelectedLabel] = useState("");
  const activeLabel = selectedLabel || labels[0] || "";
  const matchIndex = labels.indexOf(activeLabel);
  const match = matchIndex >= 0 ? matches?.[matchIndex] : undefined;

  const [role, setRole] = useState("All");
  const [lineup, setLineup] = useState("All");

  const propsForMatch = useMemo(() => {
    if (!match) {
      return [];
    }
    const cached = propsCache.envelope?.data ?? [];
    return cached.filter((prop) => prop.match_id === match.match_id);
  }, [match, propsCache.envelope]);

  const roles = useMemo(
    () => ["All", ...Array.from(new Set(propsForMatch.map((prop) => prop.role).filter(Boolean) as string[])).sort()],
    [propsForMatch],
  );

  const filtered = useMemo(() => {
    let frame = propsForMatch;
    if (role !== "All") {
      frame = frame.filter((prop) => prop.role === role);
    }
    if (lineup !== "All" && frame.some((prop) => "lineup_confirmed" in prop)) {
      frame = frame.filter((prop) => prop.lineup_confirmed === (lineup === "Confirmed"));
    }
    return frame;
  }, [propsForMatch, role, lineup]);

  const columns = useMemo(() => {
    const preferred = [
      "player",
      "team",
      "role",
      "market",
      "projection",
      "dk_line",
      "lineup_confirmed",
      "market_status",
      "abstention_reason",
    ];
    if (filtered.length === 0) {
      return preferred.map((key) => ({ key }));
    }
    return preferred
      .filter((key) => key in filtered[0])
      .map((key) => ({ key, num: key === "projection" || key === "dk_line" }));
  }, [filtered]);

  return (
    <div>
      <Title>Player Props Research</Title>
      <Caption>
        Distributional projections require confirmed playing XIs and real timestamped market
        lines.
      </Caption>
      <Warning>
        Player props are unavailable for betting. Zero placeholders and synthetic lines are
        not used.
      </Warning>
      {!matches || matches.length === 0 ? (
        <Info>No matches today.</Info>
      ) : (
        <>
          <Select
            label="Select match"
            options={labels}
            value={activeLabel}
            onChange={setSelectedLabel}
          />
          {propsForMatch.length === 0 ? (
            <Info>No player projections are cached for this fixture.</Info>
          ) : (
            <>
              <div className="wo-row wo-cols-2">
                <Select label="Role" options={roles} value={role} onChange={setRole} />
                <Select
                  label="Lineup"
                  options={["All", "Confirmed", "Unconfirmed"]}
                  value={lineup}
                  onChange={setLineup}
                />
              </div>
              <DataTable rows={filtered as unknown as Record<string, unknown>[]} columns={columns} />
            </>
          )}
        </>
      )}
    </div>
  );
}
