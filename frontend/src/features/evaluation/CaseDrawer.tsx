/**
 * Side panel with everything the evaluation found about one case: the result,
 * the planted warning signs it found or missed, the report sentences that were
 * not backed, and links to the case and to its AI calls.
 */
import { Link } from "react-router";
import type { ReactNode } from "react";
import type { EvalResult } from "../../types/api";
import { Chip, DispositionChip } from "../../components/ui/chips";
import { Drawer } from "../../components/ui/overlays";
import { Fact } from "../../components/ui/primitives";
import { int, ms, pct } from "../../lib/format";
import { signName } from "./numbers";

const DRAWER_WIDTH = 560;

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="border-b border-line px-4 py-3">
      <h3 className="mb-2 text-xs font-semibold tracking-wide text-secondary uppercase">{title}</h3>
      {children}
    </section>
  );
}

function SignChips({ keys, color, empty }: { keys: string[]; color: string; empty: string }) {
  if (keys.length === 0) return <p className="text-sm text-muted">{empty}</p>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {keys.map((key) => <Chip key={key} color={color} title={key}>{signName(key)}</Chip>)}
    </div>
  );
}

function Details({ r }: { r: EvalResult }) {
  const stepsOnTemplate = `${r.fallback_nodes} of ${r.agent_nodes ?? "?"}`;
  return (
    <>
      {r.error && (
        <Block title="Why it failed"><p role="alert" className="text-sm text-risk-critical">{r.error}</p></Block>
      )}
      <Block title="Result">
        <Fact label="Should be"><DispositionChip value={r.expected} /></Fact>
        <Fact label="It chose"><DispositionChip value={r.predicted} /></Fact>
        <Fact label="Risk score" mono>{r.score ?? "—"}</Fact>
        <Fact label="Time taken" mono>{ms(r.latency_ms)}</Fact>
        <Fact label="Tokens used" mono>{int(r.tokens)}</Fact>
        <Fact label="AI steps that used a template" mono>{stepsOnTemplate}</Fact>
        <Fact label="Evidence ids cited" mono>{r.citations}{r.invalid_citations ? ` (${r.invalid_citations} do not exist)` : ""}</Fact>
        <Fact label="Sentences that carry a citation" mono>{pct(r.claim_coverage, 1)}</Fact>
      </Block>
      <Block title="Planted warning signs">
        <p className="mb-1 text-xs text-muted">Found</p>
        <SignChips keys={r.evidence_found ?? []} color="var(--c-risk-low)" empty="None found." />
        <p className="mt-3 mb-1 text-xs text-muted">Missed</p>
        <SignChips keys={r.evidence_missing ?? []} color="var(--c-risk-high)" empty="Nothing missed." />
        <p className="mt-3 mb-1 text-xs text-muted">Also fired but not planted (not counted)</p>
        <SignChips keys={r.evidence_extra ?? []} color="var(--c-text-muted)" empty="None." />
      </Block>
      <Block title="Report sentences not backed by their evidence">
        {(r.claims_unsupported_examples ?? []).length === 0 ? (
          <p className="text-sm text-muted">None.</p>
        ) : (
          <ul className="space-y-3">
            {(r.claims_unsupported_examples ?? []).map((e, i) => (
              <li key={i} className="text-sm">
                <p className="text-primary">{e.sentence}</p>
                <p className="mt-0.5 text-risk-high">{e.reason}</p>
              </li>
            ))}
          </ul>
        )}
      </Block>
      <Block title="Open">
        <div className="flex flex-col gap-1.5 text-sm">
          <Link to={`/cases/${r.case_id}`} className="text-accent hover:underline">The case itself</Link>
          {r.case_run_id && <Link to={`/observability?run=${r.case_run_id}`} className="text-accent hover:underline">This run's AI calls, cost and speed (Observability)</Link>}
        </div>
      </Block>
    </>
  );
}

export function CaseDrawer({ result, onClose }: { result: EvalResult | null; onClose: () => void }) {
  return (
    <Drawer open={result !== null} onClose={onClose} width={DRAWER_WIDTH} title={result ? <span className="num">{result.case_id} <span className="text-sm font-normal text-muted">{result.scenario_type}</span></span> : ""}>
      {result && <Details r={result} />}
    </Drawer>
  );
}
