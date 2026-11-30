/**
 * Plain rules behind the Cases and Decisions pages: what counts as a problem
 * with a case, how the case list is searched and sorted, and the right/wrong
 * count per scenario type. No UI here, and only `import type`, so the file runs
 * on its own (frontend/tests checks it with Node's test runner).
 */
import type { EvalResult } from "../../types/api";

export type Problem = "failed" | "wrong_decision" | "missed_signs" | "unbacked_sentences";

export const PROBLEM_LABEL: Record<Problem, string> = {
  failed: "Failed to run",
  wrong_decision: "Wrong decision",
  missed_signs: "Missed warning signs",
  unbacked_sentences: "Sentences not backed by evidence",
};

/** What went wrong with one case. Empty when nothing did. A failed case has no other results to judge. */
export function problemsOf(r: EvalResult): Problem[] {
  if (r.error) return ["failed"];
  const problems: Problem[] = [];
  if (!r.correct) problems.push("wrong_decision");
  if ((r.evidence_missing?.length ?? 0) > 0) problems.push("missed_signs");
  if ((r.claims_unsupported ?? 0) > 0) problems.push("unbacked_sentences");
  return problems;
}

/** Scenario family of a scenario type: `mule.classic` -> `mule`. */
export function scenarioFamily(scenarioType: string): string {
  return scenarioType.split(".", 1)[0] ?? scenarioType;
}

/** Cases that match the search text (case id, scenario type or label), optionally only those with a problem. */
export function filterCases(results: EvalResult[], search: string, onlyProblems: boolean): EvalResult[] {
  const needle = search.trim().toLowerCase();
  return results.filter((r) => {
    if (onlyProblems && problemsOf(r).length === 0) return false;
    if (!needle) return true;
    return [r.case_id, r.scenario_type, r.label].some((text) => text?.toLowerCase().includes(needle));
  });
}

/** Cases ordered by scenario type, then case id, so similar cases sit together. */
export function sortCases(results: EvalResult[]): EvalResult[] {
  return [...results].sort((a, b) => a.scenario_type.localeCompare(b.scenario_type) || a.case_id.localeCompare(b.case_id));
}

export interface FamilyAccuracy {
  family: string;
  cases: number;
  right: number;
  /** Wrong decisions and cases that failed to run. */
  wrong: number;
}

/** Right and wrong counts per scenario family. A failed case counts as wrong. */
export function accuracyByFamily(results: EvalResult[]): FamilyAccuracy[] {
  const byFamily = new Map<string, FamilyAccuracy>();
  for (const r of results) {
    const family = scenarioFamily(r.scenario_type);
    const row = byFamily.get(family) ?? { family, cases: 0, right: 0, wrong: 0 };
    row.cases += 1;
    if (r.correct && !r.error) row.right += 1;
    else row.wrong += 1;
    byFamily.set(family, row);
  }
  return [...byFamily.values()].sort((a, b) => a.family.localeCompare(b.family));
}
