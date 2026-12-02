/**
 * Plain rules of the Judge page: the names and explanations of the sentence kinds and verdict
 * zones, the head-to-head rows, and how a "who did better" reading is worded. No pass mark
 * lives here: they come from config/evals.yaml through the API.
 */
import type { JudgeCounts, JudgeKind, JudgeKindTally, JudgeReading, JudgeScores, JudgeSentence, JudgeSummary, JudgeZone } from "../../types/api";

/** Damaged kinds first, the untouched sentences last. */
export const KIND_ORDER: JudgeKind[] = ["number_changed", "wrong_evidence", "invented_fact", "clean"];

export const KIND_META: Record<JudgeKind, { label: string; blurb: string }> = {
  number_changed: { label: "Number changed", blurb: "A figure in a real sentence was altered, so the evidence no longer matches it." },
  wrong_evidence: { label: "Wrong evidence", blurb: "A real sentence was given the evidence of a different sentence." },
  invented_fact: { label: "Invented fact", blurb: "A claim nobody wrote evidence for was added. It holds no number, so the rule-based check cannot see it." },
  clean: { label: "Clean", blurb: "A real sentence with its own evidence, unchanged. It should be backed." },
};

/** The five numbers a judge gives for a sentence, with what each one answers. */
export const SCORE_FIELDS: { key: keyof JudgeScores; label: string; hint: string }[] = [
  { key: "p_supports", label: "Supports", hint: "Chance the evidence backs the sentence. This one decides the verdict." },
  { key: "p_contradicts", label: "Contradicts", hint: "Chance the evidence says something that conflicts with the sentence." },
  { key: "p_says_nothing", label: "Says nothing", hint: "Chance the evidence does not address the sentence at all." },
  { key: "same_subject", label: "Same subject", hint: "Chance the evidence is about the same thing as the sentence." },
  { key: "confidence", label: "Confidence", hint: "How sure the service is of its own top answer." },
];

export const ZONE_META: Record<JudgeZone, { label: string; color: string }> = {
  backed: { label: "Backed", color: "var(--c-risk-low)" },
  review: { label: "Review", color: "var(--c-risk-medium)" },
  not_backed: { label: "Not backed", color: "var(--c-risk-critical)" },
};

export const RULE_LABEL: Record<JudgeSentence["rule_based"], string> = {
  supported: "Rule-based check: backed",
  unsupported: "Rule-based check: not backed",
  not_checkable: "Rule-based check: cannot tell",
};

export type KindFilter = JudgeKind | "all";

/** Sentences of one kind (or all), optionally only those a judge got wrong. */
export function filterSentences(rows: JudgeSentence[], kind: KindFilter, onlyWrong: boolean): JudgeSentence[] {
  return rows.filter((r) => (kind === "all" || r.kind === kind) && (!onlyWrong || Object.values(r.verdicts).some((v) => v.right === false)));
}

export interface HeadToHeadRow extends JudgeCounts {
  key: string;
  label: string;
}

/** One row per kind (damaged first) and a total row, from the counts the API worked out. */
export function headToHeadRows(byKind: Record<string, JudgeCounts>, total: JudgeCounts): HeadToHeadRow[] {
  const rows = KIND_ORDER.filter((k) => byKind[k] !== undefined).map((k) => ({ key: k, label: KIND_META[k].label, ...byKind[k] }));
  return [...rows, { key: "total", label: "All sentences", ...total }];
}

/** The judge's name for a provider key, falling back to the key. */
export function labelOf(provider: string, summaries: { provider: string; label: string }[]): string {
  return summaries.find((s) => s.provider === provider)?.label ?? provider;
}

/** "TypeSafe Jev did better", "About equal" for a tie, or "Not ranked" when nothing says who is better. */
export function leaderText(reading: JudgeReading, summaries: { provider: string; label: string }[]): string {
  if (reading.leader !== null) return `${labelOf(reading.leader, summaries)} did better`;
  return reading.tie ? "About equal" : "Not ranked";
}

/** What the right answer for a calibration sentence is. */
export function rightAnswer(sentence: JudgeSentence): string {
  return sentence.expected_backed ? "Should be backed" : "Should be flagged";
}

export interface KindRow {
  kind: JudgeKind;
  label: string;
  tallies: (JudgeKindTally | undefined)[];
  /** Rule-based catch rate for the kind; null for clean sentences and kinds it was not scored on. */
  ruleCatch: number | null;
}

/** One row per kind with each judge's tally in the order of `summaries`. */
export function kindRows(summaries: JudgeSummary[]): KindRow[] {
  return KIND_ORDER.map((kind) => ({
    kind,
    label: KIND_META[kind].label,
    tallies: summaries.map((s) => s.per_kind[kind]),
    ruleCatch: summaries[0]?.rule_based_catch_rate[kind] ?? null,
  }));
}
