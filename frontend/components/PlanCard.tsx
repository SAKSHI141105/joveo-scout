"use client";

import { useState } from "react";
import { ArrowIcon, BriefcaseIcon, ClockIcon, LayersIcon, MapIcon } from "./Icons";
import type { PlanPayload, SearchPlan } from "@/lib/types";

interface Props {
  payload: PlanPayload;
  onDecision: (resume: { decision: "approve" | "cancel" } | { decision: "edit"; plan: Partial<SearchPlan> }) => void;
}

export function PlanCard({ payload, onDecision }: Props) {
  const plan = payload.plan;
  const [editing, setEditing] = useState(false);
  const [titles, setTitles] = useState(plan.title_variants);
  const [newTitle, setNewTitle] = useState("");
  const [location, setLocation] = useState(plan.location);
  const [days, setDays] = useState(String(plan.max_days_old));
  const [target, setTarget] = useState(String(plan.target_postings));

  const addTitle = () => {
    const clean = newTitle.trim();
    if (clean && !titles.some((t) => t.toLowerCase() === clean.toLowerCase())) {
      setTitles([...titles, clean]);
    }
    setNewTitle("");
  };

  return (
    <section
      aria-labelledby="plan-heading"
      className="animate-rise overflow-hidden rounded-[var(--radius-card)] border border-border bg-surface shadow-[var(--shadow-float)]"
    >
      <div className="bg-cta h-1.5" />
      <div className="p-6 md:p-8">
      <div className="flex items-start gap-4">
        <span className="grid size-11 shrink-0 place-items-center rounded-2xl bg-med-bg text-med-fg">
          <MapIcon />
        </span>
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-text-subtle">
            Search plan · the agent is waiting for your OK
          </p>
          <h2 id="plan-heading" className="mt-1 font-display text-2xl font-semibold text-ink-navy">
            Here is what I will search for
          </h2>
          <p className="mt-1 text-sm text-text-muted">
            Change anything before I fetch postings, or go ahead as it is.
          </p>
        </div>
      </div>
      {payload.problem && (
        <p role="alert" className="mt-3 rounded-[var(--radius-chip)] bg-hard-bg px-3 py-2 text-sm text-hard-fg">
          {payload.problem}
        </p>
      )}

      {!editing ? (
        <dl className="mt-6 grid gap-3 sm:grid-cols-2">
          <div className="rounded-2xl bg-bg p-4 sm:col-span-2">
            <dt className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-text-subtle">
              <BriefcaseIcon size={16} /> Job titles
            </dt>
            <dd className="mt-2 flex flex-wrap gap-1.5">
              {plan.title_variants.map((t) => (
                <span key={t} className="rounded-full bg-lavender-100 px-3 py-1 text-sm text-ink-navy">
                  {t}
                </span>
              ))}
            </dd>
          </div>
          <div className="rounded-2xl bg-bg p-4">
            <dt className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-text-subtle">
              <MapIcon size={16} /> Location
            </dt>
            <dd className="mt-1 font-medium">
              {plan.location || "Whole country"} ({plan.country_code.toUpperCase()})
            </dd>
          </div>
          <div className="rounded-2xl bg-bg p-4">
            <dt className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-text-subtle">
              <ClockIcon size={16} /> Posted in the last
            </dt>
            <dd className="mt-1 font-medium">{plan.max_days_old} days</dd>
          </div>
          <div className="rounded-2xl bg-bg p-4 sm:col-span-2">
            <dt className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-text-subtle">
              <LayersIcon size={16} /> Aim for
            </dt>
            <dd className="mt-1 font-medium">{plan.target_postings} postings</dd>
          </div>
        </dl>
      ) : (
        <div className="mt-4 space-y-4 text-sm">
          <fieldset>
            <legend className="text-text-subtle">Job titles (up to 5)</legend>
            <ul className="mt-2 flex flex-wrap gap-2">
              {titles.map((t) => (
                <li
                  key={t}
                  className="inline-flex items-center gap-1 rounded-[var(--radius-chip)] bg-lavender-100 py-1 pl-3 pr-1 text-ink-navy"
                >
                  {t}
                  <button
                    type="button"
                    aria-label={`Remove ${t}`}
                    onClick={() => setTitles(titles.filter((x) => x !== t))}
                    className="rounded px-1.5 hover:bg-white/60"
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
            <div className="mt-2 flex gap-2">
              <input
                aria-label="Add a job title"
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addTitle();
                  }
                }}
                placeholder="Add a title"
                className="flex-1 rounded-[var(--radius-input)] border border-border px-3 py-1.5"
              />
              <button
                type="button"
                onClick={addTitle}
                className="rounded-[var(--radius-btn)] border border-text px-3 py-1.5"
              >
                Add
              </button>
            </div>
          </fieldset>
          <label className="block">
            <span className="text-text-subtle">Location</span>
            <input
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              className="mt-1 w-full rounded-[var(--radius-input)] border border-border px-3 py-1.5"
            />
          </label>
          <div className="grid grid-cols-2 gap-4">
            <label className="block">
              <span className="text-text-subtle">Days back (1 to 120)</span>
              <input
                type="number"
                min={1}
                max={120}
                value={days}
                onChange={(e) => setDays(e.target.value)}
                className="mt-1 w-full rounded-[var(--radius-input)] border border-border px-3 py-1.5"
              />
            </label>
            <label className="block">
              <span className="text-text-subtle">Aim for (10 to 600 postings)</span>
              <input
                type="number"
                min={10}
                max={600}
                value={target}
                onChange={(e) => setTarget(e.target.value)}
                className="mt-1 w-full rounded-[var(--radius-input)] border border-border px-3 py-1.5"
              />
            </label>
          </div>
        </div>
      )}

      <div className="mt-6 flex flex-wrap justify-end gap-2">
        <button
          type="button"
          onClick={() => onDecision({ decision: "cancel" })}
          className="rounded-[var(--radius-btn)] px-4 py-2 text-text-muted hover:text-text"
        >
          Cancel run
        </button>
        {editing ? (
          <button
            type="button"
            onClick={() =>
              onDecision({
                decision: "edit",
                plan: {
                  title_variants: titles,
                  location,
                  max_days_old: Number(days),
                  target_postings: Number(target),
                },
              })
            }
            className="bg-cta rounded-[var(--radius-btn)] px-5 py-2 font-medium text-white"
          >
            Use this plan
          </button>
        ) : (
          <>
            <button
              type="button"
              onClick={() => setEditing(true)}
              className="rounded-[var(--radius-btn)] border border-text bg-surface px-4 py-2"
            >
              Edit plan
            </button>
            <button
              type="button"
              autoFocus
              onClick={() => onDecision({ decision: "approve" })}
              className="bg-cta inline-flex items-center gap-2 rounded-xl px-6 py-2.5 font-medium text-white shadow-[0_6px_20px_rgb(77_68_218/0.3)]"
            >
              Looks good <ArrowIcon size={18} />
            </button>
          </>
        )}
      </div>
      </div>
    </section>
  );
}
