"use client";

import { useEffect, useRef, useState } from "react";
import type { ClarifyPayload } from "@/lib/types";

const OTHER = "__other__";

interface Props {
  payload: ClarifyPayload;
  maxRounds?: number;
  onAnswer: (answers: Record<string, string>) => void;
}

export function QuestionCard({ payload, maxRounds = 2, onAnswer }: Props) {
  const [choice, setChoice] = useState<Record<string, string>>({});
  const [other, setOther] = useState<Record<string, string>>({});
  const firstRef = useRef<HTMLFieldSetElement>(null);

  useEffect(() => {
    firstRef.current?.querySelector<HTMLInputElement>("input")?.focus();
  }, [payload]);

  const answerFor = (id: string) =>
    choice[id] === OTHER || !payload.questions.find((q) => q.id === id)?.options?.length
      ? (other[id] ?? "").trim()
      : (choice[id] ?? "");

  return (
    <section
      aria-labelledby="questions-heading"
      className="animate-rise rounded-[var(--radius-card)] bg-surface p-6 shadow-[var(--shadow-card)]"
    >
      <h2
        id="questions-heading"
        className="text-xs font-medium uppercase tracking-wide text-text-subtle"
      >
        Question round {payload.round} of {maxRounds}
      </h2>
      <p className="mt-1 text-sm text-text-muted">
        A couple of details will make the brief sharper. Skip any you are unsure about.
      </p>
      <form
        className="mt-4 space-y-6"
        onSubmit={(e) => {
          e.preventDefault();
          onAnswer(Object.fromEntries(payload.questions.map((q) => [q.id, answerFor(q.id)])));
        }}
      >
        {payload.questions.map((q, i) => {
          const options = q.options ?? [];
          return (
            <fieldset key={q.id} ref={i === 0 ? firstRef : undefined}>
              <legend className="font-display text-lg font-semibold">{q.text}</legend>
              <div className="mt-3 flex flex-wrap gap-2">
                {[...options, ...(options.length ? [OTHER] : [])].map((option) => (
                  <label
                    key={option}
                    className="cursor-pointer rounded-[var(--radius-chip)] border border-border px-3 py-1.5 text-sm transition-colors duration-150 has-[:checked]:border-brand-600 has-[:checked]:bg-lavender-100 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-brand-600"
                  >
                    <input
                      type="radio"
                      name={q.id}
                      value={option}
                      checked={choice[q.id] === option}
                      onChange={() => setChoice({ ...choice, [q.id]: option })}
                      className="sr-only"
                    />
                    {option === OTHER ? "Other" : option}
                  </label>
                ))}
              </div>
              {(choice[q.id] === OTHER || !options.length) && (
                <input
                  aria-label={`Your answer: ${q.text}`}
                  value={other[q.id] ?? ""}
                  onChange={(e) => setOther({ ...other, [q.id]: e.target.value })}
                  maxLength={200}
                  autoFocus={options.length > 0}
                  className="mt-3 w-full rounded-[var(--radius-input)] border border-border px-3 py-2"
                  placeholder="Type your answer"
                />
              )}
            </fieldset>
          );
        })}
        <div className="flex justify-end">
          <button
            type="submit"
            className="bg-cta rounded-[var(--radius-btn)] px-5 py-2 font-medium text-white"
          >
            Continue
          </button>
        </div>
      </form>
    </section>
  );
}
