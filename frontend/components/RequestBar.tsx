"use client";

import { useState } from "react";

export const CURRENCIES = ["", "USD", "EUR", "GBP", "INR", "AUD", "CAD", "SGD"];

interface Props {
  busy: boolean;
  currency: string;
  onCurrency: (code: string) => void;
  onSubmit: (request: string, reviewPlan: boolean) => void;
}

export function RequestBar({ busy, currency, onCurrency, onSubmit }: Props) {
  const [request, setRequest] = useState("");
  const [reviewPlan, setReviewPlan] = useState(true);
  const empty = !request.trim();

  return (
    <section className="bg-band px-6 pb-12 pt-10 md:px-12" aria-labelledby="ask">
      <div className="mx-auto max-w-3xl">
        <h1
          id="ask"
          className="font-display text-3xl font-semibold tracking-tight text-white md:text-[40px] md:leading-[48px]"
        >
          What role are you hiring for?
        </h1>
        <p className="mt-2 text-white/90">
          Get a market brief from live job postings: demand, pay, skills and a hiring outlook.
        </p>
        <form
          className="mt-6"
          onSubmit={(e) => {
            e.preventDefault();
            if (!empty && !busy) onSubmit(request.trim(), reviewPlan);
          }}
        >
          <label htmlFor="request" className="sr-only">
            Describe the role and location
          </label>
          <div className="flex gap-2 rounded-[var(--radius-input)] bg-surface p-2 shadow-[var(--shadow-float)]">
            <input
              id="request"
              value={request}
              onChange={(e) => setRequest(e.target.value)}
              placeholder="Describe the role and location, e.g. Data Analyst, Bangalore"
              maxLength={500}
              disabled={busy}
              className="min-w-0 flex-1 bg-transparent px-3 py-2 text-base outline-none placeholder:text-text-subtle disabled:opacity-60"
            />
            <button
              type="submit"
              disabled={busy || empty}
              className="bg-cta rounded-[var(--radius-btn)] px-5 py-2 font-medium text-white transition-opacity duration-150 disabled:opacity-50"
            >
              {busy ? "Running" : "Scout it"}
            </button>
          </div>
          <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-3 text-sm text-white">
            <label className="inline-flex cursor-pointer items-center gap-2">
              <input
                type="checkbox"
                checked={reviewPlan}
                onChange={(e) => setReviewPlan(e.target.checked)}
                disabled={busy}
                className="size-4 accent-brand-600"
              />
              Review the search plan before fetching
            </label>
            <label className="inline-flex items-center gap-2">
              Show salaries in
              <select
                value={currency}
                onChange={(e) => onCurrency(e.target.value)}
                disabled={busy}
                className="rounded-[var(--radius-chip)] bg-surface px-2 py-1 text-text"
              >
                {CURRENCIES.map((code) => (
                  <option key={code} value={code}>
                    {code || "local currency"}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </form>
      </div>
    </section>
  );
}
