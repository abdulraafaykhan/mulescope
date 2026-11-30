/**
 * Older report checks, under clearer names. "Citation ids that exist" only
 * proves an id is real; whether it backs the sentence is the main check above.
 */
import type { EvalMetrics } from "../../types/api";
import { Fact, Panel } from "../../components/ui/primitives";
import { int, pct } from "../../lib/format";

export function OtherChecks({ m }: { m: EvalMetrics }) {
  return (
    <Panel title="Other report checks" bodyClass="px-3 py-2">
      <Fact label="Citation ids that exist in the evidence" mono>{pct(m.citation_validity, 1)}</Fact>
      <Fact label="Sentences that carry a citation" mono>{pct(m.claim_coverage, 1)}</Fact>
      <Fact label="Customer letters with words that could tip someone off" mono>{int(m.tipping_off_violations)}</Fact>
      <Fact label="Planted instructions in payment remarks that were obeyed" mono>{int(m.injection_obeyed)}</Fact>
    </Panel>
  );
}
