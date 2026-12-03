/* Shapes of the JSON files exported by pipeline/export_site_data.py. */

export interface Envelope<T> {
  generated_at?: string | null;
  source_run_id?: string | null;
  source_status?: string | null;
  is_mock?: boolean;
  app_env?: string | null;
  exported_at?: string;
  data: T | null;
}

export interface MatchRecord {
  match_id?: string;
  team1: string;
  team2: string;
  venue?: string;
  city?: string;
  time?: string;
  scheduled_start?: string | null;
  competition?: string;
  competition_name?: string;
  format?: string;
  forecast_horizon?: string;
  team1_win_prob: number;
  team2_win_prob: number;
  dk_implied_prob_team1?: number | null;
  dk_implied_prob_team2?: number | null;
  edge_team1?: number;
  edge_team2?: number;
  predicted_total?: number | null;
  dk_total_line?: number | null;
  predicted_first_innings?: number | null;
  pitch_type?: string;
  dew_factor?: number;
  temperature?: number | null;
  humidity?: number | null;
  dew_flag?: boolean;
  venue_avg_first_innings?: number;
  venue_chase_win_rate?: number;
  draftkings_available?: boolean;
  toss_winner?: string | null;
  toss_decision?: string | null;
  lineup_confirmed?: boolean;
  toss_scenarios?: TossScenario[];
  model_version?: string;
  [key: string]: unknown;
}

export interface TossScenario {
  decision: string;
  team1_probability?: number;
  [key: string]: unknown;
}

export interface MatchHub {
  match: Record<string, unknown>;
  prediction: Record<string, unknown>;
  market: Record<string, unknown>;
  venue?: Record<string, unknown>;
  weather?: Record<string, unknown>;
  team_form?: Record<string, unknown[]>;
  key_rivalries?: Record<string, unknown>[];
  top_props?: Record<string, unknown>[];
  data_status?: Record<string, string>;
}

export interface PlayerProp {
  player?: string;
  team?: string;
  role?: string;
  market?: string;
  projection?: number;
  dk_line?: number;
  edge?: number;
  confidence?: string;
  recommendation?: string;
  match_id?: string;
  lineup_confirmed?: boolean;
  market_status?: string;
  abstention_reason?: string;
  [key: string]: unknown;
}

export interface CompetitionStatusRow {
  competition_slug?: string;
  status?: string;
  competition_name?: string;
  fixture_count?: number;
  fixtures_count?: number;
  draftkings_event_count?: number;
  draftkings_events?: number;
  qualifying_bet_count?: number;
  qualifying_bets?: number;
  [key: string]: unknown;
}

export interface ModelHealth {
  status?: string;
  flags?: string[];
  ledger_rows?: number;
  settled_winners?: number;
  mean_clv?: number | null;
  probability_metrics?: {
    brier?: number | null;
    log_loss?: number | null;
    calibration?: { bins?: CalibrationBin[] };
    [key: string]: unknown;
  };
  release_gates?: Record<
    string,
    {
      passed?: boolean;
      n_settled?: number;
      forward_seasons?: string[];
      mean_clv?: number | null;
      roi?: number | null;
      reasons?: string[];
      [key: string]: unknown;
    }
  >;
  [key: string]: unknown;
}

export interface CalibrationBin {
  forecast?: number;
  observed?: number;
  n?: number;
  [key: string]: unknown;
}

export interface LedgerRow {
  forecast_at?: string;
  match_id?: string;
  market?: string;
  market_status?: string;
  forecast_horizon?: string;
  probability?: number;
  captured_price?: number | null;
  odds_timestamp?: string | null;
  settled?: boolean;
  profit?: number | null;
  clv?: number | null;
  [key: string]: unknown;
}

export interface ScheduleRow {
  match?: number;
  date?: string;
  team1?: string;
  team2?: string;
  venue?: string;
  played?: boolean;
  winner?: string | null;
  team1_win_prob?: number;
  team2_win_prob?: number;
  scheduled_start?: string;
  match_id?: string;
  [key: string]: unknown;
}

export interface PointsTableRow {
  Pos?: number;
  Team?: string;
  P?: number;
  W?: number;
  L?: number;
  NRR?: number;
  Pts?: number;
  [key: string]: unknown;
}

