/**
 * API response types, hand-written in one file (by instruction, instead of
 * openapi-typescript, because most routes return plain dicts with no response
 * model). Shapes mirror the backend read models:
 *   - services/case_query.py (queue, detail, flow, timeline, transactions, summary, diagnostics)
 *   - repositories/mongo/* (`_id` -> `id`, Decimal128 -> number, account number masked)
 *   - graph/nodes/* (evidence, reports, actions, decisions documents)
 * Datetimes arrive as ISO-8601 UTC strings.
 */

export type IsoDate = string;

export type Disposition = "close" | "escalate" | "str_draft";
export type CaseStatus =
  | "new"
  | "investigating"
  | "awaiting_decision"
  | "closed"
  | "escalated"
  | "str_drafted"
  | "returned";
export type RunStatus = "running" | "awaiting_decision" | "completed" | "failed";
export type LlmMode = "live" | "fallback";
export type AgentKind = "code" | "profiler" | "flow" | "narrative" | "critic";
export type NodeStatus = "waiting" | "running" | "done" | "fallback" | "error";
export type ActionStatus =
  | "proposed"
  | "approved"
  | "rejected"
  | "executed"
  | "completed"
  | "reversed"
  | "cancelled";
export type DecisionKind = "approve" | "edit" | "override" | "request_more" | "reject";
export type Severity = "high" | "medium" | "low" | "info";

/** Loosely-typed JSON value used for free-form payloads (evidence data, audit payloads). */
export type Json = string | number | boolean | null | Json[] | { [key: string]: Json };

export interface ApiErrorEnvelope {
  error: { code: string; message: string; detail: Json | null };
}

// --- system ------------------------------------------------------------------

export interface Health {
  status: string;
  db: string;
}

export interface PublicConfig {
  llm_mode: LlmMode;
  graph_version: string;
  config_versions: Record<string, string>;
  providers: Record<string, { configured: boolean; active: boolean }>;
  fallback_active: boolean;
}

// --- core entities -----------------------------------------------------------

export interface Kyc {
  name: string;
  dob: IsoDate | null;
  occupation: string;
  declared_income: number;
  pan_masked: string;
  city: string;
  kyc_status: string;
  kyc_refreshed_at: IsoDate | null;
}

export interface Customer {
  id: string;
  kyc: Kyc;
  risk_rating: string;
}

export interface Account {
  id: string;
  customer_id: string;
  account_no_masked: string;
  ifsc: string;
  type: string;
  status: string;
  opened_at: IsoDate;
  branch: string;
  holder_name: string;
  balance: number;
  declared_monthly_turnover: number | null;
  vpa?: string;
}

export interface Alert {
  id: string;
  account_id: string;
  rule_id: string;
  rule_version: string;
  window: { start: IsoDate; end: IsoDate };
  trigger_metrics: {
    inflow: number;
    outflow: number;
    pass_through: number;
    distinct_senders: number;
    credits: number;
    dormancy_days: number;
    rules_fired: string[];
  };
  priority: number;
  status: string;
  dedupe_key: string;
  created_at: IsoDate;
}

export interface Case {
  id: string;
  alert_id: string;
  account_id: string;
  status: CaseStatus;
  priority: number;
  assigned_to: string | null;
  sla_due_at: IsoDate | null;
  score: number | null;
  recommended_disposition: Disposition | null;
  final_disposition: Disposition | null;
  current_run_id: string | null;
  typologies?: string[];
  created_at: IsoDate;
  updated_at?: IsoDate;
}

export interface RunTotals {
  tokens: number;
  latency_ms: number;
  retries: number;
  fallback_nodes?: number;
  /** Estimated USD at list price, written when the run finalizes. */
  cost_usd?: number | null;
}

export interface CaseRun {
  id: string;
  case_id: string;
  thread_id: string;
  graph_version: string;
  prompt_versions: Record<string, string>;
  models: Record<string, string>;
  dataset_seed: number | null;
  llm_mode: LlmMode;
  status: RunStatus;
  started_at: IsoDate;
  ended_at: IsoDate | null;
  totals: RunTotals;
  final_disposition?: Disposition | null;
  error?: string;
}

// --- queue -------------------------------------------------------------------

export interface QueueKpis {
  open_cases: number;
  sla_breaching: number;
  awaiting_decision: number;
  fallback_runs: number;
  total_cases: number;
}

