/**
 * "Which did better": one reading per measure (generated from the numbers, never hand-written)
 * and the head-to-head table of who was right on each shared sentence. There is no overall
 * winner on purpose: the judges are better at different things.
 */
import { Chip } from "../../components/ui/chips";
import { Panel } from "../../components/ui/primitives";
import type { JudgeCalibration, JudgeReading, JudgeSummary } from "../../types/api";
import { headToHeadRows, labelOf, leaderText } from "./judgeRows";

type Comparison = NonNullable<JudgeCalibration["comparison"]>;

/** One measure with who did better on it. Shared with the real-run comparison. */
export function ReadingList({ readings, summaries }: { readings: JudgeReading[]; summaries: { provider: string; label: string }[] }) {
  return (
    <ul className="divide-y divide-line/60">
      {readings.map((r) => (
        <li key={r.measure} className="space-y-1 px-3 py-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-medium text-primary">{r.title}</span>
            <Chip color={r.leader === null ? "var(--c-text-muted)" : "var(--c-risk-low)"}>{leaderText(r, summaries)}</Chip>
          </div>
          <p className="text-sm text-secondary">{r.text}</p>
        </li>
      ))}
    </ul>
  );
}

function HeadToHead({ comparison, summaries }: { comparison: Comparison; summaries: JudgeSummary[] }) {
  const [first, second] = comparison.names.map((n) => labelOf(n, summaries));
  const rows = headToHeadRows(comparison.head_to_head.by_kind, comparison.head_to_head.total);
  return (
    <Panel title="Head to head, sentence by sentence" bodyClass="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-secondary">
            <th scope="col" className="px-3 py-2 font-medium">Kind</th>
            <th scope="col" className="px-3 py-2 font-medium">Both right</th>
            <th scope="col" className="px-3 py-2 font-medium">Only {first} right</th>
            <th scope="col" className="px-3 py-2 font-medium">Only {second} right</th>
            <th scope="col" className="px-3 py-2 font-medium">Both wrong</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} className={`border-t border-line/60 ${r.key === "total" ? "font-medium text-primary" : "text-secondary"}`}>
              <th scope="row" className="px-3 py-2 text-left font-normal">{r.label}</th>
              <td className="num px-3 py-2">{r.both_right}</td>
              <td className="num px-3 py-2">{r.only_first}</td>
              <td className="num px-3 py-2">{r.only_second}</td>
              <td className="num px-3 py-2">{r.both_wrong}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="border-t border-line/60 px-3 py-2 text-xs text-muted">
        “Right” means it flagged a damaged sentence or backed a clean one. A clean sentence sent to review counts as wrong here, because a person would have to open it.
      </p>
    </Panel>
  );
}

export function JudgeCompare({ data }: { data: JudgeCalibration }) {
  const { comparison } = data;
  if (!comparison) return <Panel bodyClass="p-3 text-sm text-muted">{data.note ?? "There is nothing to compare yet."}</Panel>;
  return (
    <>
      <Panel title="Measure by measure">
        <ReadingList readings={comparison.readings} summaries={data.providers} />
        <p className="border-t border-line/60 px-3 py-2 text-xs text-muted">
          We do not name one overall winner. Which judge to prefer depends on what matters more: fewer false alarms, speed, or the size of the free quota.
        </p>
      </Panel>
      <HeadToHead comparison={comparison} summaries={data.providers} />
    </>
  );
}
