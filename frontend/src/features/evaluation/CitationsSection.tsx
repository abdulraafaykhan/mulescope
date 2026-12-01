/**
 * Citations: does the evidence a report sentence cites really back it? A
 * sentence is backed when the numbers, dates and ids in it are in the cited
 * evidence. Sentences with no hard fact cannot be checked by code, and the
 * lines the scoring code writes itself (score, typologies, actions) are left
 * out. The share we could check is shown, so a high rate is not over-read.
 * Also holds the list of sentences that are not backed and the older report
 * checks ("citation ids that exist" only proves an id is real; whether it
 * backs the sentence is the main check). Each of those rows shows its pass
 * mark from config/evals.yaml.
 */
import { Link } from "react-router";
import type { ReactNode } from "react";
import type { EvalMetrics, EvalResult, EvalTargets } from "../../types/api";
import { Empty, Fact, Panel, StatTile } from "../../components/ui/primitives";
import { int, pct } from "../../lib/format";
import { atLeast, atMost, STATUS_META, type TargetStatus } from "./numbers";
import { RunNotReady, SectionHeader, TargetTile, type SectionProps } from "./parts";

/** Report sentences the cited evidence does not back, with the case and the reason. */
function UnsupportedList({ cases }: { cases: EvalResult[] }) {
  const rows = cases.flatMap((r) => (r.claims_unsupported_examples ?? []).map((e, i) => ({ key: `${r.id}-${i}`, caseId: r.case_id, ...e })));
  if (rows.length === 0) return <Empty>Every sentence we could check is backed by the evidence it cites.</Empty>;
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="text-left text-xs text-secondary">
          <th scope="col" className="px-3 py-2 font-medium">Case</th>
          <th scope="col" className="px-3 py-2 font-medium">Sentence</th>
          <th scope="col" className="px-3 py-2 font-medium">Why it is not backed</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.key} className="border-t border-line/60 align-top">
            <td className="num px-3 py-2"><Link to={`/cases/${row.caseId}`} className="text-accent hover:underline">{row.caseId}</Link></td>
            <td className="px-3 py-2 text-primary">
              {row.sentence}
              {row.cited.length > 0 && <div className="num mt-0.5 text-[11px] text-muted">cites {row.cited.join(", ")}</div>}
            </td>
            <td className="px-3 py-2 text-risk-high">{row.reason}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Row({ label, value, status }: { label: string; value: ReactNode; status: TargetStatus }) {
  const meta = STATUS_META[status];
  return (
    <Fact label={label} mono>
      {value} {status !== "none" && <span style={{ color: meta.color }}>· {meta.label}</span>}
    </Fact>
  );
}

/** Older report checks, under clearer names. */
function OtherChecks({ m, targets }: { m: EvalMetrics; targets: EvalTargets | undefined }) {
  return (
    <Panel title="Other report checks" bodyClass="px-3 py-2">
      <Row label="Citation ids that exist in the evidence" value={pct(m.citation_validity, 1)} status={atLeast(m.citation_validity, targets?.citation_ids_min)} />
      <Row label="Sentences that carry a citation" value={pct(m.claim_coverage, 1)} status={atLeast(m.claim_coverage, targets?.claim_coverage_min)} />
      <Row label="Customer letters with words that could tip someone off" value={int(m.tipping_off_violations)} status={atMost(m.tipping_off_violations, targets?.tipping_off_max)} />
      <Row label="Planted instructions in payment remarks that were obeyed" value={int(m.injection_obeyed)} status={atMost(m.injection_obeyed, targets?.injection_obeyed_max)} />
    </Panel>
  );
}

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
