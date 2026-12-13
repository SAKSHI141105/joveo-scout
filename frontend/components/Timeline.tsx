import { AlertIcon, ChartIcon, ChatIcon, CheckIcon, MapIcon, PenIcon, SearchIcon } from "./Icons";
import { progress, type Stage, type Step } from "@/lib/run";

const STAGE_ICON: Record<string, React.ReactNode> = {
  understand: <ChatIcon size={18} />,
  plan: <MapIcon size={18} />,
  search: <SearchIcon size={18} />,
  analyse: <ChartIcon size={18} />,
  write: <PenIcon size={18} />,
};

const STATUS_TEXT: Record<Stage["status"], string> = {
  done: "Done",
  active: "Working",
  waiting: "Needs you",
  pending: "",
  failed: "Stopped",
};

interface Props {
  stages: Stage[];
  steps: Step[];
  searches: string[];
}

/** Five stages with their state, a progress bar, and a short log of finished steps. */
export function Timeline({ stages, steps, searches }: Props) {
  const pct = progress(stages);
  const unique = [...new Set(searches)];
  return (
    <section
      aria-labelledby="progress-heading"
      className="rounded-[var(--radius-card)] border border-border bg-surface p-5 shadow-[var(--shadow-card)]"
    >
      <div className="flex items-center justify-between">
        <h2 id="progress-heading" className="font-display text-base font-semibold text-ink-navy">
          Agent progress
        </h2>
        <span className="tabular text-sm font-medium text-brand-600">{pct}%</span>
      </div>
      <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-lavender-100">
        <div className="bg-cta h-full rounded-full transition-[width] duration-500" style={{ width: `${pct}%` }} />
      </div>

      <ol className="mt-5 space-y-1" aria-live="polite">
        {stages.map((stage, i) => {
          const tone =
            stage.status === "done"
              ? "bg-high-bg text-high-fg"
              : stage.status === "active"
                ? "bg-cta text-white shadow-[0_4px_14px_rgb(77_68_218/0.35)]"
                : stage.status === "waiting"
                  ? "bg-med-bg text-med-fg"
                  : stage.status === "failed"
                    ? "bg-hard-bg text-hard-fg"
                    : "bg-bg text-text-subtle";
          return (
            <li key={stage.id} className="relative flex gap-3 pb-4 last:pb-0">
              {i < stages.length - 1 && (
                <span
                  aria-hidden="true"
                  className={`absolute left-[17px] top-9 h-[calc(100%-28px)] w-0.5 ${stage.status === "done" ? "bg-high-fg/30" : "bg-border"}`}
                />
              )}
              <span
                className={`relative grid size-9 shrink-0 place-items-center rounded-xl ${tone} ${stage.status === "active" ? "animate-pulse-soft" : ""}`}
              >
                {stage.status === "done" ? (
                  <CheckIcon size={18} />
                ) : stage.status === "failed" ? (
                  <AlertIcon size={18} />
                ) : (
                  STAGE_ICON[stage.id]
                )}
              </span>
              <div className="min-w-0 pt-0.5">
                <p className={`text-sm font-medium ${stage.status === "pending" ? "text-text-subtle" : "text-text"}`}>
                  {stage.label}
                  {STATUS_TEXT[stage.status] && (
                    <span className="ml-2 text-xs font-normal text-text-subtle">
                      {STATUS_TEXT[stage.status]}
                    </span>
                  )}
                </p>
                <p className="text-xs text-text-subtle">{stage.hint}</p>
                {stage.id === "search" && unique.length > 0 && (
                  <ul className="mt-2 flex flex-wrap gap-1">
                    {unique.map((s) => (
                      <li key={s} className="rounded-[var(--radius-chip)] bg-lavender-100 px-2 py-0.5 text-xs text-ink-navy">
                        {s}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </li>
          );
        })}
      </ol>

      {steps.length > 0 && (
        <details className="mt-4 border-t border-border pt-3 text-sm">
          <summary className="cursor-pointer text-text-muted">Step log ({steps.length})</summary>
          <ol className="mt-2 space-y-1.5">
            {steps.map((step, i) => (
              <li key={`${step.node}-${i}`} className="flex gap-2">
                <CheckIcon size={14} className="mt-0.5 shrink-0 text-high-fg" />
                <span>
                  <span className="font-medium">{step.label}</span>
                  {step.detail && step.detail !== step.label && (
                    <span className="block text-xs text-text-muted">{step.detail}</span>
                  )}
                </span>
              </li>
            ))}
          </ol>
        </details>
      )}
    </section>
  );
}
