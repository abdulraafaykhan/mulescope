/**
 * Judge: an optional AI second opinion on whether a report sentence is backed by the evidence it
 * cites. The page first shows how the judges were tested on sentences we damaged on purpose
 * (so we know how far to trust them), then how they compare, then what they said about the real
 * reports of the selected run. The judge only measures; it never decides a disposition. Reads
 * saved files, so opening the page spends no AI quota.
 */
import { Empty, ErrorState, Panel, SkeletonRows } from "../../components/ui/primitives";
import { useJudgeCalibration } from "../../lib/queries";
import type { JudgeCalibration } from "../../types/api";
import { JudgeAllSentences } from "./JudgeAllSentences";
import { JudgeCompare } from "./JudgeCompare";
import { JudgeIntro } from "./JudgeIntro";
import { JudgeQuestions } from "./JudgeQuestions";
import { JudgeRealRun } from "./JudgeRealRun";
import { JudgeResults } from "./JudgeResults";
import { SentenceList } from "./JudgeSentences";
import { SectionHeader, type SectionProps } from "./parts";

function Body({ data }: { data: JudgeCalibration }) {
  const c = data.comparison;
  return (
    <>
      <JudgeIntro data={data} />
      <JudgeQuestions questions={data.questions} />
      <h2 className="text-base font-semibold">Results per judge</h2>
      <JudgeResults data={data} />
      <h2 className="text-base font-semibold">Which did better</h2>
      <JudgeCompare data={data} />
      {c && (
        <>
          <h2 className="text-base font-semibold">Where they differ</h2>
          <SentenceList
            title="One judge was right, the other wrong"
            blurb="Each card shows the sentence, what we did to it, the evidence and the right answer, then each judge's verdict and why."
            sentences={c.differ}
            summaries={data.providers}
            emptyText="On every sentence both judges were right or both were wrong."
          />
          <SentenceList
            title="Both judges were wrong"
            blurb="Worth reading: either the judges share a blind spot or our clean sentence is weaker than it looks."
            sentences={c.both_wrong}
            summaries={data.providers}
            emptyText="There is no sentence both judges got wrong."
          />
          <SentenceList
            title="An example of each kind"
            blurb="One sentence of each kind, to show what the damage looks like and how the judges answered."
            sentences={c.examples}
            summaries={data.providers}
            emptyText="No examples."
          />
        </>
      )}
      <JudgeAllSentences summaries={data.providers} />
    </>
  );
}

export function JudgeSection({ run }: SectionProps) {
  const q = useJudgeCalibration();
  return (
    <>
      <SectionHeader title="AI judge" blurb="An optional second opinion on whether a sentence is backed by its evidence. It measures; it never decides." />
      {q.isLoading && <SkeletonRows rows={6} />}
      {q.isError && <ErrorState error={q.error} />}
      {q.data && q.data.providers.length === 0 && (
        <Panel>
          <Empty>
            No judge has been tested yet. In a terminal, run <code className="num">uv run judge-calibrate --judge typesafe --run {run.id}</code>
          </Empty>
        </Panel>
      )}
      {q.data && q.data.providers.length > 0 && <Body data={q.data} />}
      <JudgeRealRun runId={run.id} />
    </>
  );
}