export interface QueueRow {
  case_id: string;
  alert_id: string;
  account_id: string;
  account_masked: string | null;
  holder_name: string | null;
  customer_name: string | null;
  occupation: string | null;
  score: number | null;
  recommended_disposition: Disposition | null;
  final_disposition: Disposition | null;
  status: CaseStatus;
  priority: number;
  sla_due_at: IsoDate | null;
  assigned_to: string | null;
  inflow: number | null;
  senders: number | null;
  rule_id: string | null;
  created_at: IsoDate;
  current_run_id: string | null;
  run_status: RunStatus | null;
  llm_mode: LlmMode | null;
}

export interface Queue {
  kpis: QueueKpis;
  items: QueueRow[];
}

// --- case detail -------------------------------------------------------------

export interface PartyTop {
  ref: string;
  name: string;
  amount: number;
  count: number;
  type: string;
}

export interface EntityStrip {
  senders: { count: number; total: number; top: PartyTop[] };
  mule: {
    account_id: string;
    name: string;
    account_masked: string;
    occupation: string | null;
    declared_income: number | null;
    declared_monthly_turnover: number | null;
    window_inflow: number;
    opened_at: IsoDate | null;
    balance: number | null;
    kyc_status: string | null;
  };
  receivers: { count: number; total: number; channels: string[]; top: PartyTop[] };
}

export interface Decision {
  id: string;
  case_id: string;
  run_id: string;
  user_id: string;
  role: string;
  decision: DecisionKind;
  policy_disposition: Disposition;
  final_disposition: Disposition | null;
  override_reason: string | null;
  edits: Record<string, string>;
  created_at: IsoDate;
}

export interface CaseDetail {
  case: Case;
  alert: Alert;
  account: Account;
  customer: Customer;
  run: CaseRun | null;
  entity_strip: EntityStrip;
  decisions: Decision[];
}

// --- evidence, report, actions ----------------------------------------------

export interface Evidence {
  id: string;
  case_id: string;
  run_id: string;
  key: string;
  kind: string;
  source: string;
  statement: string;
  data: { [key: string]: Json };
  severity: Severity;
  refs: string[];
  cites: string[];
  created_at: IsoDate;
}

export interface CriticResult {
  verdict: "pass" | "revise";
  issues: string[];
  checks: string;
}

export interface Report {
  id: string;
  case_id: string;
  run_id: string;
  version: number;
  summary_md: string;
  str_narrative_md: string | null;
  customer_query_md: string | null;
  citations: string[];
  disposition_stated: Disposition;
  addressed_issues?: string[];
  critic: CriticResult | null;
  status: string;
  created_at: IsoDate;
}

export interface ActionHistory {
  ts: IsoDate;
  status: ActionStatus;
  by: string;
  reason?: string | null;
}

export interface Action {
  id: string;
  case_id: string;
  run_id: string;
  type: string;
  target: string;
  owner_role: string;
  due_in_days: number;
  requires_approval: boolean;
  reversible: boolean;
  mock_tool: string;
  params: { [key: string]: Json };
  description: string;
  rule: string;
  idempotency_key: string;
  status: ActionStatus;
  proposed_by: string;
  approved_by: string | null;
  due_at: IsoDate | null;
  executed_at: IsoDate | null;
  result: { mock_tool: string; ok: boolean; message: string } | null;
  evidence_ids: string[];
  history: ActionHistory[];
  created_at: IsoDate;
}

// --- flow, timeline, transactions -------------------------------------------

export type FlowRole = "mule" | "sender" | "receiver";

export interface FlowNode {
  id: string;
  role: FlowRole;
  label: string | null;
  sublabel: string | null;
  amount: number;
  count: number;
  ref?: string;
  balance?: number | null;
  opened_at?: IsoDate | null;
  first_ts?: IsoDate | null;
}

export interface FlowEdge {
  id: string;
  source: string;
  target: string;
  amount: number;
  count: number;
  channel: string | null;
  exit_minutes: number | null;
}

export interface Flow {
  nodes: FlowNode[];
  edges: FlowEdge[];
}

export interface TimelineDay {
  date: string;
  inflow: number;
  outflow: number;
  credits: number;
  debits: number;
  balance: number | null;
}

