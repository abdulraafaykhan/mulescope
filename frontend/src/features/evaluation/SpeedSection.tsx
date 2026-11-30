/**
 * Speed: how long a case took, how many tokens it used and how often an agent
 * step fell back to its built-in template. Per-call detail (cost, limits,
 * errors) stays on the Observability page, which this page links to.
 */
import { Link } from "react-router";
import { Panel } from "../../components/ui/primitives";
import { StatTile } from "../../components/ui/StatTile";
import { int, ms, pct } from "../../lib/format";
import { RunNotReady } from "./RunNotReady";
import { SectionHeader } from "./SectionHeader";
import type { SectionProps } from "./sectionTypes";

export function SpeedSection({ run, results }: SectionProps) {
  const m = run.metrics;
  const fallbackMode = run.mode === "fallback";
  return (
    <>
      <SectionHeader title="Speed" blurb="How long cases took and how much of the AI was used." />
      {!m ? (
        <RunNotReady scored={results.length} />
      ) : (
        <>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            <StatTile label="Typical case" value={ms(m.latency_ms_p50)} hint="half the cases were faster" />
            <StatTile label="Slow cases" value={ms(m.latency_ms_p95)} hint="95 in 100 cases were faster" />
            <StatTile label="Tokens per case" value={int(Math.round(m.tokens_per_case))} hint={`${int(m.tokens_total)} in the whole run`} />
            <StatTile
              label="Steps on a template"
              value={pct(m.fallback_rate)}
              hint={fallbackMode ? "expected: the AI is off in fallback mode" : "steps where the AI failed"}
            />
          </div>
          <Panel bodyClass="p-3 text-sm text-secondary">
            {fallbackMode
              ? "This run used fallback mode, so every agent step used its built-in template and no AI tokens were spent. Run `uv run evals --mode live` to measure the real AI."
              : "A step runs on its template when the AI model fails or times out. A few is normal; many means the AI provider was struggling."}
          </Panel>
          <Panel bodyClass="p-3 text-sm text-secondary">
            Per-call cost, rate limits and errors are on <Link to="/observability" className="text-accent hover:underline">Observability</Link>. Each case opens its own AI calls from the Cases page.
          </Panel>
        </>
      )}
    </>
  );
}
