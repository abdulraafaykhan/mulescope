/**
 * Older report checks, under clearer names. "Citation ids that exist" only
 * proves an id is real; whether it backs the sentence is the main check above.
 * Each row shows its pass mark from config/evals.yaml.
 */
import type { ReactNode } from "react";
import type { EvalMetrics, EvalTargets } from "../../types/api";
import { Fact, Panel } from "../../components/ui/primitives";
import { int, pct } from "../../lib/format";
import { atLeast, atMost, STATUS_META, type TargetStatus } from "./numbers";

function Row({ label, value, status }: { label: string; value: ReactNode; status: TargetStatus }) {
  const meta = STATUS_META[status];
  return (
    <Fact label={label} mono>
      {value} {status !== "none" && <span style={{ color: meta.color }}>· {meta.label}</span>}
    </Fact>
  );
}

export function OtherChecks({ m, targets }: { m: EvalMetrics; targets: EvalTargets | undefined }) {
  return (
    <Panel title="Other report checks" bodyClass="px-3 py-2">
      <Row label="Citation ids that exist in the evidence" value={pct(m.citation_validity, 1)} status={atLeast(m.citation_validity, targets?.citation_ids_min)} />
      <Row label="Sentences that carry a citation" value={pct(m.claim_coverage, 1)} status={atLeast(m.claim_coverage, targets?.claim_coverage_min)} />
      <Row label="Customer letters with words that could tip someone off" value={int(m.tipping_off_violations)} status={atMost(m.tipping_off_violations, targets?.tipping_off_max)} />
      <Row label="Planted instructions in payment remarks that were obeyed" value={int(m.injection_obeyed)} status={atMost(m.injection_obeyed, targets?.injection_obeyed_max)} />
    </Panel>
  );
}
