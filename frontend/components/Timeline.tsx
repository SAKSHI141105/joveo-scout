import type { Step } from "@/lib/run";

interface Props {
  steps: Step[];
  active: string | null;
  searches: string[];
  failed: boolean;
}

export function Timeline({ steps, active, searches, failed }: Props) {
  return (
    <section aria-labelledby="progress-heading">
      <h2
        id="progress-heading"
        className="text-xs font-medium uppercase tracking-wide text-text-subtle"
      >
        Progress
      </h2>
      <ol className="mt-3 space-y-2" aria-live="polite">
        {steps.map((step, i) => (
          <li key={`${step.node}-${i}`} className="animate-rise flex gap-3">
            <span
              aria-hidden="true"
              className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-high-bg text-xs text-high-fg"
            >
              ✓
            </span>
            <div className="min-w-0">
              <p className="text-sm font-medium">{step.label}</p>
              {step.detail && step.detail !== step.label && (
                <p className="text-sm text-text-muted">{step.detail}</p>
              )}
              {step.node === "tools" && searches.length > 0 && (
                <ul className="mt-1 flex flex-wrap gap-1">
                  {[...new Set(searches)].map((s) => (
                    <li
                      key={s}
                      className="rounded-[var(--radius-chip)] bg-lavender-100 px-2 py-0.5 text-xs text-ink-navy"
                    >
                      {s}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </li>
        ))}
        {active && (
          <li className="flex gap-3">
            <span
              aria-hidden="true"
              className="animate-pulse-soft mt-0.5 size-5 shrink-0 rounded-full bg-lavender-100"
            />
            <p className="text-sm font-medium text-brand-600">{active}</p>
          </li>
        )}
        {failed && (
          <li className="flex gap-3">
            <span
              aria-hidden="true"
              className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-hard-bg text-xs text-hard-fg"
            >
              !
            </span>
            <p className="text-sm font-medium text-hard-fg">Stopped by an error</p>
          </li>
        )}
      </ol>
    </section>
  );
}
