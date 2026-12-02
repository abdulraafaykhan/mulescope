/**
 * "How we tested it": why a judge is tested before it is read, what the damaged sentences are,
 * what the three verdicts mean, and the honest limit of a judge that only returns numbers.
 */
import { Panel } from "../../components/ui/primitives";
import { int, pct } from "../../lib/format";
import type { JudgeCalibration } from "../../types/api";
import { KIND_META, KIND_ORDER } from "./judgeRows";

export function JudgeIntro({ data }: { data: JudgeCalibration }) {
  const first = data.providers[0];
  const same = new Set(data.providers.map((p) => p.fingerprint)).size === 1;
  return (
    <Panel title="How we tested it" bodyClass="space-y-3 p-3 text-sm text-secondary">
      <p>
        A judge is only worth reading once we know how often it is right. So we took real report sentences from run <span className="num">{first.source_run}</span> and
        damaged some of them on purpose. We know the right answer for every one, and the judge never sees it.
      </p>
      <ul className="space-y-1.5">
        {KIND_ORDER.map((kind) => (
          <li key={kind}>
            <span className="font-medium text-primary">{KIND_META[kind].label}</span>
            <span className="num text-muted"> · {int(first.per_kind[kind]?.items)} sentences</span>
            <span>: {KIND_META[kind].blurb}</span>
          </li>
        ))}
      </ul>
      <p>
        Each judge answers with probabilities. If the chance the evidence supports the sentence is high, the sentence is <b className="font-medium text-primary">backed</b>.
        If it is low, it is <b className="font-medium text-primary">not backed</b>. Anything in between goes to <b className="font-medium text-primary">review</b>.
        “Flagged” means not backed or review. We trust a judge when it flags at least {pct(data.targets.catch_rate_min)} of the damaged sentences and at most{" "}
        {pct(data.targets.false_alarm_max)} of the clean ones.
      </p>
      <p>
        The judge returns numbers, not reasons. The “why” lines on this page are written by our own code from those numbers and from what we did to the sentence. They
        explain the verdict. They are not the judge’s own words.
      </p>
      <p className="text-xs text-muted">
        {same ? "Every judge was marked on exactly the same sentences" : "These judges were not marked on the same sentences"} (set <span className="num">{first.fingerprint}</span>
        {same ? "" : " and others"}). The judge only measures. It never decides a disposition.
      </p>
    </Panel>
  );
}
