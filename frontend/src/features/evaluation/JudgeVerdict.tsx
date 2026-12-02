/**
 * One judge's verdict on one sentence, shown inside a sentence card: the zone (written out, so
 * colour is never the only signal), how strongly it thought the evidence backs the sentence,
 * whether that was right, and the "why" line. The "why" line is written by our own code from the
 * judge's numbers; the judge itself only returns probabilities, and the card says so.
 */
import { CheckCircle2, XCircle } from "lucide-react";
import { Chip } from "../../components/ui/chips";
import { pct } from "../../lib/format";
import type { JudgeZone } from "../../types/api";
import { ZONE_META } from "./judgeRows";

export function ZoneChip({ zone }: { zone: JudgeZone }) {
  const meta = ZONE_META[zone];
  return <Chip color={meta.color}>{meta.label}</Chip>;
}

interface VerdictProps {
  label: string;
  zone: JudgeZone;
  /** P(the evidence supports the sentence); null when the judge's file holds no record. */
  support: number | null;
  /** Whether the verdict was right; null on a real sentence, where nobody knows the answer. */
  right?: boolean | null;
  why: string | null;
  /** Said instead of a why line when there is none to show. */
  noWhy: string;
}

export function VerdictBox({ label, zone, support, right = null, why, noWhy }: VerdictProps) {
  return (
    <div className="min-w-0 rounded-md border border-line bg-elevated/40 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium text-primary">{label}</span>
        <ZoneChip zone={zone} />
        {support !== null && <span className="num text-xs text-muted">support {pct(support)}</span>}
        {right !== null && (
          <span className="flex items-center gap-1 text-xs text-secondary">
            {right ? <CheckCircle2 size={13} aria-hidden /> : <XCircle size={13} aria-hidden />}
            {right ? "Right" : "Wrong"}
          </span>
        )}
      </div>
      <p className="mt-2 text-xs leading-relaxed text-secondary">{why ?? noWhy}</p>
    </div>
  );
}
