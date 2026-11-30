/**
 * Mistake table: each row is what the case should have got, each column what
 * the system chose. The last column, "Failed", holds cases that crashed or
 * produced no decision, so they are visible instead of silently dropped.
 */
import type { EvalMetrics } from "../../types/api";
import { DISPOSITION_LABEL } from "../../lib/format";
import { DISPOSITION_COLOR } from "../../lib/meta";
import { DECISIONS } from "./numbers";

const GOOD = "color-mix(in srgb, var(--c-risk-low) 18%, transparent)";
const BAD = "color-mix(in srgb, var(--c-risk-critical) 18%, transparent)";
const FAILED = "color-mix(in srgb, var(--c-risk-medium) 22%, transparent)";

export function ConfusionTable({ confusion }: { confusion: EvalMetrics["confusion"] }) {
  return (
    <table className="num w-full text-sm">
      <caption className="sr-only">Cases by what they should have got and what the system chose</caption>
      <thead>
        <tr>
          <th scope="col" className="px-2 py-1 text-left text-[11px] font-normal text-muted">Should have been ↓ / It chose →</th>
          {DECISIONS.map((d) => (
            <th key={d} scope="col" className="px-3 py-1 text-xs font-medium" style={{ color: DISPOSITION_COLOR[d] }}>{DISPOSITION_LABEL[d]}</th>
          ))}
          <th scope="col" className="px-3 py-1 text-xs font-medium text-risk-medium">Failed</th>
        </tr>
      </thead>
      <tbody>
        {DECISIONS.map((expected) => (
          <tr key={expected}>
            <th scope="row" className="px-2 py-1 text-left text-xs font-medium" style={{ color: DISPOSITION_COLOR[expected] }}>{DISPOSITION_LABEL[expected]}</th>
            {DECISIONS.map((chosen) => {
              const n = confusion[expected]?.[chosen] ?? 0;
              return <Cell key={chosen} n={n} fill={chosen === expected ? GOOD : BAD} />;
            })}
            <Cell n={confusion[expected]?.error ?? 0} fill={FAILED} />
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Cell({ n, fill }: { n: number; fill: string }) {
  return (
    <td className="h-12 border border-line text-center text-base" style={{ background: n ? fill : undefined, color: n ? undefined : "var(--c-text-muted)" }}>
      {n}
    </td>
  );
}
