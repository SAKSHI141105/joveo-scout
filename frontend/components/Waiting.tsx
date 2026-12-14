"use client";

import { useEffect, useState } from "react";
import { elapsedText, waitingNote } from "@/lib/format";

interface Props {
  label: string | null;
  /** Changes whenever a step finishes, so the per-step timer restarts. */
  stepKey: number;
}

function useSecondsSince(key: unknown): number {
  const [start, setStart] = useState(() => Date.now());
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    setStart(Date.now());
    setNow(Date.now());
  }, [key]);
  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);
  return (now - start) / 1000;
}

/** What the main panel shows while the agent works: the step, the time so far, and a sketch of the brief. */
export function Waiting({ label, stepKey }: Props) {
  const total = useSecondsSince("run");
  const step = useSecondsSince(stepKey);
  return (
    <section aria-busy="true" className="space-y-4">
      <div className="flex items-start gap-4 rounded-[var(--radius-card)] border border-border bg-surface p-5 shadow-[var(--shadow-card)]">
        <span className="relative mt-0.5 grid size-10 shrink-0 place-items-center">
          <span className="bg-cta absolute inset-0 animate-ping rounded-full opacity-20" />
          <span className="bg-cta relative size-3 rounded-full" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <p className="font-medium" role="status">
              {label ?? "Working"}
            </p>
            <p className="tabular text-sm text-text-muted">
              <span className="sr-only">Time so far: </span>
              {elapsedText(total)} so far
              <span className="text-text-subtle"> · this step {elapsedText(step)}</span>
            </p>
          </div>
          <p className="mt-1 text-sm text-text-muted">{waitingNote(step)}</p>
        </div>
      </div>
      <BriefSkeleton />
    </section>
  );
}

/** Grey shapes in the layout of the brief, so it is clear what will appear here. */
function BriefSkeleton() {
  return (
    <div aria-hidden="true" className="space-y-4">
      <div className="rounded-[var(--radius-card)] border border-border bg-surface p-6 shadow-[var(--shadow-card)]">
        <div className="skeleton h-3 w-28 rounded-full" />
        <div className="skeleton mt-4 h-7 w-3/4 rounded-lg" />
        <div className="mt-5 space-y-2">
          <div className="skeleton h-3 w-full rounded-full" />
          <div className="skeleton h-3 w-11/12 rounded-full" />
          <div className="skeleton h-3 w-2/3 rounded-full" />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="rounded-[var(--radius-card)] border border-border bg-surface p-4">
            <div className="skeleton h-3 w-16 rounded-full" />
            <div className="skeleton mt-3 h-7 w-24 rounded-lg" />
            <div className="skeleton mt-3 h-3 w-20 rounded-full" />
          </div>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-[var(--radius-card)] border border-border bg-surface p-5">
          <div className="skeleton h-4 w-32 rounded-full" />
          <div className="mt-5 space-y-3">
            {[90, 75, 60, 48, 35].map((w) => (
              <div key={w} className="flex items-center gap-3">
                <div className="skeleton h-3 w-20 shrink-0 rounded-full" />
                <div className="skeleton h-4 rounded-full" style={{ width: `${w}%` }} />
              </div>
            ))}
          </div>
        </div>
        <div className="rounded-[var(--radius-card)] border border-border bg-surface p-5">
          <div className="skeleton h-4 w-28 rounded-full" />
          <div className="mt-5 flex h-36 items-end gap-2">
            {[40, 65, 90, 70, 45, 25].map((h, i) => (
              <div key={i} className="skeleton flex-1 rounded-t-md" style={{ height: `${h}%` }} />
            ))}
          </div>
        </div>
      </div>
      <div className="rounded-[var(--radius-card)] border border-border bg-surface p-5">
        <div className="skeleton h-4 w-40 rounded-full" />
        <div className="mt-4 flex flex-wrap gap-2">
          {[14, 20, 12, 18, 16, 10, 22].map((w, i) => (
            <div key={i} className="skeleton h-7 rounded-full" style={{ width: `${w * 4}px` }} />
          ))}
        </div>
      </div>
    </div>
  );
}
