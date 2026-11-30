/** Report sentences the cited evidence does not back, with the case and the reason. */
import { Link } from "react-router";
import type { EvalResult } from "../../types/api";
import { Empty } from "../../components/ui/primitives";

export function UnsupportedList({ cases }: { cases: EvalResult[] }) {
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
