"use client";

import { useEffect, useRef, useState } from "react";
import { getPostings } from "@/lib/api";
import { postedAgo, safeUrl, salaryText } from "@/lib/format";
import type { Posting } from "@/lib/types";

export interface EvidenceRequest {
  title: string;
  ids: string[];
}

interface Props {
  threadId: string;
  request: EvidenceRequest | null;
  onClose: () => void;
}

export function EvidenceDrawer({ threadId, request, onClose }: Props) {
  const [postings, setPostings] = useState<Posting[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const opener = useRef<Element | null>(null);

  useEffect(() => {
    if (!request) return;
    opener.current = document.activeElement;
    panelRef.current?.focus();
    setPostings(null);
    setError(null);
    getPostings(threadId, request.ids)
      .then(setPostings)
      .catch((e: Error) => setError(e.message));
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      (opener.current as HTMLElement | null)?.focus?.();
    };
  }, [request, threadId, onClose]);

  if (!request) return null;
  const shown = request.ids.length > 200 ? 200 : request.ids.length;

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <button
        aria-label="Close the evidence"
        tabIndex={-1}
        onClick={onClose}
        className="absolute inset-0 bg-text/20"
      />
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="evidence-title"
        tabIndex={-1}
        className="animate-rise relative mt-auto flex max-h-[85vh] w-full flex-col rounded-t-[var(--radius-card)] bg-surface shadow-[var(--shadow-float)] outline-none md:mt-0 md:h-full md:max-h-none md:max-w-md md:rounded-none"
      >
        <header className="flex items-start justify-between gap-4 border-b border-border p-5">
          <div>
            <h2 id="evidence-title" className="font-display text-lg font-semibold">
              {request.title}
            </h2>
            <p className="text-sm text-text-muted">
              {request.ids.length} postings behind this figure
              {request.ids.length > shown ? `, showing the first ${shown}` : ""}.
            </p>
          </div>
          <button onClick={onClose} className="rounded px-2 py-1 text-text-muted hover:text-text">
            Close
          </button>
        </header>
        <div className="overflow-y-auto p-5">
          {error && <p className="text-sm text-hard-fg">{error}</p>}
          {!postings && !error && <p className="text-sm text-text-muted">Loading postings…</p>}
          {postings && postings.length === 0 && (
            <p className="text-sm text-text-muted">No postings to show for this figure.</p>
          )}
          <ul className="space-y-4">
            {postings?.map((p) => {
              const url = safeUrl(p.url);
              const pay = salaryText(p.salary_min, p.salary_max, p.currency);
              return (
                <li key={p.id} className="border-b border-border pb-4 last:border-0">
                  <p className="font-medium">
                    {url ? (
                      <a href={url} target="_blank" rel="noopener noreferrer nofollow" className="text-brand-600 underline-offset-2 hover:underline">
                        {p.title}
                      </a>
                    ) : (
                      p.title
                    )}
                  </p>
                  <p className="text-sm text-text-muted">
                    {[p.company, p.location, postedAgo(p.created_at)].filter(Boolean).join(" · ")}
                  </p>
                  {pay && (
                    <p className="text-sm">
                      {pay}
                      {p.salary_is_predicted && (
                        <span className="ml-2 text-xs text-text-subtle">
                          (job board estimate, left out of pay figures)
                        </span>
                      )}
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
        </div>
      </div>
    </div>
  );
}
