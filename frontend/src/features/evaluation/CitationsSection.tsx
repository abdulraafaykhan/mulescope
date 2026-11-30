/**
 * Citations: does the evidence a report sentence cites really back it? A
 * sentence is backed when the numbers, dates and ids in it are in the cited
 * evidence. Sentences with no hard fact cannot be checked by code, and the
 * lines the scoring code writes itself (score, typologies, actions) are left
 * out. The share we could check is shown, so a high rate is not over-read.
 */
import { Panel } from "../../components/ui/primitives";
import { StatTile } from "../../components/ui/StatTile";
import { int, pct } from "../../lib/format";
import { atLeast } from "./numbers";
import { OtherChecks } from "./OtherChecks";
import { RunNotReady } from "./RunNotReady";
import { SectionHeader } from "./SectionHeader";
import type { SectionProps } from "./sectionTypes";
import { TargetTile } from "./TargetTile";
import { UnsupportedList } from "./UnsupportedList";

export function CitationsSection({ run, results, targets }: SectionProps) {
  const m = run.metrics;
  const withMisses = results.filter((r) => !r.error && (r.claims_unsupported ?? 0) > 0);
  const listed = withMisses.reduce((n, r) => n + (r.claims_unsupported_examples?.length ?? 0), 0);
  const narrated = (m?.claims_total ?? 0) - (m?.claims_policy ?? 0);
  return (
    <>
      <SectionHeader title="Citations" blurb="Does the evidence a sentence cites really back it?" />
      {!m && <RunNotReady scored={results.length} />}
      {m && m.claim_support_rate === undefined && (
        <Panel bodyClass="p-4 text-sm text-muted">This run was saved before citation checks existed. Run the evals again to see them.</Panel>
      )}
      {m && m.claim_support_rate !== undefined && (
        <>
          <div className="grid gap-3 md:grid-cols-3">
            <TargetTile
              label="Backed by their evidence"
              value={pct(m.claim_support_rate, 1)}
              hint={`${m.claims_supported ?? 0} of ${m.claims_checked ?? 0} checked sentences`}
              status={atLeast(m.claim_support_rate, targets?.claim_support_min)}
              target={targets && `at least ${pct(targets.claim_support_min)}`}
            />
            <StatTile label="Not backed" value={int(m.claims_unsupported)} hint="a fact the evidence does not hold" />
            <StatTile label="Could not check" value={int(m.claims_not_checkable)} hint="no number, date or id in them" />
          </div>
          <Panel bodyClass="p-3 text-sm text-secondary">
            We could check {pct(m.claim_checked_share, 0)} of the {int(narrated)} sentences the writer narrated. {int(m.claims_policy)} more lines are written by the scoring code (score, typologies, actions), so they are not checked here.
          </Panel>
          <Panel title={`Sentences that are not backed (${listed})`} bodyClass="overflow-x-auto"><UnsupportedList cases={withMisses} /></Panel>
          <OtherChecks m={m} targets={targets} />
          <p className="text-xs text-muted">This proves the numbers are in the cited evidence. It does not prove the sentence reasons about them well; that needs a person or a stronger judge.</p>
        </>
      )}
    </>
  );
}
