import type { ReactNode } from "react";

/**
 * Step sequence (design system addition `.nx-steps`): the stages of a case in order (Quote,
 * Netback, Outcome). Each step says where it stands: done, now (the one shown), needs attention,
 * or locked until an earlier one is done. A step that is not locked can be opened.
 */
export type StepState = "done" | "now" | "attn" | "locked" | "todo";

export interface StepItem {
  id: string;
  title: ReactNode;
  /** One short line under the title: "quote 14:02", "needs a price", "after the result". */
  detail?: ReactNode;
  state: StepState;
}

export interface StepSequenceProps {
  steps: StepItem[];
  onSelect?: (id: string) => void;
  label: string;
  className?: string;
}

export function stepClass(state: StepState): string {
  return state === "todo" ? "nx-step" : `nx-step nx-step-${state}`;
}

export function StepSequence({ steps, onSelect, label, className }: StepSequenceProps) {
  return (
    <ol className={["nx-steps", className].filter(Boolean).join(" ")} aria-label={label}>
      {steps.map((step, index) => (
        <li key={step.id} className={stepClass(step.state)} data-step={step.id} data-state={step.state}>
          <button
            type="button"
            className="nx-step-button"
            disabled={step.state === "locked" || !onSelect}
            aria-current={step.state === "now" ? "step" : undefined}
            onClick={() => onSelect?.(step.id)}
          >
            <span className="nx-step-number" aria-hidden="true">
              {step.state === "done" ? "✓" : index + 1}
            </span>
            <span className="nx-step-title">{step.title}</span>
            {step.detail ? <span className="nx-step-detail">{step.detail}</span> : <span className="nx-step-detail" />}
          </button>
        </li>
      ))}
    </ol>
  );
}
