/**
 * "Real reports": what the judges said about the actual sentences of the selected eval run. Here
 * nobody knows the right answer, so there is no right or wrong. The page shows how often each
 * judge flagged, where they agree with the rule-based check, and the sentences worth reading:
 * the ones both flagged, and the ones where one backed and the other did not.
 */
import { Link } from "react-router";
import { Empty, ErrorState, Panel, SkeletonRows } from "../../components/ui/primitives";
import { int, ms, pct } from "../../lib/format";
import { useJudgeRun } from "../../lib/queries";
import type { JudgeRunReport, JudgeRunSentence, JudgeRunSummary } from "../../types/api";
import { ReadingList } from "./JudgeCompare";
import { EvidenceList } from "./JudgeSentences";
import { VerdictBox } from "./JudgeVerdict";
import { RULE_LABEL, labelOf } from "./judgeRows";

const BACKED_NOTE = "It backed this sentence, so there is nothing to explain.";

function SummaryTable({ providers }: { providers: JudgeRunSummary[] }) {
  const rows: { label: string; cell: (s: JudgeRunSummary) => string }[] = [
    { label: "Sentences judged", cell: (s) => `${int(s.answered)} of ${int(s.sentences)}` },
    { label: "Backed", cell: (s) => int(s.zones.backed ?? 0) },
    { label: "Sent to review", cell: (s) => int(s.zones.review ?? 0) },
    { label: "Not backed", cell: (s) => int(s.zones.not_backed ?? 0) },
    { label: "Agreed with the rule-based check", cell: (s) => `${pct(s.agreement_rate)} of ${int(s.both_checked)}` },
    { label: "Typical answer", cell: (s) => ms(s.speed.latency_ms_p50) },
    { label: "Tokens per answer", cell: (s) => int(s.speed.tokens_in_per_call) },
  ];
  return (
    <Panel title="Each judge on this run" bodyClass="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-secondary">
            <th scope="col" className="px-3 py-2 font-medium">Measure</th>
            {providers.map((p) => (
              <th key={p.provider} scope="col" className="px-3 py-2 font-medium">{p.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.label} className="border-t border-line/60 text-secondary">
              <th scope="row" className="px-3 py-2 text-left font-normal">{r.label}</th>
              {providers.map((p) => (
                <td key={p.provider} className="num px-3 py-2 text-primary">{r.cell(p)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}

function SentenceRow({ sentence, providers }: { sentence: JudgeRunSentence; providers: JudgeRunSummary[] }) {
  return (
    <li className="space-y-2 px-3 py-3">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <Link to={`/cases/${sentence.case}`} className="num text-accent hover:underline">{sentence.case}</Link>
        <span className="text-muted">{RULE_LABEL[sentence.rule_based]}{sentence.rule_reason ? ` (${sentence.rule_reason})` : ""}</span>
      </div>
      <p className="text-sm text-primary">“{sentence.sentence}”</p>
      <EvidenceList title="Evidence the judge was given" items={sentence.evidence} />
      <div className="grid gap-2 md:grid-cols-2">
        {Object.entries(sentence.verdicts).map(([provider, v]) => (
          <VerdictBox key={provider} label={labelOf(provider, providers)} zone={v.zone} support={v.p_supports} why={v.why} noWhy={BACKED_NOTE} />
        ))}
      </div>
    </li>
  );
}

function Sentences({ title, blurb, rows, providers }: { title: string; blurb: string; rows: JudgeRunSentence[]; providers: JudgeRunSummary[] }) {
  return (
    <Panel title={`${title} (${rows.length})`}>
      <p className="px-3 pt-2 text-xs text-muted">{blurb}</p>
      {rows.length === 0 ? (
        <Empty>None.</Empty>
      ) : (
        <ul className="divide-y divide-line/60">
          {rows.map((s) => (
            <SentenceRow key={`${s.case}:${s.sentence}`} sentence={s} providers={providers} />
          ))}
        </ul>
      )}
    </Panel>
  );
}

function Report({ report }: { report: JudgeRunReport }) {
  const c = report.comparison;
  return (
    <>
      <SummaryTable providers={report.providers} />
      {!c && <Panel bodyClass="p-3 text-sm text-muted">{report.note}</Panel>}
      {c && (
        <>
          <Panel title="Measure by measure"><ReadingList readings={c.readings} summaries={report.providers} /></Panel>
          <Sentences
            title="Flagged by both judges"
            blurb="The strongest signals. Both judges doubted these sentences, even if one only wanted a review. Read the evidence before trusting either."
            rows={c.both_flagged}
            providers={report.providers}
          />
          <Sentences
            title="Where they split"
            blurb="One judge backed the sentence and the other did not. Nobody knows the right answer here, so use the evidence and the why lines to decide."
            rows={c.differ}
            providers={report.providers}
          />
        </>
      )}
    </>
  );
}

export function JudgeRealRun({ runId }: { runId: string }) {
  const q = useJudgeRun(runId);
  return (
    <>
      <div>
        <h2 className="text-base font-semibold">Real reports from {runId}</h2>
        <p className="text-sm text-muted">The same judges on the sentences the writer actually produced. Here there is no known right answer, so we compare what they said.</p>
      </div>
      {q.isLoading && <SkeletonRows rows={4} />}
      {q.isError && <ErrorState error={q.error} />}
      {q.data && q.data.providers.length === 0 && (
        <Panel>
          <Empty>
            This run has not been judged. In a terminal, run <code className="num">uv run judge-run --run {runId} --judge typesafe --judge codiv</code>
          </Empty>
        </Panel>
      )}
      {q.data && q.data.providers.length > 0 && <Report report={q.data} />}
    </>
  );
}
