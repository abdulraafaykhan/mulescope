/** Picks which eval run the sections show, and says whether it is still going. */
import { CheckCircle2, Loader2 } from "lucide-react";
import type { EvalRun } from "../../types/api";
import { Chip } from "../../components/ui/chips";
import { istDateTime } from "../../lib/format";

function StatusChip({ run }: { run: EvalRun }) {
  return run.status === "running" ? (
    <Chip color="var(--c-risk-medium)" icon={<Loader2 size={12} className="animate-spin" aria-hidden />}>In progress</Chip>
  ) : (
    <Chip color="var(--c-risk-low)" icon={<CheckCircle2 size={12} aria-hidden />}>Complete</Chip>
  );
}

export function RunPicker({ runs, value, onChange }: { runs: EvalRun[]; value: string | null; onChange: (id: string) => void }) {
  const selected = runs.find((r) => r.id === value);
  return (
    <div className="flex flex-wrap items-center gap-3">
      <label className="flex items-center gap-2 text-sm text-secondary">
        Test run
        <select
          value={value ?? ""}
          onChange={(e) => onChange(e.target.value)}
          className="h-8 rounded-md border border-line bg-elevated px-2 text-sm text-primary"
        >
          {runs.map((r) => (
            <option key={r.id} value={r.id}>{`${r.id} · ${r.mode} · ${istDateTime(r.started_at)}`}</option>
          ))}
        </select>
      </label>
      {selected && <StatusChip run={selected} />}
    </div>
  );
}
