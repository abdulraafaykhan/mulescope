/**
 * Score breakdown: one bar per fired risk signal (positive) and mitigator
 * (negative), from the `signal` evidence written by score_and_policy, plus
 * typology chips. Clicking a bar highlights its evidence item. Also holds the
 * evidence ledger of the current run, filterable by kind and source; click an
 * item to highlight it everywhere it is cited.
 */
import { useMemo, useState } from "react";
import type { Evidence } from "../../types/api";
import { Empty, Panel, Skeleton, SkeletonRows } from "../../components/ui/primitives";
import { Chip } from "../../components/ui/chips";
import { humanize } from "../../lib/format";
import { SEVERITY_COLOR, scoreColor } from "../../lib/meta";
import { useEvidenceCtx } from "./EvidenceContext";

const MAX_POINTS = 20;

export function ScoreBreakdown({ evidence, score, typologies, loading }: { evidence: Evidence[]; score: number | null; typologies: string[]; loading: boolean }) {
  const { highlighted, jumpTo } = useEvidenceCtx();
  const signals = evidence
    .filter((e) => e.kind === "signal")
    .map((e) => ({ id: e.id, name: String(e.data.name ?? e.key), kind: String(e.data.kind ?? "risk"), points: Number(e.data.points ?? 0) }))
    .sort((a, b) => (a.kind === b.kind ? b.points - a.points : a.kind === "risk" ? -1 : 1));
  const risk = signals.filter((s) => s.kind === "risk").reduce((t, s) => t + s.points, 0);
  const mit = signals.filter((s) => s.kind !== "risk").reduce((t, s) => t + s.points, 0);
  return (
    <Panel title="Score breakdown" actions={<span className="num text-sm font-semibold" style={{ color: scoreColor(score) }}>{score == null ? "—" : `${score.toFixed(0)} / 100`}</span>}>
      <div className="p-3">
        {loading && <Skeleton className="h-24 w-full" />}
        {!loading && signals.length === 0 && <p className="text-sm text-muted">Start an investigation to score this case.</p>}
        {signals.length > 0 && (
          <>
            <div className="mb-2 flex justify-between text-xs text-muted">
              <span>Risk <span className="num text-risk-critical">+{risk.toFixed(0)}</span></span>
              <span>Mitigators <span className="num text-risk-low">−{mit.toFixed(0)}</span></span>
            </div>
            <ul className="space-y-1">
              {signals.map((s) => {
                const isRisk = s.kind === "risk";
                const color = isRisk ? "var(--c-risk-critical)" : "var(--c-risk-low)";
                const width = `${Math.min(100, (s.points / MAX_POINTS) * 100) / 2}%`;
                return (
                  <li key={s.id}>
                    <button type="button" onClick={() => jumpTo(s.id)} className={`grid w-full grid-cols-[1fr_40px] items-center gap-2 rounded px-1 py-0.5 text-left text-xs hover:bg-elevated ${highlighted === s.id ? "bg-elevated" : ""}`} title={`${s.id}: ${humanize(s.name)}`}>
                      <span>
                        <span className="block truncate text-secondary">{humanize(s.name)}</span>
                        <span className="relative mt-0.5 block h-1.5 rounded bg-elevated">
                          <span className="absolute top-0 left-1/2 h-full w-px bg-line" aria-hidden />
                          <span className="absolute top-0 h-full rounded" style={{ background: color, width, left: isRisk ? "50%" : undefined, right: isRisk ? undefined : "50%" }} />
                        </span>
                      </span>
                      <span className="num text-right" style={{ color }}>{isRisk ? "+" : "−"}{s.points.toFixed(0)}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </>
        )}
        {typologies.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1 border-t border-line pt-3">
            {typologies.map((t) => (
              <Chip key={t} color="var(--c-role-receiver)">{humanize(t)}</Chip>
            ))}
          </div>
        )}
      </div>
    </Panel>
  );
}

export function EvidenceList({ evidence, loading, hasRun }: { evidence: Evidence[]; loading: boolean; hasRun: boolean }) {
  const { highlighted, highlight } = useEvidenceCtx();
  const [kind, setKind] = useState("");
  const [source, setSource] = useState("");
  const kinds = useMemo(() => [...new Set(evidence.map((e) => e.kind))].sort(), [evidence]);
  const sources = useMemo(() => [...new Set(evidence.map((e) => e.source))].sort(), [evidence]);
  const rows = evidence.filter((e) => (!kind || e.kind === kind) && (!source || e.source === source));
  const select = "h-7 min-w-0 flex-1 rounded-md border border-line bg-elevated px-1 text-xs text-primary";
  return (
    <Panel title={`Evidence (${evidence.length})`} className="flex min-h-[240px] flex-1 flex-col" bodyClass="flex min-h-0 flex-1 flex-col">
      <div className="flex gap-2 border-b border-line p-2">
        <select aria-label="Filter by kind" value={kind} onChange={(e) => setKind(e.target.value)} className={select}>
          <option value="">All kinds</option>
          {kinds.map((k) => <option key={k} value={k}>{k}</option>)}
        </select>
        <select aria-label="Filter by source" value={source} onChange={(e) => setSource(e.target.value)} className={select}>
          <option value="">All sources</option>
          {sources.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto">
        {loading && <SkeletonRows rows={6} />}
        {!loading && !hasRun && <Empty>No run yet. Evidence appears as the agents work.</Empty>}
        {!loading && hasRun && rows.length === 0 && <Empty>No evidence for these filters yet.</Empty>}
        <ul>
          {rows.map((e) => (
            <li key={e.id} id={`evd-${e.id}`}>
              <button
                type="button"
                onClick={() => highlight(highlighted === e.id ? null : e.id)}
                className={`block w-full border-b border-line/60 px-3 py-2 text-left transition hover:bg-elevated ${highlighted === e.id ? "bg-accent/10 ring-1 ring-accent ring-inset" : ""}`}
              >
                <span className="mb-0.5 flex items-center justify-between text-[11px]">
                  <span className="num text-accent">{e.id}</span>
                  <span className="flex items-center gap-1 text-muted">
                    <span className="h-1.5 w-1.5 rounded-full" style={{ background: SEVERITY_COLOR[e.severity] }} aria-hidden />
                    {e.severity} · {e.kind}
                  </span>
                </span>
                <span className="block text-xs leading-snug text-secondary">{e.statement}</span>
                {e.cites.length > 0 && <span className="num mt-0.5 block text-[11px] text-muted">cites {e.cites.join(", ")}</span>}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </Panel>
  );
}
