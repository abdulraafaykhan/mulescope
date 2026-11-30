/**
 * Left-hand menu of the Evaluation page: one row per section. The selected run
 * stays in the URL (`?run=`), so moving between sections keeps the same run.
 */
import { NavLink } from "react-router";
import type { EvalSection } from "./sections";

function rowClass({ isActive }: { isActive: boolean }) {
  return `flex h-9 items-center gap-2.5 rounded-md px-3 text-sm ${isActive ? "bg-elevated font-medium text-primary" : "text-secondary hover:bg-elevated/60 hover:text-primary"}`;
}

export function SideMenu({ sections, search }: { sections: EvalSection[]; search: string }) {
  return (
    <aside className="no-print flex w-56 shrink-0 flex-col border-r border-line bg-panel">
      <div className="px-4 pt-4 pb-3">
        <h2 className="text-xs font-semibold tracking-wide text-muted uppercase">Evaluation</h2>
        <p className="mt-0.5 text-xs text-muted">Practice test on planted cases</p>
      </div>
      <nav aria-label="Evaluation sections" className="flex flex-col gap-0.5 px-2">
        {sections.map(({ id, label, icon: Icon }) => (
          <NavLink key={id} to={{ pathname: `/evaluation/${id}`, search }} className={rowClass}>
            <Icon size={15} aria-hidden /> {label}
          </NavLink>
        ))}
      </nav>
      <p className="mt-auto p-4 text-[11px] text-muted">
        Start a test from a terminal:
        <code className="num mt-1 block text-secondary">uv run evals --mode fallback</code>
      </p>
    </aside>
  );
}
