import type { Severity } from "./types";

// Shared severity ordering and colors, used by the board markers, the
// issues-by-category chart, and the issue browser's sort/filter. Kept in one
// place so the ranking and the palette can't drift between views. Same values
// as _DARK_SEVERITY in backend/app/reports/html_report.py.
export const SEVERITY_ORDER: Severity[] = ["critical", "high", "medium", "low", "info"];

export const SEVERITY_COLORS: Record<Severity, string> = {
  critical: "#ff5d5d",
  high: "#ff7b72",
  medium: "#f0883e",
  low: "#e3b341",
  info: "#8b96a5",
};
