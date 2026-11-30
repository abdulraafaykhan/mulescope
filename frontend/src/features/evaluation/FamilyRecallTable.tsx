/** Planted warning signs found, one row per kind of scenario (mule, seller, group, ...). */
import type { EvalFamilyRecall } from "../../types/api";
import { humanize, pct } from "../../lib/format";

export function FamilyRecallTable({ families }: { families: Record<string, EvalFamilyRecall> }) {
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
