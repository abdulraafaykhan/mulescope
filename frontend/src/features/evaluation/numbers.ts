/**
 * Small helpers for the Evaluation page: whether a number meets its target,
 * and the headline numbers of a run. No pass mark lives here: targets come
 * from config/evals.yaml through the API.
 */
import { humanize } from "../../lib/format";
import type { Disposition, EvalMetrics } from "../../types/api";

/** The three decisions in display order. */
export const DECISIONS: Disposition[] = ["close", "escalate", "str_draft"];

export type TargetStatus = "met" | "missed" | "none";

export const STATUS_META: Record<TargetStatus, { label: string; color: string }> = {
  met: { label: "On target", color: "var(--c-risk-low)" },
  missed: { label: "Off target", color: "var(--c-risk-critical)" },
  none: { label: "No target set", color: "var(--c-text-muted)" },
};

/** `met` when `value` reaches `target`; `none` when either is missing. */
export function atLeast(value: number | null | undefined, target: number | undefined): TargetStatus {
  if (value == null || target == null) return "none";
  return value >= target ? "met" : "missed";
}

/** `met` when `value` stays at or below `target`; `none` when either is missing. */
export function atMost(value: number | null | undefined, target: number | undefined): TargetStatus {
  if (value == null || target == null) return "none";
  return value <= target ? "met" : "missed";
}

/** `signal:fast_exit` -> `Fast exit`; the part before the colon only says where the key came from. */
export function signName(key: string): string {
  return humanize(key.slice(key.indexOf(":") + 1));
}

function ratio(part: number, whole: number): number {
  return whole > 0 ? part / whole : 0;
}

/**
 * Headline numbers of a run. Runs saved before honest scoring only stored
 * counts, so the two ratios are worked out from those counts. They are exact:
 * the new formulas use the same counts.
 */
export function headline(m: EvalMetrics): { finished: number; honest: number } {
  return {
    finished: m.completion_rate ?? ratio(m.evaluated, m.total),
    honest: m.strict_accuracy ?? ratio(m.correct, m.total),
  };
}
