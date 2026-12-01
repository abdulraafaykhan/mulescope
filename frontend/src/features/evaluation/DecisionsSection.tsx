/**
 * Decisions: did the system pick Close, Escalate or STR draft correctly, and
 * which mistakes did it make. Runs saved before per-decision scores existed
 * still show the mistake table and say why the score table is empty. Also holds
 * the three tables of this section: the mistake table, the score per decision
 * and the right/wrong count per scenario type.
 */
import type { EvalDecisionScores, EvalMetrics } from "../../types/api";
import { DispositionChip } from "../../components/ui/chips";
import { Panel, StatTile } from "../../components/ui/primitives";
import { DISPOSITION_LABEL, humanize, pct } from "../../lib/format";
import { DISPOSITION_COLOR } from "../../lib/meta";
import { accuracyByFamily, type FamilyAccuracy } from "./caseRows";
import { DECISIONS } from "./numbers";
import { RunNotReady, SectionHeader, type SectionProps } from "./parts";

const GOOD = "color-mix(in srgb, var(--c-risk-low) 18%, transparent)";
const BAD = "color-mix(in srgb, var(--c-risk-critical) 18%, transparent)";
const FAILED = "color-mix(in srgb, var(--c-risk-medium) 22%, transparent)";

function Cell({ n, fill }: { n: number; fill: string }) {
  return (
    <td className="h-12 border border-line text-center text-base" style={{ background: n ? fill : undefined, color: n ? undefined : "var(--c-text-muted)" }}>
      {n}
    </td>
  );
}

/**
 * Mistake table: each row is what the case should have got, each column what
 * the system chose. The last column, "Failed", holds cases that crashed or
 * produced no decision, so they are visible instead of silently dropped.
 */
function ConfusionTable({ confusion }: { confusion: EvalMetrics["confusion"] }) {
  return (
    <table className="num w-full text-sm">
      <caption className="sr-only">Cases by what they should have got and what the system chose</caption>
      <thead>
        <tr>
          <th scope="col" className="px-2 py-1 text-left text-[11px] font-normal text-muted">Should have been ↓ / It chose →</th>
          {DECISIONS.map((d) => (
            <th key={d} scope="col" className="px-3 py-1 text-xs font-medium" style={{ color: DISPOSITION_COLOR[d] }}>{DISPOSITION_LABEL[d]}</th>
          ))}
          <th scope="col" className="px-3 py-1 text-xs font-medium text-risk-medium">Failed</th>
        </tr>
      </thead>
      <tbody>
        {DECISIONS.map((expected) => (
          <tr key={expected}>
            <th scope="row" className="px-2 py-1 text-left text-xs font-medium" style={{ color: DISPOSITION_COLOR[expected] }}>{DISPOSITION_LABEL[expected]}</th>
            {DECISIONS.map((chosen) => {
              const n = confusion[expected]?.[chosen] ?? 0;
              return <Cell key={chosen} n={n} fill={chosen === expected ? GOOD : BAD} />;
            })}
            <Cell n={confusion[expected]?.error ?? 0} fill={FAILED} />
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const COLUMNS = [
  { key: "support", label: "Cases", hint: "Cases that should get this decision" },
  { key: "recall", label: "Caught", hint: "Of the cases that should get it, how many did" },
  { key: "precision", label: "Right when chosen", hint: "Of the times it chose this, how often it was right" },
  { key: "f1", label: "Overall", hint: "Caught and right-when-chosen combined" },
] as const;

/**
 * One row per decision: how many cases should get it, how many of those it
 * caught, and how often it was right when it chose it. A dash means "no cases
 * of this kind", which is not the same as 0%.
 */
function DecisionTable({ scores }: { scores: Record<string, EvalDecisionScores> }) {
  return (
    <div>
      <table className="num w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-secondary">
            <th scope="col" className="px-3 py-2 font-medium">Decision</th>
            {COLUMNS.map((c) => (
              <th key={c.key} scope="col" title={c.hint} className="px-3 py-2 text-right font-medium">{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {DECISIONS.map((d) => {
            const s = scores[d];
            return (
              <tr key={d} className="border-t border-line/60">
                <th scope="row" className="px-3 py-2 text-left"><DispositionChip value={d} /></th>
                <td className="px-3 py-2 text-right">{s?.support ?? "—"}</td>
                <td className="px-3 py-2 text-right">{pct(s?.recall)}</td>
                <td className="px-3 py-2 text-right">{pct(s?.precision)}</td>
                <td className="px-3 py-2 text-right">{pct(s?.f1)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="border-t border-line/60 px-3 py-2 text-xs text-muted">
        Caught: of the cases that should get this decision, how many did. Right when chosen: of the times the system chose it, how often it was right. Overall: the two combined.
      </p>
    </div>
  );
}

/** Right and wrong decisions per scenario type (mule, seller, group, ...). A failed case counts as wrong. */
function FamilyAccuracyTable({ rows }: { rows: FamilyAccuracy[] }) {
  if (rows.length === 0) return <p className="p-3 text-sm text-muted">No cases in this run yet.</p>;
  return (
    <table className="num w-full text-sm">
      <thead>
        <tr className="text-left text-xs text-secondary">
          <th scope="col" className="px-3 py-2 font-medium">Scenario type</th>
          <th scope="col" className="px-3 py-2 text-right font-medium">Cases</th>
          <th scope="col" className="px-3 py-2 text-right font-medium">Right</th>
          <th scope="col" className="px-3 py-2 text-right font-medium">Wrong or failed</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.family} className="border-t border-line/60">
            <th scope="row" className="px-3 py-2 text-left font-normal text-primary">{humanize(row.family)}</th>
            <td className="px-3 py-2 text-right">{row.cases}</td>
            <td className="px-3 py-2 text-right text-risk-low">{row.right}</td>
            <td className="px-3 py-2 text-right" style={{ color: row.wrong ? "var(--c-risk-critical)" : undefined }}>{row.wrong}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function DecisionsSection({ run, results }: SectionProps) {
  const m = run.metrics;
  return (
    <>
      <SectionHeader title="Decisions" blurb="Did it pick Close, Escalate or STR draft correctly?" />
      {!m ? (
        <RunNotReady scored={results.length} />
      ) : (
        <>
          <div className="grid gap-3 md:grid-cols-2">
            <StatTile label="Accuracy when finished" value={pct(m.accuracy, 1)} hint={`${m.correct} right of ${m.evaluated} finished cases`} />
            <StatTile label="Average catch rate" value={pct(m.balanced_accuracy, 1)} hint="how many it caught, averaged over the 3 decisions" />
          </div>
          <Panel title="What it chose" bodyClass="p-3"><ConfusionTable confusion={m.confusion} /></Panel>
          <Panel title="Each decision" bodyClass="overflow-x-auto">
            {m.per_class ? (
              <DecisionTable scores={m.per_class} />
            ) : (
              <p className="p-3 text-sm text-muted">This run was saved before per-decision scores existed. Run the evals again to see them.</p>
            )}
          </Panel>
          <Panel title="By scenario type" bodyClass="overflow-x-auto"><FamilyAccuracyTable rows={accuracyByFamily(results)} /></Panel>
        </>
      )}
    </>
  );
}
