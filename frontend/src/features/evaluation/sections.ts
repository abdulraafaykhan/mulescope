/**
 * The sections of the Evaluation page, in menu order. Adding a section means
 * adding one entry here and one component; the menu and routing follow.
 */
import type { ComponentType } from "react";
import { Gauge, ListChecks, type LucideIcon } from "lucide-react";
import { DecisionsSection } from "./DecisionsSection";
import { OverviewSection } from "./OverviewSection";
import type { SectionProps } from "./sectionTypes";

export interface EvalSection {
  /** URL segment: /evaluation/<id>. */
  id: string;
  label: string;
  icon: LucideIcon;
  Component: ComponentType<SectionProps>;
}

export const DEFAULT_SECTION_ID = "overview";

export const SECTIONS: EvalSection[] = [
  { id: DEFAULT_SECTION_ID, label: "Overview", icon: Gauge, Component: OverviewSection },
  { id: "decisions", label: "Decisions", icon: ListChecks, Component: DecisionsSection },
];
