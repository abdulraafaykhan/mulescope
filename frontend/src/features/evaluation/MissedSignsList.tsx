/** The cases where a planted warning sign did not show up, with the signs they missed. */
import { Link } from "react-router";
import type { EvalResult } from "../../types/api";
import { Chip } from "../../components/ui/chips";
import { Empty } from "../../components/ui/primitives";
import { signName } from "./numbers";

export function MissedSignsList({ cases }: { cases: EvalResult[] }) {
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
