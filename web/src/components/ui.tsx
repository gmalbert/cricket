/* Streamlit-equivalent UI primitives: titles, captions, metrics, alerts,
 * tables, tabs, expanders, widgets, progress, json/code blocks. */

import { type ReactNode } from "react";

/* ------------------------------------------------------------- typography */

export function Title({ children }: { children: ReactNode }) {
  return <h1 className="wo-title">{children}</h1>;
}

export function Subheader({ children }: { children: ReactNode }) {
  return <h3 className="wo-subheader">{children}</h3>;
}

export function Caption({ children }: { children: ReactNode }) {
  return <p className="wo-caption">{children}</p>;
}

export function Markdown({ text }: { text: string }) {
  return <div className="wo-md">{renderMarkdown(text)}</div>;
}

export function Divider() {
  return <hr className="wo-divider" />;
}

/** Minimal markdown renderer matching what the pages used: **bold**, *italic*,
 * hard line breaks, and "- " bullet lines. */
export function renderMarkdown(text: string): ReactNode[] {
  return text.split("\n").flatMap((line, lineIndex) => {
    const nodes = inlineMarkdown(line);
    if (lineIndex === 0) {
      return nodes;
    }
    return [<br key={`br-${lineIndex}`} />, ...nodes];
  });
}

function inlineMarkdown(text: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  const pattern = /(\*\*[^*]+\*\*|\*[^*]+\*)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let key = 0;
  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith("**")) {
      nodes.push(<strong key={key++}>{token.slice(2, -2)}</strong>);
    } else {
      nodes.push(<em key={key++}>{token.slice(1, -1)}</em>);
    }
    lastIndex = match.index + token.length;
  }
  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }
  return nodes;
}

/* ------------------------------------------------------------------ metric */

export function Metric({
  label,
  value,
  help,
}: {
  label: ReactNode;
  value: ReactNode;
  help?: string;
}) {
  return (
    <div className="wo-metric" title={help}>
      <div className="wo-metric-label">{label}</div>
      <div className="wo-metric-value">{value}</div>
    </div>
  );
}

/* ------------------------------------------------------------------ alerts */

type AlertKind = "info" | "warning" | "error";

const ALERT_ICONS: Record<AlertKind, string> = {
  info: "i",
  warning: "!",
  error: "✕",
};

export function Alert({ kind, children }: { kind: AlertKind; children: ReactNode }) {
  return (
    <div className={`wo-alert ${kind}`} role="alert">
      <span className="wo-alert-icon">{ALERT_ICONS[kind]}</span>
      <div>{children}</div>
    </div>
  );
}

export function Info({ children }: { children: ReactNode }) {
  return <Alert kind="info">{children}</Alert>;
}

export function Warning({ children }: { children: ReactNode }) {
  return <Alert kind="warning">{children}</Alert>;
}

export function ErrorAlert({ children }: { children: ReactNode }) {
  return <Alert kind="error">{children}</Alert>;
}

/* ----------------------------------------------------------------- columns */

export function Columns({
  count,
  children,
  ratio,
}: {
  count: 2 | 3 | 4 | 5;
  children: ReactNode;
  ratio?: "16-1" | "17-1";
}) {
  const ratioClass = ratio ? ` ratio-${ratio}` : "";
  return <div className={`wo-row wo-cols-${count}${ratioClass}`}>{children}</div>;
}

/* -------------------------------------------------------------------- tabs */

