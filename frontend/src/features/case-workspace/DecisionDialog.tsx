/**
 * Dialogs for the decisions that need input: Edit (report text, in a large
 * editor with live preview), Override (new disposition + required reason) and
 * Reject (required reason). The API enforces the same rules; the UI just
 * makes them obvious. Also holds the report editor used by the Edit decision:
 * one tab per editable field (case summary, STR narrative, customer letter,
 * whichever the report has), the text on the left and a live preview on the
 * right, rendered exactly like the Report tab. It warns when a citation the
 * draft had is no longer in the text.
 */
import { useState } from "react";
import { AlertTriangle } from "lucide-react";
import type { DecisionRequest, Disposition, Report } from "../../types/api";
import { Dialog } from "../../components/ui/overlays";
import { Button } from "../../components/ui/primitives";
import { DISPOSITION_LABEL } from "../../lib/format";
import { Markdown } from "./Markdown";

export type DialogKind = "edit" | "override" | "reject";
type EditableField = "summary_md" | "str_narrative_md" | "customer_query_md";
type ReportEdits = Partial<Record<EditableField, string>>;

const TITLE: Record<DialogKind, string> = { edit: "Edit report and approve", override: "Override the policy", reject: "Reject the recommendation" };
const DISPOSITIONS: Disposition[] = ["close", "escalate", "str_draft"];
const fieldClass = "w-full rounded-md border border-line bg-elevated p-2 text-sm text-primary placeholder:text-muted";
const LABEL: Record<EditableField, string> = { summary_md: "Case summary", str_narrative_md: "STR narrative", customer_query_md: "Customer letter" };
const EVD = /EVD-\d{6}/g;

/** The fields this report has, with their current text. */
function editableFields(report: Report): ReportEdits {
  const out: ReportEdits = { summary_md: report.summary_md };
  if (report.str_narrative_md != null) out.str_narrative_md = report.str_narrative_md;
  if (report.customer_query_md != null) out.customer_query_md = report.customer_query_md;
  return out;
}

function droppedCitations(original: string, edited: string): string[] {
  const kept = new Set(edited.match(EVD) ?? []);
  return [...new Set(original.match(EVD) ?? [])].filter((id) => !kept.has(id));
}

function ReportEditor({ report, values, onChange }: { report: Report; values: ReportEdits; onChange: (field: EditableField, text: string) => void }) {
  const fields = Object.keys(values) as EditableField[];
  const [active, setActive] = useState<EditableField>("summary_md");
  const text = values[active] ?? "";
  const dropped = droppedCitations(report[active] ?? "", text);
  const panel = "min-h-0 rounded-md border border-line bg-elevated";
  return (
    <div className="flex h-full flex-col gap-3">
      <div className="flex shrink-0 flex-wrap items-center gap-2" role="tablist" aria-label="Report field">
        {fields.map((f) => (
          <button key={f} type="button" role="tab" aria-selected={active === f} onClick={() => setActive(f)} className={`rounded-md border px-3 py-1 text-sm ${active === f ? "border-accent text-primary" : "border-line text-secondary hover:text-primary"}`}>
            {LABEL[f]}
          </button>
        ))}
        <span className="ml-auto text-xs text-muted">Keep the EVD- citations: every claim must cite its evidence.</span>
      </div>
      {dropped.length > 0 && (
        <div role="status" className="flex shrink-0 items-center gap-2 rounded-md border border-risk-medium/40 bg-risk-medium/10 px-3 py-1.5 text-xs text-risk-medium">
          <AlertTriangle size={13} aria-hidden /> {dropped.length} citation(s) removed from this field: <span className="num">{dropped.join(", ")}</span>
        </div>
      )}
      <div className="grid min-h-0 flex-1 grid-cols-2 gap-3">
        <label className="flex min-h-0 flex-col text-xs text-secondary">
          <span className="mb-1">{LABEL[active]} (Markdown)</span>
          <textarea value={text} onChange={(e) => onChange(active, e.target.value)} spellCheck className={`${panel} num flex-1 resize-none p-3 text-xs leading-relaxed text-primary`} />
        </label>
        <div className="flex min-h-0 flex-col text-xs text-secondary">
          <span className="mb-1">Preview</span>
          <div className={`${panel} flex-1 overflow-y-auto p-4`}>
            {active === "customer_query_md" ? <div className="text-sm leading-relaxed whitespace-pre-wrap text-secondary">{text}</div> : <Markdown text={text} />}
          </div>
        </div>
      </div>
    </div>
  );
}

export function DecisionDialog({ kind, report, policyDisposition, pending, onClose, onSubmit }: { kind: DialogKind; report: Report | null; policyDisposition: Disposition | null; pending: boolean; onClose: () => void; onSubmit: (body: DecisionRequest) => void }) {
  const [reason, setReason] = useState("");
  const [edits, setEdits] = useState<ReportEdits>(() => (report ? editableFields(report) : {}));
  const [disp, setDisp] = useState<Disposition>(DISPOSITIONS.find((d) => d !== policyDisposition) ?? "escalate");
  const needsReason = kind !== "edit";
  const valid = !needsReason || reason.trim().length > 0;
  const submit = () => {
    if (kind === "edit") {
      const body: Record<string, string> = {};
      for (const [field, text] of Object.entries(edits)) if (text !== undefined) body[field] = text;
      onSubmit({ decision: "edit", edits: body });
    } else if (kind === "override") {
      onSubmit({ decision: "override", override_disposition: disp, reason });
    } else {
      onSubmit({ decision: "reject", reason });
    }
  };
  return (
    <Dialog
      open
      onClose={onClose}
      title={TITLE[kind]}
      size={kind === "edit" ? "xl" : "md"}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button variant={kind === "reject" ? "danger" : "primary"} disabled={!valid || pending} onClick={submit}>
            {kind === "edit" ? "Save and approve" : kind === "override" ? "Override" : "Reject"}
          </Button>
        </>
      }
    >
      {kind === "edit" && report && (
        <ReportEditor report={report} values={edits} onChange={(field, text) => setEdits((e) => ({ ...e, [field]: text }))} />
      )}
      {kind === "override" && (
        <div className="space-y-3">
          <p className="text-sm text-secondary">
            The policy recommends <strong className="text-primary">{policyDisposition ? DISPOSITION_LABEL[policyDisposition] : "—"}</strong>. Only an analyst can override it, and the reason is written to the decision record and the audit log.
          </p>
          <fieldset className="flex gap-2">
            <legend className="mb-1 text-xs text-secondary">New disposition</legend>
            {DISPOSITIONS.map((d) => (
              <label key={d} className={`flex cursor-pointer items-center gap-1.5 rounded-md border px-3 py-1.5 text-sm ${disp === d ? "border-accent text-primary" : "border-line text-secondary"}`}>
                <input type="radio" name="disp" value={d} checked={disp === d} onChange={() => setDisp(d)} className="accent-[var(--c-accent)]" />
                {DISPOSITION_LABEL[d]}
              </label>
            ))}
          </fieldset>
        </div>
      )}
      {needsReason && (
        <label className="mt-3 block text-xs text-secondary">
          Reason (required)
          <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={3} className={`${fieldClass} mt-1`} placeholder="Why are you deviating from the recommendation?" />
        </label>
      )}
    </Dialog>
  );
}
