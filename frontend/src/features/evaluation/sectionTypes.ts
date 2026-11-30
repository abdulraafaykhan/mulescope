/** What every Evaluation section receives: the selected run and its results. */
import type { EvalResult, EvalRun, EvalTargets } from "../../types/api";

export interface SectionProps {
  run: EvalRun;
  results: EvalResult[];
  targets: EvalTargets | undefined;
}
