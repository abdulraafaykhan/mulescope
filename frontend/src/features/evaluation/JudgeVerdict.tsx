/**
 * One judge's verdict on one sentence, shown inside a sentence card: the zone (written out, so
 * colour is never the only signal), the five numbers the judge gave, whether the verdict was
 * right, and the "why" line. The "why" line is written by our own code from those numbers; the
 * judge itself only returns probabilities, and the page says so.
 */
import { CheckCircle2, XCircle } from "lucide-react";
import { Chip } from "../../components/ui/chips";
import { pct } from "../../lib/format";
import type { JudgeScores, JudgeZone } from "../../types/api";
import { SCORE_FIELDS, ZONE_META } from "./judgeRows";

export function ZoneChip({ zone }: { zone: JudgeZone }) {
  const meta = ZONE_META[zone];
  return <Chip color={meta.color}>{meta.label}</Chip>;
}

/** The five numbers a judge gave, each with what it answers. Nothing is shown when it gave none. */
export function ScoreRow({ scores }: { scores: JudgeScores }) {
  if (scores.p_supports === null) return null;
  return (
    <dl className="mt-2 grid grid-cols-3 gap-x-3 gap-y-1.5 sm:grid-cols-5">
      {SCORE_FIELDS.map(({ key, label, hint }) => (
        <div key={key} title={hint}>
          <dt className="text-[11px] text-muted">{label}</dt>
          <dd className="num text-sm text-primary">{pct(scores[key])}</dd>
        </div>
      ))}
    </dl>
  );
}

interface VerdictProps {
  label: string;
  zone: JudgeZone;
  scores: JudgeScores;
  /** Whether the verdict was right; null on a real sentence, where nobody knows the answer. */
  right?: boolean | null;
  why: string | null;
  /** Said instead of a why line when there is none to show. */
  noWhy: string;
}

export function VerdictBox({ label, zone, scores, right = null, why, noWhy }: VerdictProps) {
  return (
    <div className="min-w-0 rounded-md border border-line bg-elevated/40 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-sm font-medium text-primary">{label}</span>
        <ZoneChip zone={zone} />
        {right !== null && (
          <span className="flex items-center gap-1 text-xs text-secondary">
            {right ? <CheckCircle2 size={13} aria-hidden /> : <XCircle size={13} aria-hidden />}
            {right ? "Right" : "Wrong"}
          </span>
        )}
      </div>
      <ScoreRow scores={scores} />
      <p className="mt-2 text-xs leading-relaxed text-secondary">{why ?? noWhy}</p>
    </div>
  );
}
