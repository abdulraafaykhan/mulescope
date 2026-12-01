/**
 * Small pieces shared by the Evaluation sections: the props every section
 * receives (the selected run and its results), the section title, the
 * "run still going" notice, and a headline number with its pass mark.
 */
import type { ReactNode } from "react";
import { Loader2 } from "lucide-react";
import type { EvalResult, EvalRun, EvalTargets } from "../../types/api";
import { Panel, StatTile } from "../../components/ui/primitives";
import { STATUS_META, type TargetStatus } from "./numbers";

/** What every Evaluation section receives: the selected run and its results. */
export interface SectionProps {
  run: EvalRun;
  results: EvalResult[];
  targets: EvalTargets | undefined;
}

/** Title of an Evaluation section with a one-line plain-English explanation. */
export function SectionHeader({ title, blurb }: { title: string; blurb: string }) {
  return (
    <div>
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="text-sm text-muted">{blurb}</p>
    </div>
  );
}

/**
 * Shown instead of numbers while a run is still going: the totals are written
 * when the run ends, so until then only the number of scored cases is known.
 */
export function RunNotReady({ scored }: { scored: number }) {
  return (
    <Panel bodyClass="flex items-start gap-3 p-4 text-sm text-secondary">
      <Loader2 size={16} className="mt-0.5 shrink-0 animate-spin text-accent" aria-hidden />
      <p>
        {scored === 0 ? "No cases have been scored yet." : `${scored} case${scored === 1 ? " has" : "s have"} been scored so far.`}{" "}
        The numbers appear when the run finishes. This page refreshes by itself.
      </p>
    </Panel>
  );
}

/**
 * A headline number with its pass mark. The status is written out ("On
 * target" / "Off target"), so colour is never the only signal.
 */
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
