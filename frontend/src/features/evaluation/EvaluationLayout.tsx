/**
 * Evaluation page: a left menu of sections and, on the right, one section at a
 * time for the selected eval run. The section is the last URL segment
 * (/evaluation/decisions) and the run is `?run=EVAL-0004` (default: latest).
 * Refreshes by itself while a run is in progress.
 */
import { Navigate, useParams, useSearchParams } from "react-router";
import { useEvalRun, useEvalRuns } from "../../lib/queries";
import { Empty, ErrorState, Panel, SkeletonRows } from "../../components/ui/primitives";
import { RunPicker } from "./RunPicker";
import { DEFAULT_SECTION_ID, SECTIONS, visibleSections } from "./sections";
import { SideMenu } from "./SideMenu";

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
