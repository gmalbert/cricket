/* Port of pipeline/frontier_models.py — the deterministic within-match model
 * behind the Live Win Probability scenario view. ballByBallWinProbability is
 * an exact numeric port. chaseInterval90 replicates chase_trajectory's
 * structure (2000 seeded Gaussian draws, empirical 5%/95% quantiles) with a
 * JS PRNG, so the interval is computed the same way per state. */

import { FORMAT_OVERS } from "./formatConstants";

export interface LiveState {
  innings: number;
  over: number;
  score: number;
  wickets: number;
  target: number | null;
  format: string;
  venue_run_rate?: number;
  batting_strength?: number;
  bowling_strength?: number;
  rain_probability?: number;
}

function clamp(value: number, low: number, high: number): number {
  return Math.min(Math.max(value, low), high);
}

/** frontier_models.resources. */
export function resources(oversLeft: number, wicketsLeft: number, formatOvers: number) {
  const total = Math.max(formatOvers, 1);
  const overs = clamp(oversLeft, 0, total);
  const wickets = clamp(Math.round(wicketsLeft), 0, 10);
  const phase = 1 - overs / total;
  return {
    phase,
    wickets_left: wickets,
    pressure: phase / Math.max(wickets, 1),
    resource_fraction: (overs / total) * (0.35 + (0.65 * wickets) / 10),
  };
}

/** frontier_models.ball_by_ball_win_probability — exact port. */
export function ballByBallWinProbability(state: LiveState): number {
  const innings = state.innings || 1;
  const maxOvers = FORMAT_OVERS[state.format.toUpperCase()] ?? 20;
  const over = state.over || 0;
  const wickets = state.wickets || 0;
  const score = state.score || 0;
  const target = state.target;
  const oversLeft = Math.max(maxOvers - over, 0);
  const res = resources(oversLeft, 10 - wickets, maxOvers);
  const venueRate = state.venue_run_rate ?? (maxOvers <= 20 ? 8.0 : 5.4);
  const expectedRemaining = oversLeft * venueRate * res.resource_fraction;
  const strength =
    (state.batting_strength ?? 0) - (state.bowling_strength ?? 0);
  const weatherPenalty = (state.rain_probability ?? 0) * 0.25;

  let logit: number;
  if (innings >= 2 && target) {
    const runsNeeded = Math.max(target - score, 0);
    const requiredRate = runsNeeded / Math.max(oversLeft, 0.1);
    const rateEdge = venueRate - requiredRate;
    logit =
      0.8 * rateEdge + 2.0 * strength + 0.22 * (10 - wickets - 5) - weatherPenalty;
  } else {
    const par = maxOvers * venueRate;
    const projected = score + expectedRemaining;
    logit = (projected - par) / Math.max(Math.sqrt(par), 1) + 2.0 * strength - weatherPenalty;
  }
  const clipped = clamp(logit, -20, 20);
  return roundTo(1 / (1 + Math.exp(-clipped)), 6);
}

/** Deterministic seeded standard-normal stream (mulberry32 + Box–Muller). */
function seededNormalStream(seed: number): () => number {
  let state = seed >>> 0;
  const next = () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  let spare: number | null = null;
  return () => {
    if (spare !== null) {
      const value = spare;
      spare = null;
      return value;
    }
    const u1 = Math.max(next(), Number.EPSILON);
    const u2 = next();
    const radius = Math.sqrt(-2 * Math.log(u1));
    const angle = 2 * Math.PI * u2;
    spare = radius * Math.sin(angle);
    return radius * Math.cos(angle);
  };
}

/** numpy-style 'linear' quantile. */
function quantile(sorted: number[], q: number): number {
  if (sorted.length === 0) {
    return Number.NaN;
  }
  const position = (sorted.length - 1) * q;
  const lower = Math.floor(position);
  const upper = Math.ceil(position);
  if (lower === upper) {
    return sorted[lower];
  }
  const weight = position - lower;
  return sorted[lower] * (1 - weight) + sorted[upper] * weight;
}

export interface Interval90 {
  win_probability: number;
  lower_90: number;
  upper_90: number;
}

/** frontier_models.chase_trajectory for a single state (simulations=2000,
 * seed=42): 2000 clipped normal draws around the point estimate, then the
 * empirical 5% / 95% quantiles. */
export function chaseInterval90(state: LiveState, simulations = 2000): Interval90 {
  const point = ballByBallWinProbability(state);
  const effectiveBalls = Math.max(Math.trunc(state.over * 6), 1);
  const spread = Math.max(0.025, 0.22 / Math.sqrt(effectiveBalls / 6 + 1));
  const normal = seededNormalStream(42);
  const draws: number[] = new Array(simulations);
  for (let index = 0; index < simulations; index += 1) {
    draws[index] = clamp(point + spread * normal(), 0, 1);
  }
  draws.sort((a, b) => a - b);
  return {
    win_probability: point,
    lower_90: roundTo(quantile(draws, 0.05), 6),
    upper_90: roundTo(quantile(draws, 0.95), 6),
  };
}

function roundTo(value: number, digits: number): number {
  const factor = 10 ** digits;
  return Math.round(value * factor) / factor;
}