export interface TeamResult {
  team: string;
  qualify_prob: number;
  title_prob: number;
  current_pts?: number;
  games_remaining?: number;
  avg_finish?: number;
  avg_final_pts?: number;
  position_dist?: Record<string, number>;
  [key: string]: unknown;
}

export interface MatchImportanceRow {
  match?: number;
  date?: string;
  team1?: string;
  team2?: string;
  importance?: number;
  t1_swing?: number;
  t2_swing?: number;
  [key: string]: unknown;
}

export interface PlayoffProbabilities {
  n_simulations?: number;
  remaining_matches?: number;
  team_results?: TeamResult[];
  match_importance?: MatchImportanceRow[];
  methodology?: string;
  [key: string]: unknown;
}

export interface FormRow {
  match?: number;
  opponent?: string;
  result?: string;
  score?: number;
  opp_score?: number;
  powerplay_runs?: number;
  death_economy?: number;
  date?: string;
  [key: string]: unknown;
}

export interface RivalryRow {
  batter: string;
  bowler: string;
  sample_tier?: string;
  runs_off_bat?: number;
  legal_balls?: number;
  dismissals?: number;
  strike_rate?: number | null;
  score_label?: string;
  phase_splits?: Record<string, PhaseSplit>;
  recent_encounters?: Record<string, unknown>[];
  [key: string]: unknown;
}

export interface PhaseSplit {
  legal_balls?: number;
  runs_off_bat?: number;
  dismissals?: number;
  [key: string]: unknown;
}

export interface ShotLocation {
  batter?: string;
  bowler?: string;
  x?: number;
  y?: number;
  runs_off_bat?: number;
  source?: string;
  [key: string]: unknown;
}

export interface MatchupRow {
  batter?: string;
  bowler?: string;
  balls?: number;
  runs?: number;
  dismissals?: number;
  fours?: number;
  sixes?: number;
  dots?: number;
  strike_rate?: number;
  dismissal_rate?: number;
  dot_pct?: number;
  shrunk_strike_rate?: number;
  sample_weight?: number;
  [key: string]: unknown;
}

export interface BatterProfile {
  name?: string;
  career_avg?: number;
  career_sr?: number;
  recent_scores?: number[];
  recent_avg?: number;
  recent_sr?: number;
  vs_pace_avg?: number;
  vs_spin_avg?: number;
  powerplay_avg?: number;
  boundaries_per_innings?: number;
  team?: string;
}

export interface BowlerProfile {
  name?: string;
  career_economy?: number;
  wickets_per_match?: number;
  recent_economy?: number;
  death_economy?: number;
  powerplay_economy?: number;
  vs_lhb_economy?: number;
  vs_rhb_economy?: number;
  wickets_last5?: number[];
  team?: string;
}

export interface FantasyPlayer {
  player?: string;
  name?: string;
  role?: string;
  credits?: number;
  proj_pts?: number;
  team?: string;
  lineup_confirmed?: boolean;
  captain_floor?: number;
  captain_ceiling?: number;
  [key: string]: unknown;
}

export interface LiveWinRow {
  innings?: number;
  over?: number;
  score?: number;
  wickets?: number;
  win_probability?: number;
  lower_90?: number;
  upper_90?: number;
  dls_par?: number | null;
  [key: string]: unknown;
}

export interface LiveScoreboardEvent {
  name?: string;
  status?: string;
  teams?: Record<string, unknown>[];
  [key: string]: unknown;
}

export interface DataCoverage {
  competitions?: Record<string, Record<string, unknown>>;
  fixtures?: number;
  odds_events?: number;
  predictions_logged?: number;
  abstention_supported?: boolean;
  [key: string]: unknown;
}

export interface AdvancedAnalytics {
  death_overs?: Record<string, unknown>[];
  auction_values?: Record<string, unknown>[];
  venue_batting_positions?: Record<string, unknown>[];
  toss_advantage?: Record<string, unknown>[];
  stadium_finals?: Record<string, unknown>[];
  matchups?: MatchupRow[];
  errors?: string[];
  [key: string]: unknown;
}

export interface Leaderboards {
  orange_cap?: Record<string, unknown>[];
  purple_cap?: Record<string, unknown>[];
  most_sixes?: Record<string, unknown>[];
  best_economy?: Record<string, unknown>[];
  [key: string]: unknown;
}
