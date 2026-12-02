/**
 * Tests for the Judge page rules: head-to-head row order and wording of who did better.
 * Run with `npm test`.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { filterSentences, headToHeadRows, kindRows, labelOf, leaderText } from "../src/features/evaluation/judgeRows.ts";
import type { JudgeCounts, JudgeReading, JudgeSentence, JudgeSummary } from "../src/types/api.ts";

const counts = (both_right: number): JudgeCounts => ({ both_right, only_first: 0, only_second: 0, both_wrong: 0 });
const names = [
  { provider: "alpha", label: "Alpha Jev" },
  { provider: "beta", label: "Beta Jev" },
];
const reading = (leader: string | null, tie = leader === null): JudgeReading => ({ measure: "catch", title: "Catch", text: "", leader, tie });

test("head-to-head rows list damaged kinds first, clean last, then the total", () => {
  const rows = headToHeadRows({ clean: counts(40), invented_fact: counts(20), number_changed: counts(20) }, counts(80));
  assert.deepEqual(rows.map((r) => r.key), ["number_changed", "invented_fact", "clean", "total"]);
  assert.equal(rows.at(-1)?.both_right, 80);
});

test("a kind the API did not send is left out, not shown as zero", () => {
  const rows = headToHeadRows({ clean: counts(40) }, counts(40));
  assert.deepEqual(rows.map((r) => r.key), ["clean", "total"]);
});

test("a tie is worded as about equal and never names a winner", () => {
  assert.equal(leaderText(reading(null), names), "About equal");
  assert.equal(leaderText(reading("beta"), names), "Beta Jev did better");
});

test("a measure that cannot rank the judges says so instead of calling it a tie", () => {
  assert.equal(leaderText(reading(null, false), names), "Not ranked");
});

test("an unknown provider falls back to its key", () => {
  assert.equal(labelOf("gamma", names), "gamma");
});

const sentence = (item: string, kind: JudgeSentence["kind"], right: boolean[]): JudgeSentence =>
  ({ item, kind, verdicts: Object.fromEntries(right.map((r, i) => [`j${i}`, { right: r }])) }) as unknown as JudgeSentence;

test("the sentence filter narrows by kind and by a judge being wrong", () => {
  const rows = [sentence("a", "clean", [true, true]), sentence("b", "clean", [true, false]), sentence("c", "number_changed", [false, false])];
  assert.deepEqual(filterSentences(rows, "all", false).map((r) => r.item), ["a", "b", "c"]);
  assert.deepEqual(filterSentences(rows, "clean", false).map((r) => r.item), ["a", "b"]);
  assert.deepEqual(filterSentences(rows, "all", true).map((r) => r.item), ["b", "c"]);
  assert.deepEqual(filterSentences(rows, "clean", true).map((r) => r.item), ["b"]);
});

test("kind rows keep one tally per judge in the order of the judges", () => {
  const tally = (flagged: number) => ({ items: 10, answered: 10, flagged, not_backed: 0, review: flagged, flag_rate: flagged / 10 });
  const summary = (provider: string, flagged: number) => ({ provider, per_kind: { clean: tally(flagged) }, rule_based_catch_rate: {} }) as unknown as JudgeSummary;
  const clean = kindRows([summary("alpha", 5), summary("beta", 1)]).find((r) => r.kind === "clean");
  assert.deepEqual(clean?.tallies.map((t) => t?.flagged), [5, 1]);
  assert.equal(clean?.ruleCatch, null);
});
