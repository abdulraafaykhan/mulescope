/**
 * "Every sentence we tested": the full calibration set, one row per sentence, with the right
 * answer, each judge's verdict and, when a row is opened, the evidence and all five scores. It is
 * loaded only when asked for, because it is the biggest payload on the page.
 */
import { ChevronRight } from "lucide-react";
import { useState } from "react";
import { Chip } from "../../components/ui/chips";
import { Button, Empty, ErrorState, Panel, SkeletonRows } from "../../components/ui/primitives";
import { pct } from "../../lib/format";
import { useJudgeSentences } from "../../lib/queries";
import type { JudgeSentence, JudgeSummary } from "../../types/api";
import { SentenceBody } from "./JudgeSentences";
import { ZoneChip } from "./JudgeVerdict";
import { KIND_META, KIND_ORDER, filterSentences, labelOf, rightAnswer, type KindFilter } from "./judgeRows";

function Filters({ kind, onKind, onlyWrong, onOnlyWrong, shown, total }: { kind: KindFilter; onKind: (k: KindFilter) => void; onlyWrong: boolean; onOnlyWrong: (v: boolean) => void; shown: number; total: number }) {
  return (
    <div className="flex flex-wrap items-center gap-4 border-b border-line/60 px-3 py-2 text-sm text-secondary">
      <label className="flex items-center gap-2">
        Kind
        <select value={kind} onChange={(e) => onKind(e.target.value as KindFilter)} className="h-8 rounded-md border border-line bg-elevated px-2 text-sm text-primary">
          <option value="all">All kinds</option>
          {KIND_ORDER.map((k) => (
            <option key={k} value={k}>{KIND_META[k].label}</option>
          ))}
        </select>
      </label>
      <label className="flex items-center gap-2">
        <input type="checkbox" checked={onlyWrong} onChange={(e) => onOnlyWrong(e.target.checked)} />
        Only where a judge was wrong
      </label>
      <span className="num ml-auto text-xs text-muted">{shown} of {total}</span>
    </div>
  );
}

function Row({ sentence, summaries }: { sentence: JudgeSentence; summaries: JudgeSummary[] }) {
  return (
    <li>
      <details className="group">
        <summary className="flex cursor-pointer list-none flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 text-sm hover:bg-elevated/40">
          <ChevronRight size={14} aria-hidden className="shrink-0 text-muted transition-transform group-open:rotate-90" />
          <Chip color="var(--c-accent)">{KIND_META[sentence.kind].label}</Chip>
          <span className="min-w-0 flex-1 basis-64 truncate text-primary">{sentence.claim}</span>
          <span className="text-xs text-muted">{rightAnswer(sentence)}</span>
          {Object.entries(sentence.verdicts).map(([provider, v]) => (
            <span key={provider} className="flex items-center gap-1.5 text-xs text-secondary">
              {labelOf(provider, summaries)}
              <ZoneChip zone={v.zone} />
              <span className="num text-muted">{pct(v.p_supports)}</span>
            </span>
          ))}
        </summary>
        <div className="border-t border-line/60 px-3 py-3">
          <SentenceBody sentence={sentence} summaries={summaries} />
        </div>
      </details>
    </li>
  );
}

function Rows({ rows, summaries }: { rows: JudgeSentence[]; summaries: JudgeSummary[] }) {
  const [kind, setKind] = useState<KindFilter>("all");
  const [onlyWrong, setOnlyWrong] = useState(false);
  const shown = filterSentences(rows, kind, onlyWrong);
  return (
    <>
      <Filters kind={kind} onKind={setKind} onlyWrong={onlyWrong} onOnlyWrong={setOnlyWrong} shown={shown.length} total={rows.length} />
      {shown.length === 0 ? (
        <Empty>No sentence matches this filter.</Empty>
      ) : (
        <ul className="divide-y divide-line/60">
          {shown.map((s) => (
            <Row key={s.item} sentence={s} summaries={summaries} />
          ))}
        </ul>
      )}
    </>
  );
}

export function JudgeAllSentences({ summaries }: { summaries: JudgeSummary[] }) {
  const [open, setOpen] = useState(false);
  const q = useJudgeSentences(open);
  const total = Object.values(summaries[0]?.per_kind ?? {}).reduce((n, k) => n + k.items, 0);
  return (
    <Panel title="Every sentence we tested" actions={!open && <Button size="sm" onClick={() => setOpen(true)}>Show all {total} sentences</Button>}>
      <p className="px-3 py-2 text-xs text-muted">
        The full test set, the same for both judges. Open a row to see the evidence the judge was given and all five of its scores.
      </p>
      {open && q.isLoading && <SkeletonRows rows={5} />}
      {open && q.isError && <ErrorState error={q.error} />}
      {q.data && q.data.rows.length === 0 && <Empty>{q.data.note ?? "No sentences were saved."}</Empty>}
      {q.data && q.data.rows.length > 0 && <Rows rows={q.data.rows} summaries={summaries} />}
    </Panel>
  );
}