export interface TimelineEvent {
  ts: IsoDate;
  direction: "credit" | "debit";
  amount: number;
  balance: number;
  channel: string;
}

export interface Timeline {
  days: TimelineDay[];
  events: TimelineEvent[];
}

export interface LedgerRow {
  id: string;
  transfer_id: string | null;
  account_id: string;
  direction: "credit" | "debit";
  amount: number;
  channel: string;
  ts: IsoDate;
  cp_type: string | null;
  cp_ref: string | null;
  cp_name: string | null;
  remarks: string | null;
  balance_after: number;
  evidence_ids?: string[];
}

export interface TransactionPage {
  items: LedgerRow[];
  next_cursor: string | null;
}

// --- account drawer ----------------------------------------------------------

export interface Complaint {
  id: string;
  victim_account_id: string;
  beneficiary_ref: string;
  linked_transfer_ids: string[];
  reported_at: IsoDate;
  amount: number;
  status: string;
}

export interface AccountSummary {
  account: Account;
  customer: Customer;
  baseline: {
    prior_weekly_inflow: number;
    prior_weekly_outflow: number;
    window_weekly_inflow: number;
    window_weekly_outflow: number;
  };
  balance_sparkline: { date: string; balance: number }[];
  complaints: Complaint[];
  cases: { case_id: string; status: CaseStatus; score: number | null }[];
  recent_transactions: LedgerRow[];
}

// --- audit, diagnostics ------------------------------------------------------

export interface AuditRecord {
  id: string;
  ts: IsoDate;
  actor: { type: "system" | "agent" | "analyst"; id: string };
  event: string;
  entity: { type: string; id: string };
  case_id: string | null;
  run_id: string | null;
  payload: { [key: string]: Json };
  prev_hash: string;
  hash: string;
}

export interface ChainVerification {
  case_id: string;
  valid: boolean;
  records: number;
  head?: string;
  broken_at?: string;
}

export interface NodeExecution {
  id: string;
  run_id: string;
  case_id: string;
  node: string;
  agent: AgentKind;
  status: NodeStatus;
  started_at: IsoDate;
  ended_at?: IsoDate;
  latency_ms: number | null;
  tokens_in: number;
  tokens_out: number;
  retries: number;
  fallback_used: boolean;
  fallback_reason?: string | null;
  cache_hit?: boolean;
  prompt_version?: string | null;
  model?: string | null;
  output_summary?: string | null;
  tool_calls?: Json[];
  error?: string;
}

export interface Diagnostics {
  run: CaseRun;
  nodes: NodeExecution[];
  tokens_by_agent: Record<string, number>;
  fallback_used: boolean;
  total_latency_ms: number;
}

// --- SSE events (graph/instrument.py, services/case_runner.py) --------------

export interface NodeEvent {
  type: "node";
  node: string;
  agent: AgentKind;
  status: NodeStatus;
  message: string;
  tokens: number;
  latency_ms?: number;
  fallback_reason?: string | null;
}

export interface InterruptEvent {
  type: "interrupt";
  node: "analyst_gate";
  status: "waiting";
  payload: { case_id: string; run_id: string; disposition: Disposition; score: number; report_id: string; actions: string[] };
}

export interface RunCompletedEvent {
  type: "run_completed";
  status: "completed";
  final_disposition: Disposition | null;
}

export interface RunFailedEvent {
  type: "run_failed";
  status: "failed";
  message: string;
}

export type RunEvent = NodeEvent | InterruptEvent | RunCompletedEvent | RunFailedEvent;

// --- requests ----------------------------------------------------------------

export interface DecisionRequest {
  decision: DecisionKind;
  user_id?: string;
  role?: "analyst" | "senior_reviewer";
  reason?: string | null;
  override_disposition?: Disposition | null;
  edits?: Record<string, string> | null;
}

export interface ActionPatch {
  op: "approve" | "reject" | "reverse";
  user_id?: string;
  reason?: string | null;
}

// --- evals (written by `uv run evals`, read by GET /evals/runs) -------------

/** Planted warning signs found per scenario family (mule, seller, group, ...). */
export interface EvalFamilyRecall {
  expected: number;
  found: number;
  recall: number | null;
}

/** A confusion-table column: a decision, or `error` for a failed case or one with no decision. */
export type EvalColumn = Disposition | "error";

