/**
 * "The questions we asked": the exact two questions every judge answers about every sentence,
 * read from the same definition the request is built from, so this panel cannot drift from what
 * was sent. Also says what the judge is given and what it is never given.
 */
import { Panel } from "../../components/ui/primitives";
import type { JudgeQuestion } from "../../types/api";

const ANSWER_KIND: Record<JudgeQuestion["type"], string> = {
  choice: "Pick one answer. The service returns a chance for each.",
  noul: "Yes or no. The service returns the chance of yes.",
};

const USED_FOR: Record<string, string> = {
  relation: "The chance of “supports” decides the verdict. The other two chances explain a doubt.",
  same_subject: "Tells a real contradiction from evidence about something else. It is shown in the why line, and it never changes the verdict.",
};

function Question({ q, number }: { q: JudgeQuestion; number: number }) {
  return (
    <li className="space-y-1.5">
      <p className="text-primary">
        <span className="num text-muted">{number}. </span>“{q.instructions}”
      </p>
      <p className="text-xs text-muted">{ANSWER_KIND[q.type]} {USED_FOR[q.key]}</p>
      {q.options.length > 0 && (
        <ul className="space-y-1 border-l border-line pl-3">
          {q.options.map((o) => (
            <li key={o.key}>
              <span className="num text-primary">{o.key}</span>: {o.meaning}
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

export function JudgeQuestions({ questions }: { questions: JudgeQuestion[] }) {
  return (
    <Panel title="The questions we asked" bodyClass="space-y-3 p-3 text-sm text-secondary">
      <p>Both judges got these two questions, word for word, for every sentence. There are no other criteria. We did not write a scoring rubric of our own.</p>
      <ol className="space-y-3">
        {questions.map((q, i) => (
          <Question key={q.key} q={q} number={i + 1} />
        ))}
      </ol>
      <p className="text-xs text-muted">
        With the questions, each judge is given the sentence and the text of the evidence it cites, without the evidence ids. It is never told our label, what we did to the sentence, or what the rule-based check said.
        How the judges reach their numbers inside the service is not visible to us.
      </p>
    </Panel>
  );
}
