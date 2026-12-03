/* Formatting helpers ported from the Python app (utils.browser_time and the
 * percent formatting used across pages). */

/** True when the value parses as an ISO timestamp the way the Python code did
 * (fromisoformat with a Z / numeric-offset suffix). */
function parseIso(value: string): Date | null {
  const normalized = value.replace("Z", "+00:00");
  const parsed = new Date(normalized);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

/** Port of utils.browser_time.format_eastern_timestamp:
 * "%B %-d, %Y at %-I:%M %p ET" in America/New_York. */
export function formatEasternTimestamp(value: string | null | undefined): string {
  if (value === null || value === undefined || value === "") {
    return "Unknown";
  }
  const text = String(value);
  const date = parseIso(text);
  if (!date) {
    return text || "Unknown";
  }
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    month: "long",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).formatToParts(date);
  const get = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((part) => part.type === type)?.value ?? "";
  const day = get("day");
  const hour = get("hour");
  const dayPeriod = get("dayPeriod").toUpperCase();
  return `${get("month")} ${parseInt(day, 10)}, ${get("year")} at ${hour}:${get("minute")} ${dayPeriod} ET`;
}

/** f"{100 * float(value):.1f}%" with an N/A fallback (Match Hub _percent). */
export function percent(value: unknown, digits = 1): string {
  if (value === null || value === undefined || value === "") {
    return "N/A";
  }
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return "N/A";
  }
  return `${(100 * numeric).toFixed(digits)}%`;
}

/** Streamlit's st.metric percent rendering used on the matches page. */
export function percentCompact(value: unknown): string {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return "—";
  }
  return `${(numeric * 100).toFixed(1)}%`;
}

/** Python-style f"{value:.3f}" etc. for metric text. */
export function fixed(value: unknown, digits: number): string {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return "N/A";
  }
  return numeric.toFixed(digits);
}

/** Age in hours of an ISO timestamp (utils.cache.is_cache_stale port). */
export function ageHours(generatedAt: string | null | undefined): number | null {
  if (!generatedAt) {
    return null;
  }
  const date = parseIso(generatedAt);
  if (!date) {
    return null;
  }
  return (Date.now() - date.getTime()) / 3_600_000;
}

export function isStale(generatedAt: string | null | undefined, maxAgeHours = 24): boolean {
  const age = ageHours(generatedAt);
  if (age === null) {
    return true;
  }
  return age > maxAgeHours;
}
