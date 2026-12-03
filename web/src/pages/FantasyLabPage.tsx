/* Port of pages_app/fantasy_lab.py — fantasy lineup and captain optimizer. */

import { useMemo } from "react";
import {
  Caption,
  CodeBlock,
  DataTable,
  ErrorAlert,
  Subheader,
  Title,
  Warning,
} from "../components/ui";
import { useData } from "../data/siteData";
import { optimizeDream11Lineup, selectOptimalCaptain } from "../data/fantasy";
import type { FantasyPlayer } from "../data/pageTypes";

export function FantasyLabPage() {
  const fantasy = useData<FantasyPlayer[]>("fantasy_players");

  const players = useMemo(() => fantasy.envelope?.data ?? [], [fantasy.envelope]);

  if (players.length === 0) {
    return (
      <div>
        <Title>Fantasy Lineup Lab</Title>
        <Caption>
          Optimize an 11-player lineup only when real salary/credit and confirmed-XI data are
          present.
        </Caption>
        <Warning>
          Fantasy salaries/credits are not currently ingested. The optimizer abstains rather
          than fabricate them.
        </Warning>
        <CodeBlock text="Required fields: player, role, credits, proj_pts, team, lineup_confirmed" />
      </div>
    );
  }

  if (players.some((player) => "lineup_confirmed" in player) && !players.every((player) => player.lineup_confirmed)) {
    return (
      <div>
        <Title>Fantasy Lineup Lab</Title>
        <Caption>
          Optimize an 11-player lineup only when real salary/credit and confirmed-XI data are
          present.
        </Caption>
        <Warning>At least one playing XI is unconfirmed; lineup publication is blocked.</Warning>
      </div>
    );
  }

  try {
    const lineup = optimizeDream11Lineup(players);
    const captainRows = selectOptimalCaptain(lineup.players, 5);
    return (
      <div>
        <Title>Fantasy Lineup Lab</Title>
        <Caption>
          Optimize an 11-player lineup only when real salary/credit and confirmed-XI data are
          present.
        </Caption>
        <DataTable
          rows={lineup.players as unknown as Record<string, unknown>[]}
          columns={Object.keys(players[0]).map((key) => ({ key }))}
        />
        <Caption>
          Projected points: {lineup.projected_points.toFixed(1)} · Credits used:{" "}
          {lineup.credits_used}
        </Caption>
        <Subheader>Captain / vice-captain pairs</Subheader>
        <DataTable
          rows={captainRows as unknown as Record<string, unknown>[]}
          columns={Object.keys(captainRows[0] ?? {}).map((key) => ({ key }))}
        />
      </div>
    );
  } catch (error) {
    return (
      <div>
        <Title>Fantasy Lineup Lab</Title>
        <Caption>
          Optimize an 11-player lineup only when real salary/credit and confirmed-XI data are
          present.
        </Caption>
        <ErrorAlert>{error instanceof Error ? error.message : String(error)}</ErrorAlert>
      </div>
    );
  }
}
