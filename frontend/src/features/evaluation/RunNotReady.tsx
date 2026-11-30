/**
 * Shown instead of numbers while a run is still going: the totals are written
 * when the run ends, so until then only the number of scored cases is known.
 */
import { Loader2 } from "lucide-react";
import { Panel } from "../../components/ui/primitives";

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
