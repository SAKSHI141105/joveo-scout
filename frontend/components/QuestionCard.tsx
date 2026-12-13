"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowIcon, ChatIcon } from "./Icons";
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
      className="animate-rise overflow-hidden rounded-[var(--radius-card)] border border-border bg-surface shadow-[var(--shadow-float)]"
    >
      <div className="bg-cta h-1.5" />
      <div className="p-6 md:p-8">
      <div className="flex items-start gap-4">
        <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-med-bg text-med-fg">
          <ChatIcon />
        </span>
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-text-subtle">
            Question round {payload.round} of {maxRounds} · the agent is waiting for you
          </p>
          <h2 id="questions-heading" className="mt-1 font-display text-2xl font-semibold text-ink-navy">
            A couple of details first
          </h2>
          <p className="mt-1 text-sm text-text-muted">
            Your answers make the brief sharper. Skip any you are unsure about.
          </p>
        </div>
      </div>
      <form
        className="mt-6 space-y-6"
        onSubmit={(e) => {
          e.preventDefault();
          onAnswer(Object.fromEntries(payload.questions.map((q) => [q.id, answerFor(q.id)])));
        }}
      >
        {payload.questions.map((q, i) => {
          const options = q.options ?? [];
          return (
            <fieldset key={q.id} ref={i === 0 ? firstRef : undefined} className="rounded-2xl bg-bg p-5">
              <legend className="sr-only">{q.text}</legend>
              <p aria-hidden="true" className="font-display text-lg font-semibold">
                <span className="mr-2 text-brand-600">{i + 1}.</span>
                {q.text}
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                {[...options, ...(options.length ? [OTHER] : [])].map((option) => (
                  <label
                    key={option}
                    className="cursor-pointer rounded-full border border-border bg-surface px-4 py-2 text-sm transition-colors duration-150 hover:border-brand-600 has-[:checked]:border-brand-600 has-[:checked]:bg-lavender-100 has-[:checked]:font-medium has-[:checked]:text-ink-navy has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-brand-600"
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
            className="bg-cta inline-flex items-center gap-2 rounded-xl px-6 py-2.5 font-medium text-white shadow-[0_6px_20px_rgb(77_68_218/0.3)]"
          >
            Continue <ArrowIcon size={18} />
          </button>
        </div>
      </form>
      </div>
    </section>
  );
}
