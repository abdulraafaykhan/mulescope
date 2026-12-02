/**
 * The sections of the Evaluation page, in menu order. Adding a section means
 * adding one entry here and one component; the menu and routing follow.
 */
import type { ComponentType } from "react";
import { FileCheck, Gauge, ListChecks, Scale, SearchCheck, Table2, Timer, type LucideIcon } from "lucide-react";
import type { EvalMetrics } from "../../types/api";
import { CasesSection } from "./CasesSection";
import { CitationsSection } from "./CitationsSection";
import { DecisionsSection } from "./DecisionsSection";
import { EvidenceSection } from "./EvidenceSection";
import { JudgeSection } from "./JudgeSection";
import { OverviewSection } from "./OverviewSection";
import type { SectionProps } from "./parts";
import { SpeedSection } from "./SpeedSection";

export interface EvalSection {
  /** URL segment: /evaluation/<id>. */
  id: string;
  label: string;
  icon: LucideIcon;
  Component: ComponentType<SectionProps>;
  /** Shown in the menu only when the run has the numbers this section needs. Always shown when absent. */
  ready?: (metrics: EvalMetrics | null) => boolean;
}

export const DEFAULT_SECTION_ID = "overview";

export const SECTIONS: EvalSection[] = [
  { id: DEFAULT_SECTION_ID, label: "Overview", icon: Gauge, Component: OverviewSection },
  { id: "decisions", label: "Decisions", icon: ListChecks, Component: DecisionsSection },
  { id: "evidence", label: "Evidence", icon: SearchCheck, Component: EvidenceSection, ready: (m) => m?.evidence_recall !== undefined },
  { id: "citations", label: "Citations", icon: FileCheck, Component: CitationsSection, ready: (m) => m?.claim_support_rate !== undefined },
  { id: "cases", label: "Cases", icon: Table2, Component: CasesSection },
  { id: "speed", label: "Speed", icon: Timer, Component: SpeedSection },
  { id: "judge", label: "AI judge", icon: Scale, Component: JudgeSection },
];

/**
 * Sections to list in the menu. While the run is still loading only the
 * always-available ones show, so the menu does not flash. The open section is
 * always listed, so you never sit on a page the menu does not know about.
 */
export function visibleSections(metrics: EvalMetrics | null | undefined, activeId: string): EvalSection[] {
  return SECTIONS.filter((s) => s.id === activeId || !s.ready || (metrics !== undefined && s.ready(metrics)));
}
