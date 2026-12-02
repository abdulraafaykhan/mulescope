/**
 * Calibration sentences shown as cards: the sentence, what we did to it, the evidence it was
 * given, the right answer and each judge's verdict with its "why". Used for the examples of each
 * kind and for the sentences where the judges differ.
 */
import { Link } from "react-router";
import { Chip } from "../../components/ui/chips";
import { Empty, Panel } from "../../components/ui/primitives";
import type { JudgeSentence, JudgeSummary } from "../../types/api";
import { VerdictBox } from "./JudgeVerdict";
import { KIND_META, RULE_LABEL, labelOf, rightAnswer } from "./judgeRows";

/** A collapsible list of evidence texts, closed by default so a card stays short. */
export function EvidenceList({ title, items }: { title: string; items: string[] }) {
  return (
    <details className="text-xs text-secondary">
      <summary className="cursor-pointer text-muted hover:text-primary">{title} ({items.length})</summary>
      <ul className="mt-1.5 list-disc space-y-1 pl-5">
        {items.map((text, i) => (
          <li key={i} className="break-words">{text}</li>
        ))}
      </ul>
    </details>
  );
}

const NO_WHY = "No explanation was saved for this sentence.";

/** Everything about one calibration sentence: what we did to it, its evidence, the right answer and each verdict. */
export function SentenceBody({ sentence, summaries }: { sentence: JudgeSentence; summaries: JudgeSummary[] }) {
  const changed = sentence.original_claim !== sentence.claim;
  const swapped = sentence.evidence.join("\n") !== sentence.original_evidence.join("\n");
  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Chip color="var(--c-accent)">{KIND_META[sentence.kind].label}</Chip>
        <Link to={`/cases/${sentence.case}`} className="num text-accent hover:underline">{sentence.case}</Link>
        <span className="font-medium text-primary">{rightAnswer(sentence)}</span>
        <span className="text-muted">{RULE_LABEL[sentence.rule_based]}</span>
      </div>
      <p className="text-sm text-primary">“{sentence.claim}”</p>
      <p className="text-xs text-secondary">What we did: {sentence.what_we_did}</p>
      {changed && <p className="text-xs text-muted">Original sentence: “{sentence.original_claim}”</p>}
      <div className="space-y-1">
        <EvidenceList title="Evidence the judge was given" items={sentence.evidence} />
        {swapped && <EvidenceList title="Evidence this sentence really had" items={sentence.original_evidence} />}
      </div>
      <div className="grid gap-2 md:grid-cols-2">
        {Object.entries(sentence.verdicts).map(([provider, v]) => (
          <VerdictBox key={provider} label={labelOf(provider, summaries)} zone={v.zone} scores={v} right={v.right} why={v.why} noWhy={NO_WHY} />
        ))}
      </div>
    </div>
  );
}

function SentenceCard({ sentence, summaries }: { sentence: JudgeSentence; summaries: JudgeSummary[] }) {
  return (
    <li className="px-3 py-3">
      <SentenceBody sentence={sentence} summaries={summaries} />
    </li>
  );
}

export function SentenceList({ title, blurb, sentences, summaries, emptyText }: { title: string; blurb: string; sentences: JudgeSentence[]; summaries: JudgeSummary[]; emptyText: string }) {
  return (
    <Panel title={`${title} (${sentences.length})`}>
      <p className="px-3 pt-2 text-xs text-muted">{blurb}</p>
      {sentences.length === 0 ? (
        <Empty>{emptyText}</Empty>
      ) : (
        <ul className="divide-y divide-line/60">
          {sentences.map((s) => (
            <SentenceCard key={s.item} sentence={s} summaries={summaries} />
          ))}
        </ul>
      )}
    </Panel>
  );
}
