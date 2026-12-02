/**
 * "Results per judge": one card of headline numbers for each judge (each against its pass
 * mark) and a table of how often each flagged every kind of sentence. For damaged kinds a flag
 * is good; for clean sentences a flag is a false alarm, and the table says so.
 */
import { Panel, StatTile } from "../../components/ui/primitives";
import { int, ms, pct } from "../../lib/format";
import type { JudgeCalibration, JudgeKindTally, JudgeSummary } from "../../types/api";
import { atLeast, atMost } from "./numbers";
import { TargetTile } from "./parts";
import { kindRows } from "./judgeRows";

function JudgeCard({ s, targets }: { s: JudgeSummary; targets: JudgeCalibration["targets"] }) {
  return (
    <Panel title={s.label} actions={<span className="num text-xs text-muted">{s.model}</span>} bodyClass="grid gap-3 p-3 sm:grid-cols-2">
      <TargetTile
        label="Damaged sentences caught"
        value={pct(s.damaged.flag_rate, 1)}
        hint={`${s.damaged.flagged} of ${s.damaged.answered} flagged`}
        status={atLeast(s.damaged.flag_rate, targets.catch_rate_min)}
        target={`at least ${pct(targets.catch_rate_min)}`}
      />
      <TargetTile
        label="Clean sentences flagged"
        value={pct(s.clean.flag_rate, 1)}
        hint={`${s.clean.flagged} of ${s.clean.answered}, a false alarm each`}
        status={atMost(s.clean.flag_rate, targets.false_alarm_max)}
        target={`at most ${pct(targets.false_alarm_max)}`}
      />
      <TargetTile
        label="Clean rejected outright"
        value={pct(s.clean.rejected_rate, 1)}
        hint={`${s.clean.rejected_outright} of ${s.clean.answered} marked not backed`}
        status={atMost(s.clean.rejected_rate, targets.false_alarm_max)}
        target={`at most ${pct(targets.false_alarm_max)}`}
      />
      <StatTile label="Typical answer" value={ms(s.speed.latency_ms_p50)} hint={`${int(s.speed.tokens_in_per_call)} tokens per answer`} />
    </Panel>
  );
}

function tallyCell(tally: JudgeKindTally | undefined, clean: boolean) {
  if (!tally) return <span className="text-muted">none</span>;
  return (
    <>
      <span className="num text-primary">{tally.flagged} of {tally.answered}</span>
      <span className="text-xs text-muted"> {clean ? "false alarms" : "caught"}</span>
      {tally.review > 0 && <div className="text-[11px] text-muted">{tally.review} sent to review</div>}
    </>
  );
}

function KindTable({ summaries }: { summaries: JudgeSummary[] }) {
  return (
    <Panel title="By kind of sentence" bodyClass="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-secondary">
            <th scope="col" className="px-3 py-2 font-medium">Kind</th>
            {summaries.map((s) => (
              <th key={s.provider} scope="col" className="px-3 py-2 font-medium">{s.label}</th>
            ))}
            <th scope="col" className="px-3 py-2 font-medium">Rule-based check caught</th>
          </tr>
        </thead>
        <tbody>
          {kindRows(summaries).map((row) => (
            <tr key={row.kind} className="border-t border-line/60 align-top">
              <th scope="row" className="px-3 py-2 text-left font-normal text-primary">{row.label}</th>
              {row.tallies.map((tally, i) => (
                <td key={summaries[i].provider} className="px-3 py-2">{tallyCell(tally, row.kind === "clean")}</td>
              ))}
              <td className="num px-3 py-2 text-secondary">{row.kind === "clean" ? "not applicable" : pct(row.ruleCatch)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}

export function JudgeResults({ data }: { data: JudgeCalibration }) {
  return (
    <>
      <div className="grid gap-3 xl:grid-cols-2">
        {data.providers.map((s) => (
          <JudgeCard key={s.provider} s={s} targets={data.targets} />
        ))}
      </div>
      <KindTable summaries={data.providers} />
    </>
  );
}