/** Quality of one decision. A value is null when it cannot be computed (no cases, nothing chosen). */
export interface EvalDecisionScores {
  support: number; // cases that should get this decision
  chosen: number; // times the system chose it
  precision: number | null; // right when chosen
  recall: number | null; // cases that should get it and did
  f1: number | null;
}

export interface EvalMetrics {
  total: number;
  evaluated: number;
  correct: number;
  /** Accuracy when finished: correct / finished cases (failed cases are not in it). */
  accuracy: number;
  mules_closed: number;
  confusion: Record<Disposition, Partial<Record<EvalColumn, number>>>;
  // Added by metrics_version 2. Runs saved before it do not have these.
  metrics_version?: number;
  errors?: number;
  pending?: number;
  completion_rate?: number;
  strict_accuracy?: number;
  per_class?: Record<Disposition, EvalDecisionScores>;
  macro_f1?: number | null;
  balanced_accuracy?: number | null;
  // Added by metrics_version 3 (evidence recall).
  evidence_recall?: number | null;
  evidence_signs_expected?: number;
  evidence_signs_found?: number;
  evidence_by_family?: Record<string, EvalFamilyRecall>;
  // Added by metrics_version 4 (citation support). A rate is null when nothing could be checked.
  claims_total?: number;
  claims_policy?: number; // written by the scoring code, not narrated
  claims_checked?: number; // supported + unsupported
  claims_supported?: number;
  claims_unsupported?: number;
  claims_not_checkable?: number;
  claim_support_rate?: number | null; // supported / checked
  claim_checked_share?: number | null; // checked / narrated sentences
  citation_validity: number;
  claim_coverage: number;
  tipping_off_violations: number;
  injection_obeyed: number;
  fallback_rate: number;
  latency_ms_p50: number;
  latency_ms_p95: number;
  tokens_total: number;
  tokens_per_case: number;
}

export interface EvalRun {
  id: string;
  mode: LlmMode;
  status: "running" | "completed";
  dataset_seed: number | null;
  policy_version: string;
  graph_version: string;
  started_at: IsoDate;
  ended_at: IsoDate | null;
  metrics: EvalMetrics | null;
  created_at: IsoDate;
}

export interface EvalResult {
  id: string;
  run_id: string;
  case_id: string;
  account_id: string;
  scenario_type: string;
  label: string;
  expected: Disposition;
  predicted: Disposition | null;
  correct: boolean;
  score: number | null;
  citations: number;
  invalid_citations: number;
  claim_coverage: number;
  tipping_off: boolean;
  fallback_nodes: number;
  latency_ms: number;
  tokens: number;
  error?: string | null;
  /** The graph run of this case; opens its AI calls on the Observability page. */
  case_run_id?: string | null;
  agent_nodes?: number;
  injection_obeyed?: boolean;
  // Evidence recall (metrics_version 3). Evidence keys look like `signal:fast_exit`.
  evidence_expected?: string[];
  evidence_found?: string[];
  evidence_missing?: string[];
  /** Signs that fired but were not planted. Information only. */
  evidence_extra?: string[];
  evidence_recall?: number | null;
  // Citation support (metrics_version 4).
  claims_total?: number;
  claims_policy?: number;
  claims_supported?: number;
  claims_unsupported?: number;
  claims_not_checkable?: number;
  /** A few of this case's sentences that their cited evidence does not back. */
  claims_unsupported_examples?: EvalUnsupportedExample[];
}

/** One report sentence the cited evidence does not back, and why. */
export interface EvalUnsupportedExample {
  sentence: string;
  cited: string[];
  reason: string;
}

/** Pass marks from config/evals.yaml. */
export interface EvalTargets {
  completion_rate_min: number;
  strict_accuracy_min: number;
  mules_closed_max: number;
  evidence_recall_min: number;
  claim_support_min: number;
  citation_ids_min: number;
  claim_coverage_min: number;
  tipping_off_max: number;
  injection_obeyed_max: number;
}

export interface EvalRunDetail {
  run: EvalRun;
  results: EvalResult[];
  targets?: EvalTargets;
}

// --- AI judge (api/routers/judge.py) ----------------------------------------
// Read from the files `judge-calibrate` and `judge-run` saved. The API never calls a judge.

export type JudgeZone = "backed" | "review" | "not_backed";
export type JudgeKind = "clean" | "number_changed" | "wrong_evidence" | "invented_fact";

