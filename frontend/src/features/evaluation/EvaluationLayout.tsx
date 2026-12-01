/**
 * Evaluation page: a left menu of sections and, on the right, one section at a
 * time for the selected eval run. The section is the last URL segment
 * (/evaluation/decisions) and the run is `?run=EVAL-0004` (default: latest).
 * Refreshes by itself while a run is in progress. Also holds the run picker
 * (which run the sections show, and whether it is still going) and the
 * left-hand menu, one row per section; the selected run stays in the URL
 * (`?run=`), so moving between sections keeps the same run.
 */
import { Navigate, NavLink, useParams, useSearchParams } from "react-router";
import { CheckCircle2, Loader2 } from "lucide-react";
import type { EvalRun } from "../../types/api";
import { Chip } from "../../components/ui/chips";
import { useEvalRun, useEvalRuns } from "../../lib/queries";
import { Empty, ErrorState, Panel, SkeletonRows } from "../../components/ui/primitives";
import { istDateTime } from "../../lib/format";
import { DEFAULT_SECTION_ID, SECTIONS, visibleSections, type EvalSection } from "./sections";

function StatusChip({ run }: { run: EvalRun }) {
  return run.status === "running" ? (
    <Chip color="var(--c-risk-medium)" icon={<Loader2 size={12} className="animate-spin" aria-hidden />}>In progress</Chip>
  ) : (
    <Chip color="var(--c-risk-low)" icon={<CheckCircle2 size={12} aria-hidden />}>Complete</Chip>
  );
}

/** Picks which eval run the sections show, and says whether it is still going. */
function RunPicker({ runs, value, onChange }: { runs: EvalRun[]; value: string | null; onChange: (id: string) => void }) {
  const selected = runs.find((r) => r.id === value);
  return (
    <div className="flex flex-wrap items-center gap-3">
      <label className="flex items-center gap-2 text-sm text-secondary">
        Test run
        <select
          value={value ?? ""}
          onChange={(e) => onChange(e.target.value)}
          className="h-8 rounded-md border border-line bg-elevated px-2 text-sm text-primary"
        >
          {runs.map((r) => (
            <option key={r.id} value={r.id}>{`${r.id} · ${r.mode} · ${istDateTime(r.started_at)}`}</option>
          ))}
        </select>
      </label>
      {selected && <StatusChip run={selected} />}
    </div>
  );
}

function rowClass({ isActive }: { isActive: boolean }) {
  return `flex h-9 items-center gap-2.5 rounded-md px-3 text-sm ${isActive ? "bg-elevated font-medium text-primary" : "text-secondary hover:bg-elevated/60 hover:text-primary"}`;
}

function SideMenu({ sections, search }: { sections: EvalSection[]; search: string }) {
  return (
    <aside className="no-print flex w-56 shrink-0 flex-col border-r border-line bg-panel">
      <div className="px-4 pt-4 pb-3">
        <h2 className="text-xs font-semibold tracking-wide text-muted uppercase">Evaluation</h2>
        <p className="mt-0.5 text-xs text-muted">Practice test on planted cases</p>
      </div>
      <nav aria-label="Evaluation sections" className="flex flex-col gap-0.5 px-2">
        {sections.map(({ id, label, icon: Icon }) => (
          <NavLink key={id} to={{ pathname: `/evaluation/${id}`, search }} className={rowClass}>
            <Icon size={15} aria-hidden /> {label}
          </NavLink>
        ))}
      </nav>
      <p className="mt-auto p-4 text-[11px] text-muted">
        Start a test from a terminal:
        <code className="num mt-1 block text-secondary">uv run evals --mode fallback</code>
      </p>
    </aside>
  );
}

export default function EvaluationLayout() {
  const { section } = useParams();
  const [params, setParams] = useSearchParams();
  const runs = useEvalRuns();
  const runId = params.get("run") ?? runs.data?.[0]?.id ?? null;
  const detail = useEvalRun(runId);
  const active = SECTIONS.find((s) => s.id === section);
  const search = params.toString() ? `?${params.toString()}` : "";
  if (!active) return <Navigate to={{ pathname: `/evaluation/${DEFAULT_SECTION_ID}`, search }} replace />;
  const selectRun = (id: string) =>
    setParams((p) => {
      const next = new URLSearchParams(p);
      next.set("run", id);
      return next;
    });
  const Section = active.Component;
  return (
    <div className="flex h-full">
      <SideMenu sections={visibleSections(detail.data ? detail.data.run.metrics : undefined, active.id)} search={search} />
      <div className="min-w-0 flex-1 overflow-y-auto">
        <div className="mx-auto flex max-w-[1000px] flex-col gap-4 p-6">
          {runs.isLoading && <SkeletonRows rows={6} />}
          {runs.isError && <ErrorState error={runs.error} />}
          {runs.data?.length === 0 && (
            <Panel>
              <Empty>
                No test runs yet. In a terminal, run <code className="num">uv run evals --mode fallback</code>
              </Empty>
            </Panel>
          )}
          {runs.data && runs.data.length > 0 && <RunPicker runs={runs.data} value={runId} onChange={selectRun} />}
          {detail.isLoading && <SkeletonRows rows={6} />}
          {detail.isError && <ErrorState error={detail.error} />}
          {detail.data && <Section run={detail.data.run} results={detail.data.results} targets={detail.data.targets} />}
        </div>
      </div>
    </div>
  );
}
