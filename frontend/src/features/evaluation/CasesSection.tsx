/**
 * Cases: every test case in the run, one row each. Search by case id or
 * scenario, or show only the cases with a problem, and click a row to see why.
 * Also holds the table, one row per test case; clicking a row opens the case
 * detail panel.
 */
import { useMemo, useState, type ReactNode } from "react";
import { AlertTriangle, CheckCircle2, Search, XCircle } from "lucide-react";
import type { EvalResult } from "../../types/api";
import { DispositionChip } from "../../components/ui/chips";
import { Empty, Panel } from "../../components/ui/primitives";
import { CaseDrawer } from "./CaseDrawer";
import { filterCases, PROBLEM_LABEL, problemsOf, sortCases } from "./caseRows";
import { SectionHeader, type SectionProps } from "./parts";

function ResultMark({ r }: { r: EvalResult }): ReactNode {
  if (r.error) return <span className="flex items-center gap-1 text-risk-medium"><AlertTriangle size={14} aria-hidden /> Failed</span>;
  if (r.correct) return <span className="flex items-center gap-1 text-risk-low"><CheckCircle2 size={14} aria-hidden /> Right</span>;
  return <span className="flex items-center gap-1 text-risk-critical"><XCircle size={14} aria-hidden /> Wrong</span>;
}

function CasesTable({ cases, onOpen }: { cases: EvalResult[]; onOpen: (r: EvalResult) => void }) {
  if (cases.length === 0) return <Empty>No case matches.</Empty>;
  return (
    <table className="w-full text-sm">
      <thead>
        <tr className="text-left text-xs text-secondary">
          <th scope="col" className="px-3 py-2 font-medium">Decision</th>
          <th scope="col" className="px-3 py-2 font-medium">Case</th>
          <th scope="col" className="px-3 py-2 font-medium">Scenario</th>
          <th scope="col" className="px-3 py-2 font-medium">Should be</th>
          <th scope="col" className="px-3 py-2 font-medium">It chose</th>
          <th scope="col" className="px-3 py-2 font-medium">Problems</th>
        </tr>
      </thead>
      <tbody>
        {cases.map((r) => {
          const problems = problemsOf(r).map((p) => PROBLEM_LABEL[p]);
          return (
            <tr key={r.id} onClick={() => onOpen(r)} className="cursor-pointer border-t border-line/60 hover:bg-elevated/60">
              <td className="px-3 py-2"><ResultMark r={r} /></td>
              <td className="px-3 py-2"><button type="button" className="num text-accent hover:underline">{r.case_id}</button></td>
              <td className="num px-3 py-2 text-secondary">{r.scenario_type}</td>
              <td className="px-3 py-2"><DispositionChip value={r.expected} /></td>
              <td className="px-3 py-2"><DispositionChip value={r.predicted} /></td>
              <td className="px-3 py-2 text-xs text-muted">{problems.length ? problems.join(", ") : "None"}</td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

export function CasesSection({ results }: SectionProps) {
  const [search, setSearch] = useState("");
  const [onlyProblems, setOnlyProblems] = useState(false);
  const [open, setOpen] = useState<EvalResult | null>(null);
  const sorted = useMemo(() => sortCases(results), [results]);
  const shown = useMemo(() => filterCases(sorted, search, onlyProblems), [sorted, search, onlyProblems]);
  const withProblems = useMemo(() => sorted.filter((r) => problemsOf(r).length > 0).length, [sorted]);
  return (
    <>
      <SectionHeader title="Cases" blurb="Every test case in this run. Click one to see what happened." />
      <div className="flex flex-wrap items-center gap-4">
        <label className="flex h-8 items-center gap-2 rounded-md border border-line bg-elevated px-2 text-sm text-secondary">
          <Search size={14} aria-hidden />
          <span className="sr-only">Search cases</span>
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Case or scenario"
            className="w-48 bg-transparent text-primary outline-none placeholder:text-muted"
          />
        </label>
        <label className="flex items-center gap-2 text-sm text-secondary">
          <input type="checkbox" checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} />
          Only cases with a problem ({withProblems})
        </label>
        <span className="num ml-auto text-xs text-muted">Showing {shown.length} of {sorted.length}</span>
      </div>
      <Panel bodyClass="overflow-x-auto"><CasesTable cases={shown} onOpen={setOpen} /></Panel>
      <CaseDrawer result={open} onClose={() => setOpen(null)} />
    </>
  );
}