export function Tabs({
  labels,
  active,
  onChange,
}: {
  labels: string[];
  active: number;
  onChange: (index: number) => void;
}) {
  return (
    <div className="wo-tabs" role="tablist">
      {labels.map((label, index) => (
        <button
          key={label}
          type="button"
          role="tab"
          aria-selected={index === active}
          className={`wo-tab${index === active ? " active" : ""}`}
          onClick={() => onChange(index)}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

/* ---------------------------------------------------------------- expander */

export function Expander({
  title,
  children,
  defaultOpen = false,
}: {
  title: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
}) {
  return (
    <details className="wo-expander" open={defaultOpen}>
      <summary>{title}</summary>
      <div className="wo-expander-body">{children}</div>
    </details>
  );
}

/* ----------------------------------------------------------------- widgets */

export function Select({
  label,
  options,
  value,
  onChange,
}: {
  label?: ReactNode;
  options: (string | { value: string; label: string })[];
  value: string;
  onChange: (value: string) => void;
}) {
  const normalized = options.map((option) =>
    typeof option === "string" ? { value: option, label: option } : option,
  );
  return (
    <div className="wo-widget">
      {label ? <label className="wo-widget-label">{label}</label> : null}
      <select
        className="wo-select"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {normalized.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export function NumberInput({
  label,
  value,
  min,
  max,
  step = 1,
  disabled = false,
  onChange,
}: {
  label?: ReactNode;
  value: number;
  min?: number;
  max?: number;
  step?: number;
  disabled?: boolean;
  onChange: (value: number) => void;
}) {
  return (
    <div className="wo-widget">
      {label ? <label className="wo-widget-label">{label}</label> : null}
      <input
        className="wo-number"
        type="number"
        value={Number.isFinite(value) ? value : 0}
        min={min}
        max={max}
        step={step}
        disabled={disabled}
        onChange={(event) => {
          const parsed = Number(event.target.value);
          if (Number.isFinite(parsed)) {
            onChange(parsed);
          }
        }}
      />
    </div>
  );
}

export function Checkbox({
  label,
  checked,
  onChange,
}: {
  label: ReactNode;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className="wo-checkbox">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      <span>{label}</span>
    </label>
  );
}

export function Segmented({
  options,
  value,
  onChange,
}: {
  options: string[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="wo-segmented">
      {options.map((option) => (
        <button
          key={option}
          type="button"
          className={option === value ? "active" : ""}
          onClick={() => onChange(option)}
        >
          {option}
        </button>
      ))}
    </div>
  );
}

export function Progress({ value, text }: { value: number; text?: string }) {
  const clamped = Math.max(0, Math.min(1, value));
  return (
    <div className="wo-progress">
      <div className="wo-progress-bar" style={{ width: `${clamped * 100}%` }} />
      {text ? <div className="wo-progress-text">{text}</div> : null}
    </div>
  );
}

/* -------------------------------------------------------- json and code */

export function JsonBlock({ value }: { value: unknown }) {
  return <div className="wo-json">{JSON.stringify(value, null, 2)}</div>;
}

export function CodeBlock({ text }: { text: string }) {
  return <div className="wo-code">{text}</div>;
}

export function Spinner({ text }: { text: string }) {
  return <div className="wo-spinner">{text}</div>;
}

/* ------------------------------------------------------------- data table */

export interface Column<T> {
  key: string;
  label?: string;
  num?: boolean;
  format?: (value: unknown, row: T) => string;
  cellClass?: (value: unknown, row: T) => string;
}

export function DataTable<T extends Record<string, unknown>>({
  rows,
  columns,
  rowClass,
}: {
  rows: T[];
  columns: Column<T>[];
  rowClass?: (row: T) => string;
}) {
  if (rows.length === 0) {
    return null;
  }
  return (
    <div className="wo-table-wrap">
      <table className="wo-table">
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.key} className={column.num ? "num" : undefined}>
                {column.label ?? column.key}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, rowIndex) => (
            <tr key={rowIndex} className={rowClass ? rowClass(row) : undefined}>
              {columns.map((column) => {
                const value = row[column.key];
                const text = column.format
                  ? column.format(value, row)
                  : value === null || value === undefined
                    ? "—"
                    : String(value);
                const cellClass = column.cellClass
                  ? column.cellClass(value, row)
                  : undefined;
                return (
                  <td key={column.key} className={column.num ? "num" : cellClass}>
                    {text}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* ---------------------------------------------------------------- browser time */

/** Port of utils.browser_time.browser_time: ISO values are converted in the
 * visitor's local timezone; anything else is shown verbatim. */
export function WoTime({ value, label = "Local time" }: { value?: string | null; label?: string }) {
  if (!value) {
    return (
      <div className="wo-time">
        <strong>{label}:</strong> —
      </div>
    );
  }
  const parsed = new Date(value);
  const isoLike = /T|Z|\+\d{2}:?\d{2}/.test(value);
  const text =
    !Number.isNaN(parsed.getTime()) && isoLike
      ? parsed.toLocaleString([], { dateStyle: "medium", timeStyle: "short" })
      : value;
  return (
    <div className="wo-time">
      <strong>{label}:</strong> {text}
    </div>
  );
}
