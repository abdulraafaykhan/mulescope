/**
 * Headline tiles of the observability page: estimated cost (with what the
 * cache saved), tokens, requests and attempts, latency, and the four rates
 * (provider errors, template fallbacks, retries, cache hits). A rate whose
 * denominator is zero shows a dash, not 0%.
 */
import type { ObservabilityTotals } from "../../types/api";
import { int, ms, pct, usd } from "../../lib/format";
import { StatTile } from "../../components/ui/StatTile";

/** Red above `bad`, amber above zero, green at zero. */
function rateTone(rate: number | null, bad: number): string | undefined {
  if (rate == null) return undefined;
  if (rate >= bad) return "var(--c-risk-critical)";
  return rate > 0 ? "var(--c-risk-medium)" : "var(--c-risk-low)";
}

const ERROR_BAD = 0.1;
const FALLBACK_BAD = 0.05;

export function SummaryTiles({ t }: { t: ObservabilityTotals }) {
  return (
    <div className="grid grid-cols-2 gap-2 md:grid-cols-4 2xl:grid-cols-8">
      <StatTile label="Estimated cost" value={usd(t.cost_usd)} hint={t.saved_cost_usd ? `cache saved ${usd(t.saved_cost_usd)}` : "at Groq list price"} />
      <StatTile label="Tokens in / out" value={`${int(t.tokens_in)} / ${int(t.tokens_out)}`} hint={t.saved_tokens_in + t.saved_tokens_out ? `${int(t.saved_tokens_in + t.saved_tokens_out)} served from cache` : undefined} />
      <StatTile label="Requests" value={int(t.requests)} hint={`${int(t.attempts)} attempts · ${int(t.cache_hits)} cache hits`} />
      <StatTile label="Latency avg / p95" value={`${ms(t.avg_latency_ms)}`} hint={`p95 ${ms(t.p95_latency_ms)}`} />
      <StatTile label="Error rate" value={pct(t.error_rate, 1)} hint={`${int(t.errors)} of ${int(t.provider_attempts)} provider calls`} tone={rateTone(t.error_rate, ERROR_BAD)} />
      <StatTile label="Fallback rate" value={pct(t.fallback_rate, 1)} hint={`${int(t.failed_requests)} of ${int(t.requests)} requests used the template`} tone={rateTone(t.fallback_rate, FALLBACK_BAD)} />
      <StatTile label="Retry rate" value={pct(t.retry_rate, 1)} hint="requests needing more than one attempt" />
      <StatTile label="Cache hit rate" value={pct(t.cache_hit_rate, 1)} hint={`${int(t.cache_hits)} of ${int(t.requests)} requests`} />
    </div>
  );
}