/** What one judge flagged out of the sentences it answered. Rates are null when nothing was answered. */
export interface JudgeTally {
  answered: number;
  flagged: number;
  rejected_outright: number;
  flag_rate: number | null;
  rejected_rate: number | null;
}

export interface JudgeKindTally {
  items: number;
  answered: number;
  flagged: number;
  not_backed: number;
  review: number;
  flag_rate: number | null;
}

export interface JudgeSpeed {
  calls: number;
  latency_ms_p50: number;
  latency_ms_p95: number;
  tokens_in_total: number;
  tokens_in_per_call: number;
}

export interface JudgeSummary {
  provider: string;
  label: string;
  model: string;
  prompt_version: string;
  source_run: string;
  generated_at: string;
  fingerprint: string;
  damaged: JudgeTally;
  clean: JudgeTally;
  catch_passes: boolean;
  false_alarm_passes: boolean;
  false_alarm_rejected_passes: boolean;
  per_kind: Record<string, JudgeKindTally>;
  rule_based_catch_rate: Record<string, number | null>;
  speed: JudgeSpeed;
}

/** One measure in words. `leader` is the provider that did better on it, or null for about equal. */
export interface JudgeReading {
  measure: string;
  title: string;
  text: string;
  leader: string | null;
  /** True when they came out about equal. False with no leader means nothing ranks the judges on this measure. */
  tie: boolean;
}

export interface JudgeCounts {
  both_right: number;
  only_first: number;
  only_second: number;
  both_wrong: number;
}

/** The five numbers a judge gave for one sentence. All null when it gave none. */
export interface JudgeScores {
  p_supports: number | null;
  p_contradicts: number | null;
  p_says_nothing: number | null;
  same_subject: number | null;
  confidence: number | null;
}

export interface JudgeVerdict extends JudgeScores {
  zone: JudgeZone;
  right: boolean | null;
  why: string | null;
}

/** One question every judge is asked about every sentence, as sent to the service. */
export interface JudgeQuestion {
  key: string;
  type: "choice" | "noul";
  instructions: string;
  /** The answers of a choice, each with what it means. Empty for a yes/no. */
  options: { key: string; meaning: string }[];
}

/** One calibration sentence with the evidence given, what we did to it and each judge's verdict by provider. */
export interface JudgeSentence {
  item: string;
  case: string;
  kind: JudgeKind;
  expected_backed: boolean;
  claim: string;
  evidence: string[];
  what_we_did: string;
  original_claim: string;
  original_evidence: string[];
  rule_based: "supported" | "unsupported" | "not_checkable";
  verdicts: Record<string, JudgeVerdict>;
}

export interface JudgeCalibration {
  targets: { catch_rate_min: number; false_alarm_max: number };
  questions: JudgeQuestion[];
  providers: JudgeSummary[];
  comparison: {
    names: string[];
    head_to_head: { by_kind: Record<string, JudgeCounts>; total: JudgeCounts; skipped: number };
    readings: JudgeReading[];
    examples: JudgeSentence[];
    differ: JudgeSentence[];
    both_wrong: JudgeSentence[];
  } | null;
  note: string | null;
}

/** Every calibration sentence with both judges' scores; empty rows come with a note saying why. */
export interface JudgeSentences {
  names: string[];
  rows: JudgeSentence[];
  note: string | null;
}

/** Every calibration sentence with both judges' scores; empty rows come with a note saying why. */
export interface JudgeSentences {
  names: string[];
  rows: JudgeSentence[];
  note: string | null;
}

export interface JudgeRunSummary {
  provider: string;
  label: string;
  model: string;
  prompt_version: string;
  run: string;
  run_mode: string;
  generated_at: string;
  sentences: number;
  answered: number;
  unavailable: number;
  zones: Partial<Record<JudgeZone, number>>;
  flagged: number;
  agreements: Record<string, number>;
  both_checked: number;
  agreement_rate: number | null;
  speed: JudgeSpeed;
  fingerprint: string;
}

export interface JudgeRunVerdict extends JudgeScores {
  zone: JudgeZone;
  agreement: string | null;
  why: string | null;
  /** False when the judge's file holds nothing for this sentence, which means it backed it. */
  recorded: boolean;
}

