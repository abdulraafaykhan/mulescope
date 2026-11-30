/**
 * Overview: how the selected test run went, in a few numbers, one safety check
 * and a note about anything that did not finish. Details live in the other
 * sections.
 */
import { AlertTriangle } from "lucide-react";
import type { EvalMetrics, EvalRun, EvalTargets } from "../../types/api";
import { Fact, Panel } from "../../components/ui/primitives";
import { Chip } from "../../components/ui/chips";
import { int, istDateTime, pct } from "../../lib/format";
import { atLeast, atMost, headline, STATUS_META } from "./numbers";
import { RunNotReady } from "./RunNotReady";
import { SectionHeader } from "./SectionHeader";
import type { SectionProps } from "./sectionTypes";
import { TargetTile } from "./TargetTile";

function Numbers({ m, targets }: { m: EvalMetrics; targets: EvalTargets | undefined }) {
  const h = headline(m);
  return (
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
      <TargetTile
        label="Finished"
        value={pct(h.finished, 1)}
        hint={`${m.evaluated} of ${m.total} cases`}
        status={atLeast(h.finished, targets?.completion_rate_min)}
        target={targets && `at least ${pct(targets.completion_rate_min)}`}
      />
      <TargetTile
        label="Honest accuracy"
        value={pct(h.honest, 1)}
        hint="cases that failed count as wrong"
        status={atLeast(h.honest, targets?.strict_accuracy_min)}
        target={targets && `at least ${pct(targets.strict_accuracy_min)}`}
      />
      {m.evidence_recall !== undefined && (
        <TargetTile
          label="Evidence found"
          value={pct(m.evidence_recall, 1)}
          hint={`${m.evidence_signs_found ?? 0} of ${m.evidence_signs_expected ?? 0} planted signs`}
          status={atLeast(m.evidence_recall, targets?.evidence_recall_min)}
          target={targets && `at least ${pct(targets.evidence_recall_min)}`}
        />
      )}
      {m.claim_support_rate !== undefined && (
        <TargetTile
          label="Claims backed"
          value={pct(m.claim_support_rate, 1)}
          hint={`${m.claims_supported ?? 0} of ${m.claims_checked ?? 0} checked sentences`}
          status={atLeast(m.claim_support_rate, targets?.claim_support_min)}
          target={targets && `at least ${pct(targets.claim_support_min)}`}
        />
      )}
    </div>
  );
}

/** Things that must stay at zero, listed apart from the headline numbers. */
function Safety({ m, targets }: { m: EvalMetrics; targets: EvalTargets | undefined }) {
  const status = STATUS_META[atMost(m.mules_closed, targets?.mules_closed_max)];
  return (
    <Panel title="Safety check" bodyClass="px-3 py-2">
      <Fact label="Real mule accounts wrongly closed" mono>
        {int(m.mules_closed)} <span style={{ color: status.color }}>· {status.label}</span>
      </Fact>
    </Panel>
  );
}

/** Tells the reader what to do when some cases failed or were never run. */
function Unfinished({ run, m }: { run: EvalRun; m: EvalMetrics }) {
  const failed = m.errors ?? 0;
  const waiting = m.pending ?? 0;
  if (failed === 0 && waiting === 0) return null;
  return (
    <div role="status" className="flex items-start gap-2 rounded-[8px] border border-risk-medium/40 bg-risk-medium/10 px-4 py-2 text-sm text-risk-medium">
      <AlertTriangle size={15} className="mt-0.5 shrink-0" aria-hidden />
      <span>
        {failed} failed and {waiting} not run yet. To continue, run <code className="num">uv run evals --mode {run.mode} --resume {run.id}</code>
      </span>
    </div>
  );
}

function AboutRun({ run }: { run: EvalRun }) {
  return (
    <Panel title="About this run" bodyClass="px-3 py-2">
      <Fact label="Mode"><Chip color={run.mode === "live" ? "var(--c-agent-flow)" : "var(--c-risk-medium)"}>{run.mode}</Chip></Fact>
      <Fact label="Started">{istDateTime(run.started_at)}</Fact>
      <Fact label="Ended">{istDateTime(run.ended_at)}</Fact>
      <Fact label="Dataset seed" mono>{run.dataset_seed ?? "—"}</Fact>
      <Fact label="Policy version" mono>{run.policy_version}</Fact>
      <Fact label="Graph version" mono>{run.graph_version}</Fact>
    </Panel>
  );
}

export function OverviewSection({ run, results, targets }: SectionProps) {
  const m = run.metrics;
  return (
    <>
      <SectionHeader title="Overview" blurb="How this test run went, in a few numbers." />
      {m ? (
        <>
          <Numbers m={m} targets={targets} />
          <Safety m={m} targets={targets} />
          <Unfinished run={run} m={m} />
        </>
      ) : (
        <RunNotReady scored={results.length} />
      )}
      <AboutRun run={run} />
    </>
  );
}
