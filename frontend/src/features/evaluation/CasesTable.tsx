/** One row per test case. Clicking a row opens the case detail panel. */
import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import type { ReactNode } from "react";
import type { EvalResult } from "../../types/api";
import { DispositionChip } from "../../components/ui/chips";
import { Empty } from "../../components/ui/primitives";
import { PROBLEM_LABEL, problemsOf } from "./caseRows";

function ResultMark({ r }: { r: EvalResult }): ReactNode {
  if (r.error) return <span className="flex items-center gap-1 text-risk-medium"><AlertTriangle size={14} aria-hidden /> Failed</span>;
  if (r.correct) return <span className="flex items-center gap-1 text-risk-low"><CheckCircle2 size={14} aria-hidden /> Right</span>;
  return <span className="flex items-center gap-1 text-risk-critical"><XCircle size={14} aria-hidden /> Wrong</span>;
}

export function CasesTable({ cases, onOpen }: { cases: EvalResult[]; onOpen: (r: EvalResult) => void }) {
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
