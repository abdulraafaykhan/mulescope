/**
 * One headline number with a small label, an optional hint line and an
 * optional footer line (used for "on target" notes). Shared by the
 * Observability and Evaluation pages so both look the same.
 */
import type { ReactNode } from "react";

export function StatTile({ label, value, hint, footer, tone }: { label: string; value: ReactNode; hint?: ReactNode; footer?: ReactNode; tone?: string }) {
  return (
    <div className="min-w-0 rounded-[8px] border border-line bg-panel px-3 py-2.5">
      <div className="truncate text-[11px] text-muted uppercase">{label}</div>
      <div className="num mt-0.5 truncate text-xl font-semibold" style={{ color: tone }}>{value}</div>
      {hint && <div className="num truncate text-[11px] text-muted">{hint}</div>}
      {footer && <div className="mt-1 text-[11px]">{footer}</div>}
    </div>
  );
}
