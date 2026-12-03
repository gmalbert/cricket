/* Page-level data types: extends the core shapes with the few records that
 * only pages consume (competition registry options, hub payloads, previews). */

export type {
  AdvancedAnalytics,
  BatterProfile,
  BowlerProfile,
  CalibrationBin,
  CompetitionStatusRow,
  DataCoverage,
  FantasyPlayer,
  FormRow,
  LedgerRow,
  Leaderboards,
  LiveScoreboardEvent,
  LiveWinRow,
  MatchHub,
  MatchImportanceRow,
  MatchRecord,
  MatchupRow,
  ModelHealth,
  PhaseSplit,
  PlayerProp,
  PointsTableRow,
  PlayoffProbabilities,
  RivalryRow,
  ScheduleRow,
  ShotLocation,
  TeamResult,
  TossScenario,
} from "./types";

export interface CompetitionOption {
  slug: string;
  name: string;
  format: string;
  gender: string;
  historical_dataset: string;
  season_window: string;
}

export interface HubRivalryRow extends Record<string, unknown> {
  batter?: string;
  bowler?: string;
  legal_balls?: number;
  strike_rate?: number;
  dismissals?: number;
  sample_tier?: string;
}

export interface TeamDeepDiveComputed {
  phase_breakdown: {
    phases: string[];
    avg_runs: number[];
    avg_wickets: number[];
    bowling_economy: number[];
  };
  venue_records: Record<
    string,
    { Played: number; Won: number; Lost: number; "Win%": string; "Avg Score": number }
  >;
  h2h: Record<string, { Date: string; Result: string; team_score: number; opp_score: number; Venue: string }[]>;
}

export interface VenueProfileRow {
  Venue: string;
  City: string;
  "Avg 1st Innings": number;
  "Chase Win%": string;
  "Dew Impact%": string;
  "Avg 200+ Scores": number;
  Pitch: string;
}

export interface UmpireRow {
  Umpire: string;
  "Avg Wides/Match": number;
  "LBW Rate/Match": number;
  "No-Balls/Match": number;
  "Run Rate Tendency": string;
  "Matches (IPL 2026)": number;
}

export interface MatchPreview {
  text?: string;
  provider?: string;
  model?: string;
}
