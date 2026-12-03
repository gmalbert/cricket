/* TypeScript ports of the request-time Python logic the Streamlit pages ran:
 * competition-status rows (predictions.py), current-fixture filtering
 * (utils.data.get_todays_matches), and the matchup-shrinkage edge
 * (pipeline.matchup_database.get_matchup_edge). */

import type {
  CompetitionStatusRow,
  MatchRecord,
  MatchupRow,
  ScheduleRow,
} from "./types";

/* ------------------------------------------------------- status page rows */

const STATUS_TEXT: Record<string, string> = {
  not_enabled: "Not enabled for production",
  not_run: "Pipeline has not run",
  fetch_failed: "Data fetch failed",
  no_fixtures: "No fixtures scheduled",
  no_draftkings_market: "No DraftKings market available",
  historical_data_insufficient: "Historical data not ready",
  model_not_ready: "Model not ready",
  no_qualifying_bets: "No qualifying bets today",
  ready: "Live and ready",
  stale: "Data is stale",
};

/** pipeline.status.plain_language_status with the Streamlit fallback. */
export function plainLanguageStatus(status: string | undefined): string {
  if (!status) {
    return "Pipeline has not run";
  }
  return STATUS_TEXT[status] ?? status.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export interface StatusPageRow {
  Competition: string;
  Status: string;
  Fixtures: number;
  Markets: number;
  "Value bets": number;
  [key: string]: unknown;
}

/** predictions.py _status_rows. */
export function statusRows(competitions: Record<string, CompetitionStatusRow>): StatusPageRow[] {
  return Object.entries(competitions).map(([slug, item]) => ({
    Competition: String(item.competition_name ?? slug),
    Status: plainLanguageStatus(typeof item.status === "string" ? item.status : undefined),
    Fixtures: Number(item.fixtures_count ?? item.fixture_count ?? 0),
    Markets: Number(item.draftkings_events ?? item.draftkings_event_count ?? 0),
    "Value bets": Number(item.qualifying_bets ?? item.qualifying_bet_count ?? 0),
  }));
}

/* -------------------------------------------- today's matches filtering */

function easternToday(): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/New_York",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

function isoDatePart(value: string | null | undefined): string | null {
  if (!value) {
    return null;
  }
  const match = /^(\d{4}-\d{2}-\d{2})/.exec(String(value));
  return match ? match[1] : null;
}

/** utils.data._filter_to_current_fixtures: drop completed fixtures by date
 * (literal calendar date of the ISO string, compared against ET today). */
export function filterToCurrentFixtures(
  matches: MatchRecord[] | null,
  schedule: ScheduleRow[] | null,
): MatchRecord[] | null {
  if (!Array.isArray(matches)) {
    return matches;
  }
  const today = easternToday();
  const scheduleDates = new Map<string, string>();
  if (Array.isArray(schedule)) {
    for (const fixture of schedule) {
      if (fixture.match_id && fixture.scheduled_start) {
        const date = isoDatePart(fixture.scheduled_start);
        if (date) {
          scheduleDates.set(String(fixture.match_id), date);
        }
      }
    }
  }
  return matches.filter((match) => {
    const scheduled = isoDatePart(match.scheduled_start as string | null | undefined);
    const date = scheduled ?? scheduleDates.get(String(match.match_id ?? "")) ?? null;
    return date === null || date >= today;
  });
}

/* ------------------------------------------------------ matchup edge */

export interface MatchupEdge {
  has_data: boolean;
  balls?: number;
  strike_rate?: number;
  shrunk_strike_rate?: number;
  dismissal_rate?: number;
  dot_pct?: number;
  sample_weight?: number;
  sample_tier: string;
  batter_advantage?: boolean;
}

/** pipeline.matchup_database.get_matchup_edge. */
export function getMatchupEdge(
  batter: string,
  bowler: string,
  rows: MatchupRow[],
  threshold = 6,
): MatchupEdge {
  const record = rows.find((row) => row.batter === batter && row.bowler === bowler);
  if (!record) {
    return { has_data: false, sample_tier: "none" };
  }
  const balls = Number(record.balls ?? 0);
  const strikeRate = Number(record.strike_rate ?? 0);
  const shrunk = Number(record.shrunk_strike_rate ?? record.strike_rate ?? 0);
  return {
    has_data: balls >= threshold,
    balls,
    strike_rate: round(strikeRate, 2),
    shrunk_strike_rate: round(shrunk, 2),
    dismissal_rate: round(Number(record.dismissal_rate ?? 0), 4),
    dot_pct: round(Number(record.dot_pct ?? 0), 4),
    sample_weight: round(Number(record.sample_weight ?? 0), 4),
    sample_tier: balls >= 30 ? "strong" : balls >= threshold ? "limited" : "insufficient",
    batter_advantage: balls >= threshold && shrunk > 130,
  };
}

/** Python round() (banker's rounding on .5 halves is not needed for display
 * parity; values already carry fixed precision from the pipeline). */
function round(value: number, digits: number): number {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}
