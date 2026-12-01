/**
 * Evidence: did the investigation find the warning signs the scenarios were
 * built to show? A case can reach the right decision and still miss a sign, so
 * this checks the reasons, not only the answer. Signs that fired but were not
 * planted are not counted against the run. Also holds the two tables of this
 * section: planted signs found per scenario type, and the cases that missed some.
 */
import { Link } from "react-router";
import type { EvalFamilyRecall, EvalResult } from "../../types/api";
import { Chip } from "../../components/ui/chips";
import { Empty, Panel, StatTile } from "../../components/ui/primitives";
import { humanize, pct } from "../../lib/format";
import { atLeast, signName } from "./numbers";
import { RunNotReady, SectionHeader, TargetTile, type SectionProps } from "./parts";

const hasMiss = (r: EvalResult) => !r.error && (r.evidence_missing?.length ?? 0) > 0;
const wasChecked = (r: EvalResult) => !r.error && (r.evidence_expected?.length ?? 0) > 0;

/** Planted warning signs found, one row per kind of scenario (mule, seller, group, ...). */
function FamilyRecallTable({ families }: { families: Record<string, EvalFamilyRecall> }) {
  const rows = Object.entries(families);
  if (rows.length === 0) return <p className="p-3 text-sm text-muted">No planted signs were checked in this run.</p>;
  return (
    <table className="num w-full text-sm">
      <thead>
        <tr className="text-left text-xs text-secondary">
          <th scope="col" className="px-3 py-2 font-medium">Scenario type</th>
          <th scope="col" className="px-3 py-2 text-right font-medium">Planted</th>
          <th scope="col" className="px-3 py-2 text-right font-medium">Found</th>
          <th scope="col" className="px-3 py-2 text-right font-medium">Share found</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(([family, c]) => (
          <tr key={family} className="border-t border-line/60">
            <th scope="row" className="px-3 py-2 text-left font-normal text-primary">{humanize(family)}</th>
            <td className="px-3 py-2 text-right">{c.expected}</td>
            <td className="px-3 py-2 text-right">{c.found}</td>
            <td className="px-3 py-2 text-right">{pct(c.recall, 1)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** The cases where a planted warning sign did not show up, with the signs they missed. */
function MissedSignsList({ cases }: { cases: EvalResult[] }) {
  if (cases.length === 0) return <Empty>No case missed a planted sign.</Empty>;
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="text-left text-xs text-secondary">
          <th scope="col" className="px-3 py-2 font-medium">Case</th>
          <th scope="col" className="px-3 py-2 font-medium">Scenario</th>
          <th scope="col" className="px-3 py-2 font-medium">Signs it missed</th>
        </tr>
      </thead>
      <tbody>
        {cases.map((r) => (
          <tr key={r.id} className="border-t border-line/60 align-top">
            <td className="num px-3 py-2"><Link to={`/cases/${r.case_id}`} className="text-accent hover:underline">{r.case_id}</Link></td>
            <td className="num px-3 py-2 text-secondary">{r.scenario_type}</td>
            <td className="px-3 py-2">
              <div className="flex flex-wrap gap-1.5">
                {(r.evidence_missing ?? []).map((key) => (
                  <Chip key={key} color="var(--c-risk-high)" title={key}>{signName(key)}</Chip>
                ))}
              </div>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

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