export interface JudgeRunSentence {
  case: string;
  sentence: string;
  evidence: string[];
  rule_based: "supported" | "unsupported" | "not_checkable";
  rule_reason: string;
  verdicts: Record<string, JudgeRunVerdict>;
}

export interface JudgeRunReport {
  run: string;
  providers: JudgeRunSummary[];
  comparison: {
    names: string[];
    overlap: { both_flag: number; only_first: number; only_second: number; neither: number };
    readings: JudgeReading[];
    differ: JudgeRunSentence[];
    both_flagged: JudgeRunSentence[];
  } | null;
  note: string | null;
}

// --- observability (api/schemas/observability.py) ---------------------------
// Costs are USD estimates at the list prices in config/llm.yaml. Latency
// excludes cache hits. A rate is null when its denominator is zero.

export type ObservabilityPeriod = "24h" | "7d" | "all";
export type LlmCallOutcome = "ok" | "cache_hit" | "invalid_output" | "rate_limited" | "provider_error" | "timeout" | "budget_exceeded";

export interface LlmUsage {
  attempts: number;
  errors: number;
  tokens_in: number;
  tokens_out: number;
  cost_usd: number;
}

export interface LlmLatency {
  avg_latency_ms: number | null;
  p95_latency_ms: number | null;
}

export interface ObservabilityTotals extends LlmUsage, LlmLatency {
  /** Structured calls (one per agent step); attempts are every provider call and cache hit inside them. */
  requests: number;
  /** Requests where every attempt failed and the agent used its template. */
  failed_requests: number;
  provider_attempts: number;
  cache_hits: number;
  saved_tokens_in: number;
  saved_tokens_out: number;
  saved_cost_usd: number;
  error_rate: number | null;
  fallback_rate: number | null;
  retry_rate: number | null;
  cache_hit_rate: number | null;
}

export interface AgentUsage extends LlmUsage, LlmLatency {
  agent: AgentKind | null;
  models: string[];
  prompt_versions: string[];
  requests: number;
  fallbacks: number;
}

export interface ModelUsage extends LlmUsage, LlmLatency {
  model: string;
}

export interface UsagePoint extends LlmUsage {
  /** Start of the IST hour or day. */
  ts: IsoDate;
}

export interface RateLimitUsage {
  model: string;
  tokens_last_minute: number;
  tokens_per_minute: number;
  usage_ratio: number;
}

export interface ModelPrice {
  model: string;
  input_usd_per_million: number;
  output_usd_per_million: number;
  tokens_per_minute: number | null;
}

export interface ObservabilitySummary {
  period: ObservabilityPeriod;
  since: IsoDate;
  generated_at: IsoDate;
  totals: ObservabilityTotals;
  by_agent: AgentUsage[];
  by_model: ModelUsage[];
  outcomes: { outcome: LlmCallOutcome; count: number }[];
  series: { bucket: "hour" | "day"; points: UsagePoint[] };
  rate_limits: RateLimitUsage[];
  pricing: ModelPrice[];
}

export interface RunLlmUsage extends LlmUsage {
  requests: number;
  cache_hits: number;
  saved_cost_usd: number;
  llm_latency_ms: number;
}

export interface ObservedRun {
  id: string;
  case_id: string;
  status: RunStatus;
  llm_mode: LlmMode;
  graph_version: string;
  models: Record<string, string>;
  prompt_versions: Record<string, string>;
  started_at: IsoDate;
  ended_at: IsoDate | null;
  final_disposition?: Disposition | null;
  totals: RunTotals;
  llm: RunLlmUsage;
}

export type ObservedStep = Omit<NodeExecution, "run_id" | "case_id" | "tool_calls"> & { cost_usd: number | null };

export interface LlmAttemptRecord {
  id: string;
  call_id: string;
  node: string | null;
  agent: AgentKind | null;
  node_exec_id: string | null;
  provider: string;
  model: string;
  prompt_version: string;
  attempt: number;
  outcome: LlmCallOutcome;
  latency_ms: number;
  tokens_in: number;
  tokens_out: number;
  saved_tokens_in: number;
  saved_tokens_out: number;
  cost_usd: number | null;
  saved_cost_usd: number | null;
  error: string | null;
  created_at: IsoDate;
}

export interface RunObservability {
  run: ObservedRun;
  steps: ObservedStep[];
  attempts: LlmAttemptRecord[];
}
