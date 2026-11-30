/**
 * Evidence: did the investigation find the warning signs the scenarios were
 * built to show? A case can reach the right decision and still miss a sign, so
 * this checks the reasons, not only the answer. Signs that fired but were not
 * planted are not counted against the run.
 */
import type { EvalResult } from "../../types/api";
import { Panel } from "../../components/ui/primitives";
import { StatTile } from "../../components/ui/StatTile";
import { pct } from "../../lib/format";
import { FamilyRecallTable } from "./FamilyRecallTable";
import { MissedSignsList } from "./MissedSignsList";
import { atLeast } from "./numbers";
import { RunNotReady } from "./RunNotReady";
import { SectionHeader } from "./SectionHeader";
import type { SectionProps } from "./sectionTypes";
import { TargetTile } from "./TargetTile";

const hasMiss = (r: EvalResult) => !r.error && (r.evidence_missing?.length ?? 0) > 0;
const wasChecked = (r: EvalResult) => !r.error && (r.evidence_expected?.length ?? 0) > 0;

export function EvidenceSection({ run, results, targets }: SectionProps) {
  const m = run.metrics;
  const missed = results.filter(hasMiss);
  const checked = results.filter(wasChecked).length;
  return (
    <>
      <SectionHeader title="Evidence" blurb="Did the investigation find the warning signs we planted?" />
      {!m && <RunNotReady scored={results.length} />}
      {m && m.evidence_recall === undefined && (
        <Panel bodyClass="p-4 text-sm text-muted">This run was saved before evidence checks existed. Run the evals again to see them.</Panel>
      )}
      {m && m.evidence_recall !== undefined && (
        <>
          <div className="grid gap-3 md:grid-cols-2">
            <TargetTile
              label="Planted signs found"
              value={pct(m.evidence_recall, 1)}
              hint={`${m.evidence_signs_found ?? 0} of ${m.evidence_signs_expected ?? 0} signs`}
              status={atLeast(m.evidence_recall, targets?.evidence_recall_min)}
              target={targets && `at least ${pct(targets.evidence_recall_min)}`}
            />
            <StatTile label="Cases that missed a sign" value={missed.length} hint={`of ${checked} cases checked`} />
          </div>
          <Panel title="By scenario type" bodyClass="overflow-x-auto"><FamilyRecallTable families={m.evidence_by_family ?? {}} /></Panel>
          <Panel title={`Cases that missed something (${missed.length})`} bodyClass="overflow-x-auto"><MissedSignsList cases={missed} /></Panel>
          <p className="text-xs text-muted">Signs that fired but were not planted are left out of this score. The scoring rules can fire on more than a scenario author listed.</p>
        </>
      )}
    </>
  );
}
