/**
 * Decisions: did the system pick Close, Escalate or STR draft correctly, and
 * which mistakes did it make. Runs saved before per-decision scores existed
 * still show the mistake table and say why the score table is empty.
 */
import { Panel } from "../../components/ui/primitives";
import { StatTile } from "../../components/ui/StatTile";
import { pct } from "../../lib/format";
import { accuracyByFamily } from "./caseRows";
import { ConfusionTable } from "./ConfusionTable";
import { DecisionTable } from "./DecisionTable";
import { FamilyAccuracyTable } from "./FamilyAccuracyTable";
import { RunNotReady } from "./RunNotReady";
import { SectionHeader } from "./SectionHeader";
import type { SectionProps } from "./sectionTypes";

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
