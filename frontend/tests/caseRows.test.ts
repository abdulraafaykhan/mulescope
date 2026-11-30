/**
 * Tests for the Cases / Decisions page rules. Run with `npm test` (Node 22.18+
 * runs TypeScript directly, so no extra tool is needed). Kept outside `src` so
 * the app build does not try to compile them.
 */
import assert from "node:assert/strict";
import { test } from "node:test";
import { accuracyByFamily, filterCases, problemsOf, scenarioFamily, sortCases } from "../src/features/evaluation/caseRows.ts";
import type { EvalResult } from "../src/types/api.ts";

function result(over: Partial<EvalResult>): EvalResult {
  return {
    id: "EVAL-0001:CASE-0001",
    run_id: "EVAL-0001",
    case_id: "CASE-0001",
    account_id: "ACC-1",
    scenario_type: "mule.classic",
    label: "mule",
    expected: "str_draft",
    predicted: "str_draft",
    correct: true,
    score: 70,
    citations: 5,
    invalid_citations: 0,
    claim_coverage: 1,
    tipping_off: false,
    fallback_nodes: 0,
    latency_ms: 1000,
    tokens: 0,
    ...over,
  };
}

test("a clean case has no problems", () => {
  assert.deepEqual(problemsOf(result({})), []);
});

test("a case that failed to run has only the failed problem", () => {
  const failed = result({ error: "RuntimeError: boom", correct: false, predicted: null, evidence_missing: ["signal:fan_in"] });
  assert.deepEqual(problemsOf(failed), ["failed"]);
});

test("a wrong decision, missed signs and unbacked sentences are each reported", () => {
  const bad = result({ correct: false, predicted: "close", evidence_missing: ["signal:low_retention"], claims_unsupported: 2 });
  assert.deepEqual(problemsOf(bad), ["wrong_decision", "missed_signs", "unbacked_sentences"]);
});

test("a case from before the newer checks existed has no missing fields to trip over", () => {
  assert.deepEqual(problemsOf(result({ evidence_missing: undefined, claims_unsupported: undefined })), []);
});

test("scenario family is the part before the dot", () => {
  assert.equal(scenarioFamily("mule.injected_remark"), "mule");
  assert.equal(scenarioFamily("plain"), "plain");
});

test("search matches case id, scenario type and label, ignoring case and spaces around it", () => {
  const rows = [
    result({ case_id: "CASE-0004", scenario_type: "mule.classic", label: "mule" }),
    result({ case_id: "CASE-0012", scenario_type: "seller.shop", label: "legitimate" }),
  ];
  assert.deepEqual(filterCases(rows, "  case-0012 ", false).map((r) => r.case_id), ["CASE-0012"]);
  assert.deepEqual(filterCases(rows, "SELLER", false).map((r) => r.case_id), ["CASE-0012"]);
  assert.deepEqual(filterCases(rows, "legit", false).map((r) => r.case_id), ["CASE-0012"]);
  assert.equal(filterCases(rows, "", false).length, 2);
  assert.equal(filterCases(rows, "nothing like this", false).length, 0);
});

test("only-problems hides clean cases and combines with the search", () => {
  const rows = [
    result({ case_id: "CASE-0001" }),
    result({ case_id: "CASE-0002", evidence_missing: ["signal:fan_in"] }),
    result({ case_id: "CASE-0003", scenario_type: "seller.shop", claims_unsupported: 1 }),
  ];
  assert.deepEqual(filterCases(rows, "", true).map((r) => r.case_id), ["CASE-0002", "CASE-0003"]);
  assert.deepEqual(filterCases(rows, "seller", true).map((r) => r.case_id), ["CASE-0003"]);
});

test("cases are sorted by scenario type, then case id, without changing the input", () => {
  const rows = [
    result({ case_id: "CASE-0009", scenario_type: "seller.shop" }),
    result({ case_id: "CASE-0007", scenario_type: "mule.classic" }),
    result({ case_id: "CASE-0002", scenario_type: "mule.classic" }),
  ];
  assert.deepEqual(sortCases(rows).map((r) => r.case_id), ["CASE-0002", "CASE-0007", "CASE-0009"]);
  assert.deepEqual(rows.map((r) => r.case_id), ["CASE-0009", "CASE-0007", "CASE-0002"]);
});

test("right and wrong are counted per family, and a failed case counts as wrong", () => {
  const rows = [
    result({ scenario_type: "mule.classic" }),
    result({ scenario_type: "mule.cashout", correct: false, predicted: "close" }),
    result({ scenario_type: "seller.shop" }),
    result({ scenario_type: "seller.shop", error: "boom", correct: false, predicted: null }),
    result({ scenario_type: "seller.shop" }),
  ];
  assert.deepEqual(accuracyByFamily(rows), [
    { family: "mule", cases: 2, right: 1, wrong: 1 },
    { family: "seller", cases: 3, right: 2, wrong: 1 },
  ]);
});

test("no results gives no rows", () => {
  assert.deepEqual(accuracyByFamily([]), []);
});
