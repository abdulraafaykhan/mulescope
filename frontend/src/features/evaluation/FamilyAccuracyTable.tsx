/** Right and wrong decisions per scenario type (mule, seller, group, ...). A failed case counts as wrong. */
import type { FamilyAccuracy } from "./caseRows";
import { humanize } from "../../lib/format";

export function FamilyAccuracyTable({ rows }: { rows: FamilyAccuracy[] }) {
  if (rows.length === 0) return <p className="p-3 text-sm text-muted">No cases in this run yet.</p>;
  return (
    <table className="num w-full text-sm">
      <thead>
        <tr className="text-left text-xs text-secondary">
          <th scope="col" className="px-3 py-2 font-medium">Scenario type</th>
          <th scope="col" className="px-3 py-2 text-right font-medium">Cases</th>
          <th scope="col" className="px-3 py-2 text-right font-medium">Right</th>
          <th scope="col" className="px-3 py-2 text-right font-medium">Wrong or failed</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.family} className="border-t border-line/60">
            <th scope="row" className="px-3 py-2 text-left font-normal text-primary">{humanize(row.family)}</th>
            <td className="px-3 py-2 text-right">{row.cases}</td>
            <td className="px-3 py-2 text-right text-risk-low">{row.right}</td>
            <td className="px-3 py-2 text-right" style={{ color: row.wrong ? "var(--c-risk-critical)" : undefined }}>{row.wrong}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
