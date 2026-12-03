/* Ports of utils/fantasy_optimizer.py and utils/captain_selector.py so the
 * Fantasy Lab runs the identical constraints when cached fantasy data exists. */

import type { FantasyPlayer } from "./types";

const DREAM11_CREDITS = 100;
const ROLE_MINIMUMS: Record<string, number> = { WK: 1, BAT: 3, AR: 2, BOWL: 3 };

export interface OptimizedLineup {
  players: FantasyPlayer[];
  projected_points: number;
  credits_used: number;
}

export class MissingColumnsError extends Error {}

/** utils/fantasy_optimizer.optimize_dream11_lineup. */
export function optimizeDream11Lineup(
  players: FantasyPlayer[],
  credits: number = DREAM11_CREDITS,
  maxFromTeam = 7,
): OptimizedLineup {
  const required = ["role", "credits", "proj_pts", "team"];
  const missing = required.filter(
    (key) => !players.some((player) => key in player && player[key] !== undefined),
  );
  if (missing.length > 0) {
    throw new MissingColumnsError(`Missing fantasy columns: ${missing.sort().join(", ")}`);
  }
  if (players.length < 11) {
    throw new Error("At least 11 players are required");
  }

  let bestRef: { score: number; indices: number[] } | null = null;
  const combination: number[] = [];

  const feasible = (indices: number[]): boolean => {
    let creditsUsed = 0;
    const teamCounts = new Map<string, number>();
    const roleCounts = new Map<string, number>();
    for (const index of indices) {
      const player = players[index];
      creditsUsed += Number(player.credits);
      teamCounts.set(String(player.team), (teamCounts.get(String(player.team)) ?? 0) + 1);
      roleCounts.set(String(player.role), (roleCounts.get(String(player.role)) ?? 0) + 1);
    }
    if (creditsUsed > credits) {
      return false;
    }
    for (const count of teamCounts.values()) {
      if (count > maxFromTeam) {
        return false;
      }
    }
    for (const [role, minimum] of Object.entries(ROLE_MINIMUMS)) {
      if ((roleCounts.get(role) ?? 0) < minimum) {
        return false;
      }
    }
    return true;
  };

  const visit = (start: number, depth: number): void => {
    if (depth === 11) {
      if (!feasible(combination)) {
        return;
      }
      const score = combination.reduce(
        (total: number, index: number) => total + Number(players[index].proj_pts),
        0,
      );
      if (bestRef === null || score > bestRef.score) {
        bestRef = { score, indices: [...combination] };
      }
      return;
    }
    if (combination.length + (players.length - start) < 11) {
      return;
    }
    for (let index = start; index < players.length; index += 1) {
      combination.push(index);
      visit(index + 1, depth + 1);
      combination.pop();
    }
  };

  visit(0, 0);

  // bestRef is assigned only inside the recursive closure above; assert the
  // widened type so control-flow narrowing does not reduce it to null.
  const best = bestRef as { score: number; indices: number[] } | null;
  if (!best) {
    throw new Error("No feasible lineup satisfies credits, team, and role constraints");
  }
  const lineup = best.indices
    .map((index: number) => players[index])
    .sort((a, b) => Number(b.proj_pts) - Number(a.proj_pts));
  return {
    players: lineup,
    projected_points: best.score,
    credits_used: lineup.reduce((total: number, player: FantasyPlayer) => total + Number(player.credits), 0),
  };
}

export interface CaptainRow {
  captain: string;
  vc: string;
  cap_proj: number;
  vc_proj: number;
  total_ev: number;
  captain_risk_adjusted: number;
}

/** utils/captain_selector.select_optimal_captain. */
export function selectOptimalCaptain(lineup: FantasyPlayer[], nLineups = 5): CaptainRow[] {
  if (lineup.length < 2) {
    return [];
  }
  const playerName = (player: FantasyPlayer): string =>
    String(player.player ?? player.name ?? "");
  const base = lineup.reduce((total, player) => total + Number(player.proj_pts), 0);

  const combos: CaptainRow[] = [];
  for (let capIndex = 0; capIndex < lineup.length; capIndex += 1) {
    for (let vcIndex = 0; vcIndex < lineup.length; vcIndex += 1) {
      if (capIndex === vcIndex) {
        continue;
      }
      const captain = lineup[capIndex];
      const vice = lineup[vcIndex];
      const floor = Number(captain.captain_floor ?? captain.proj_pts);
      const ceiling = Number(captain.captain_ceiling ?? captain.proj_pts);
      const riskAdjusted = 0.35 * floor + 0.65 * ceiling;
      const total = base + Number(captain.proj_pts) + 0.5 * Number(vice.proj_pts);
      combos.push({
        captain: playerName(captain),
        vc: playerName(vice),
        cap_proj: Number(captain.proj_pts),
        vc_proj: Number(vice.proj_pts),
        total_ev: roundTo(total, 3),
        captain_risk_adjusted: roundTo(riskAdjusted, 3),
      });
    }
  }
  combos.sort(
    (a, b) => b.total_ev - a.total_ev || b.captain_risk_adjusted - a.captain_risk_adjusted,
  );
  return combos.slice(0, nLineups);
}

function roundTo(value: number, digits: number): number {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}
