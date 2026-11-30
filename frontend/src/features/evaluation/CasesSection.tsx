/**
 * Cases: every test case in the run, one row each. Search by case id or
 * scenario, or show only the cases with a problem, and click a row to see why.
 */
import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import type { EvalResult } from "../../types/api";
import { Panel } from "../../components/ui/primitives";
import { CaseDrawer } from "./CaseDrawer";
import { filterCases, problemsOf, sortCases } from "./caseRows";
import { CasesTable } from "./CasesTable";
import { SectionHeader } from "./SectionHeader";
import type { SectionProps } from "./sectionTypes";

export function CasesSection({ results }: SectionProps) {
  const [search, setSearch] = useState("");
  const [onlyProblems, setOnlyProblems] = useState(false);
  const [open, setOpen] = useState<EvalResult | null>(null);
  const sorted = useMemo(() => sortCases(results), [results]);
  const shown = useMemo(() => filterCases(sorted, search, onlyProblems), [sorted, search, onlyProblems]);
  const withProblems = useMemo(() => sorted.filter((r) => problemsOf(r).length > 0).length, [sorted]);

  return (
    <>
      <SectionHeader title="Cases" blurb="Every test case in this run. Click one to see what happened." />
      <div className="flex flex-wrap items-center gap-4">
        <label className="flex h-8 items-center gap-2 rounded-md border border-line bg-elevated px-2 text-sm text-secondary">
          <Search size={14} aria-hidden />
          <span className="sr-only">Search cases</span>
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Case or scenario"
            className="w-48 bg-transparent text-primary outline-none placeholder:text-muted"
          />
        </label>
        <label className="flex items-center gap-2 text-sm text-secondary">
          <input type="checkbox" checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} />
          Only cases with a problem ({withProblems})
        </label>
        <span className="num ml-auto text-xs text-muted">Showing {shown.length} of {sorted.length}</span>
      </div>
      <Panel bodyClass="overflow-x-auto"><CasesTable cases={shown} onOpen={setOpen} /></Panel>
      <CaseDrawer result={open} onClose={() => setOpen(null)} />
    </>
  );
}
