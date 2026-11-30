/**
 * A headline number with its pass mark. The status is written out ("On
 * target" / "Off target"), so colour is never the only signal.
 */
import type { ReactNode } from "react";
import { StatTile } from "../../components/ui/StatTile";
import { STATUS_META, type TargetStatus } from "./numbers";

export function TargetTile({ label, value, hint, status, target }: { label: string; value: ReactNode; hint?: ReactNode; status: TargetStatus; target?: string }) {
  const meta = STATUS_META[status];
  const footer = (
    <span className="flex items-center gap-1.5" style={{ color: meta.color }}>
      <span aria-hidden className="inline-block h-1.5 w-1.5 rounded-full" style={{ background: meta.color }} />
      {meta.label}
      {status !== "none" && target ? ` (${target})` : ""}
    </span>
  );
  return <StatTile label={label} value={value} hint={hint} footer={footer} tone={status === "none" ? undefined : meta.color} />;
}
