/**
 * One row per decision: how many cases should get it, how many of those it
 * caught, and how often it was right when it chose it. A dash means "no cases
 * of this kind", which is not the same as 0%.
 */
import type { EvalDecisionScores } from "../../types/api";
import { pct } from "../../lib/format";
import { DispositionChip } from "../../components/ui/chips";
import { DECISIONS } from "./numbers";

const COLUMNS = [
  { key: "support", label: "Cases", hint: "Cases that should get this decision" },
  { key: "recall", label: "Caught", hint: "Of the cases that should get it, how many did" },
  { key: "precision", label: "Right when chosen", hint: "Of the times it chose this, how often it was right" },
  { key: "f1", label: "Overall", hint: "Caught and right-when-chosen combined" },
] as const;

export function DecisionTable({ scores }: { scores: Record<string, EvalDecisionScores> }) {
  return (
    <div>
      <table className="num w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-secondary">
            <th scope="col" className="px-3 py-2 font-medium">Decision</th>
            {COLUMNS.map((c) => (
              <th key={c.key} scope="col" title={c.hint} className="px-3 py-2 text-right font-medium">{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {DECISIONS.map((d) => {
            const s = scores[d];
            return (
              <tr key={d} className="border-t border-line/60">
                <th scope="row" className="px-3 py-2 text-left"><DispositionChip value={d} /></th>
                <td className="px-3 py-2 text-right">{s?.support ?? "—"}</td>
                <td className="px-3 py-2 text-right">{pct(s?.recall)}</td>
                <td className="px-3 py-2 text-right">{pct(s?.precision)}</td>
                <td className="px-3 py-2 text-right">{pct(s?.f1)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="border-t border-line/60 px-3 py-2 text-xs text-muted">
        Caught: of the cases that should get this decision, how many did. Right when chosen: of the times the system chose it, how often it was right. Overall: the two combined.
      </p>
    </div>
  );
}
