"use client";

import { useState } from "react";
import {
  ArrowIcon,
  ChartIcon,
  ChatIcon,
  CoinsIcon,
  EyeIcon,
  LayersIcon,
  MapIcon,
  PenIcon,
  SearchIcon,
  ShieldIcon,
  SparkIcon,
  GradCapIcon,
  TargetIcon,
  AlertIcon,
  ClockIcon,
} from "./Icons";
import { HeroScene, SpotlightCard } from "./Effects";

export const CURRENCIES = ["", "USD", "EUR", "GBP", "INR", "AUD", "CAD", "SGD"];

const EXAMPLES = [
  "Data Analyst, Bangalore",
  "Engineer, Texas",
  "Product Manager, London",
  "Nurse, Sydney",
];

interface Props {
  busy: boolean;
  currency: string;
  onCurrency: (code: string) => void;
  onSubmit: (request: string, reviewPlan: boolean) => void;
}

/** The landing page: what the tool does, the request box and example requests. */
export function Hero({ busy, currency, onCurrency, onSubmit }: Props) {
  const [request, setRequest] = useState("");
  const [reviewPlan, setReviewPlan] = useState(true);
  const empty = !request.trim();
  const send = (text: string) => {
    if (text.trim() && !busy) onSubmit(text.trim(), reviewPlan);
  };

  return (
    <>
      <section className="bg-hero relative overflow-hidden px-6 pb-20 pt-14 md:px-12 md:pt-20" aria-labelledby="ask">
        <div className="bg-dots pointer-events-none absolute inset-0 opacity-70" />
        <div className="relative mx-auto grid max-w-[1200px] items-center gap-10 lg:grid-cols-[1.35fr_1fr]">
        <div className="text-center lg:text-left">
          <p className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-medium text-white ring-1 ring-white/30 backdrop-blur">
            <SparkIcon size={14} /> An AI agent for Joveo client success teams
          </p>
          <h1
            id="ask"
            className="mt-5 font-display text-4xl font-semibold tracking-tight text-white md:text-[56px] md:leading-[64px]"
          >
            Know the hiring market
            <span className="text-shine block">before the client asks.</span>
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-base text-white/90 md:text-lg lg:mx-0">
            Type a role and a place. The agent asks what is unclear, searches live job postings
            and hands back demand, pay, skills and a hiring outlook, with the postings behind
            every number.
          </p>

          <form
            className="mt-8 text-left"
            onSubmit={(e) => {
              e.preventDefault();
              send(request);
            }}
          >
            <label htmlFor="request" className="sr-only">
              Describe the role and location
            </label>
            <div className="flex flex-col gap-2 rounded-2xl bg-surface p-2 shadow-[var(--shadow-float)] sm:flex-row sm:items-center">
              <span className="hidden pl-3 text-text-subtle sm:block">
                <SearchIcon />
              </span>
              <input
                id="request"
                value={request}
                onChange={(e) => setRequest(e.target.value)}
                placeholder="Describe the role and location, e.g. Data Analyst, Bangalore"
                maxLength={500}
                disabled={busy}
                autoFocus
                className="min-w-0 flex-1 bg-transparent px-3 py-3 text-base outline-none placeholder:text-text-subtle disabled:opacity-60"
              />
              <button
                type="submit"
                disabled={busy || empty}
                className="bg-cta inline-flex items-center justify-center gap-2 rounded-xl px-6 py-3 font-medium text-white shadow-[0_6px_20px_rgb(77_68_218/0.35)] transition-[opacity,transform] duration-150 hover:-translate-y-px disabled:translate-y-0 disabled:opacity-50"
              >
                Scout it <ArrowIcon size={18} />
              </button>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-center gap-2 lg:justify-start">
              <span className="text-sm text-white/80">Try:</span>
              {EXAMPLES.map((example) => (
                <button
                  key={example}
                  type="button"
                  onClick={() => {
                    setRequest(example);
                    send(example);
                  }}
                  className="rounded-full bg-white/15 px-3 py-1.5 text-sm text-white ring-1 ring-white/30 backdrop-blur transition-colors duration-150 hover:bg-white/25"
                >
                  {example}
                </button>
              ))}
            </div>

            <div className="mt-5 flex flex-wrap items-center justify-center gap-x-6 gap-y-3 text-sm text-white lg:justify-start">
              <label className="inline-flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={reviewPlan}
                  onChange={(e) => setReviewPlan(e.target.checked)}
                  className="size-4 accent-brand-600"
                />
                Let me review the search plan first
              </label>
              <label className="inline-flex items-center gap-2">
                Salaries in
                <select
                  value={currency}
                  onChange={(e) => onCurrency(e.target.value)}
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
        <div className="hidden lg:block">
          <HeroScene />
        </div>
        </div>
      </section>

      <section className="relative mx-auto -mt-10 max-w-[1200px] px-6 md:px-12" aria-labelledby="how">
        <div className="grid gap-4 md:grid-cols-4">
          {[
            { icon: <ChatIcon />, title: "Asks first", text: "Up to three short questions when the role or place is vague." },
            { icon: <MapIcon />, title: "Plans the search", text: "Title variants, place and dates, which you can edit." },
            { icon: <SearchIcon />, title: "Searches live ads", text: "The agent picks searches itself and widens them if data is thin." },
            { icon: <PenIcon />, title: "Writes the brief", text: "Every number is computed in code and checked in the wording." },
          ].map((step, i) => (
            <SpotlightCard
              key={step.title}
              className="animate-rise rounded-[var(--radius-card)] border border-border bg-surface p-5 shadow-[var(--shadow-card)] transition-transform duration-150 hover:-translate-y-0.5"
              style={{ animationDelay: `${i * 70}ms` }}
            >
              <div className="flex items-center justify-between">
                <span className="grid size-10 place-items-center rounded-xl bg-lavender-100 text-brand-600">
                  {step.icon}
                </span>
                <span className="font-display text-sm font-semibold text-text-subtle">0{i + 1}</span>
              </div>
              <h2 id={i === 0 ? "how" : undefined} className="mt-4 font-display text-base font-semibold text-ink-navy">
                {step.title}
              </h2>
              <p className="mt-1 text-sm text-text-muted">{step.text}</p>
            </SpotlightCard>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-[1200px] px-6 py-16 md:px-12">
        <div className="grid items-center gap-10 lg:grid-cols-[1fr_1.1fr]">
          <div>
            <h2 className="font-display text-3xl font-semibold tracking-tight text-ink-navy md:text-[36px] md:leading-[44px]">
              A brief your client can trust
            </h2>
            <p className="mt-3 text-text-muted">
              Clients ask how hard a role will be to fill and what to pay. The brief answers that
              in under a minute, and shows how sure it is.
            </p>
            <ul className="mt-6 space-y-4">
              {[
                { icon: <ShieldIcon />, title: "No made-up numbers", text: "The model writes placeholders. Code fills in every figure, and a check rejects any digit it types." },
                { icon: <EyeIcon />, title: "Evidence one click away", text: "Each headline number opens the job postings behind it." },
                { icon: <LayersIcon />, title: "Honest about gaps", text: "Each finding carries a confidence level, and the run notes say what was assumed." },
              ].map((item) => (
                <li key={item.title} className="flex gap-4">
                  <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-lavender-100 text-brand-600">
                    {item.icon}
                  </span>
                  <span>
                    <span className="block font-medium">{item.title}</span>
                    <span className="text-sm text-text-muted">{item.text}</span>
                  </span>
                </li>
              ))}
            </ul>
          </div>

          {/* A sketch of the output, with no numbers, so nothing here looks like real data. */}
          <div aria-hidden="true" className="relative">
            <div className="bg-hero absolute -inset-4 rounded-[32px] opacity-25 blur-2xl" />
            <div className="relative space-y-3 rounded-[var(--radius-card)] border border-border bg-surface p-5 shadow-[var(--shadow-float)]">
              <div className="flex items-center justify-between">
                <div>
                  <div className="h-3 w-24 rounded bg-lavender-100" />
                  <div className="mt-2 h-5 w-48 rounded bg-ink-navy/80" />
                </div>
                <span className="rounded-full bg-med-bg px-3 py-1 text-xs font-semibold text-med-fg">Competitive</span>
              </div>
              <div className="grid grid-cols-3 gap-2">
                {[<ChartIcon key="a" />, <CoinsIcon key="b" />, <EyeIcon key="c" />].map((icon, i) => (
                  <div key={i} className="rounded-xl border border-border p-3">
                    <span className="text-brand-600">{icon}</span>
                    <div className="mt-2 h-4 w-14 rounded bg-ink-navy/70" />
                    <div className="mt-1.5 h-2 w-16 rounded bg-border" />
                  </div>
                ))}
              </div>
              <div className="rounded-xl border border-border p-3">
                {[90, 72, 60, 44].map((w, i) => (
                  <div key={w} className="mt-2 first:mt-0">
                    <div className="h-2 w-16 rounded bg-border" />
                    <div className={`mt-1 h-2.5 rounded-full ${i === 0 ? "bg-cta" : "bg-data-indigo/60"}`} style={{ width: `${w}%` }} />
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-[1200px] px-6 pb-20 md:px-12" aria-labelledby="seekers">
        <div className="rounded-[var(--radius-section)] border border-border bg-surface/80 p-6 shadow-[var(--shadow-card)] backdrop-blur md:p-10">
          <p className="inline-flex items-center gap-2 rounded-full bg-lavender-100 px-3 py-1 text-xs font-medium text-brand-600">
            <GradCapIcon size={14} /> Also useful for students and freshers
          </p>
          <h2 id="seekers" className="mt-4 font-display text-3xl font-semibold tracking-tight text-ink-navy">
            The checks job seekers wish every ad came with
          </h2>
          <p className="mt-2 max-w-3xl text-text-muted">
            Surveys of job seekers keep naming the same problems. Each brief now runs these checks
            on the postings it found, and every count opens the ads behind it.
          </p>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { icon: <GradCapIcon />, title: "Entry level, years asked", text: "Flags junior and graduate ads that still ask for two or more years." },
              { icon: <ClockIcon />, title: "Old ads", text: "Counts ads older than 30 days, which may already be filled." },
              { icon: <EyeIcon />, title: "Hidden pay", text: "Shows how many ads state a salary, and how many only carry an estimate." },
              { icon: <AlertIcon />, title: "Scam warning signs", text: "Spots ads asking for a fee or a deposit, or for chats on WhatsApp or Telegram." },
              { icon: <TargetIcon />, title: "Your skills gap", text: "Paste your skills to see which ones employers ask for and what to learn next." },
            ].map((item) => (
              <SpotlightCard key={item.title} className="rounded-2xl border border-border bg-bg p-4 last:sm:col-span-2 last:lg:col-span-4">
                <span className="grid size-9 place-items-center rounded-xl bg-lavender-100 text-brand-600">{item.icon}</span>
                <h3 className="mt-3 font-medium">{item.title}</h3>
                <p className="mt-1 text-sm text-text-muted">{item.text}</p>
              </SpotlightCard>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}

/** The slim bar above a run: the request being worked on. */
export function RunBar({ request, status }: { request: string; status: string }) {
  return (
    <section className="bg-hero relative overflow-hidden px-6 py-6 md:px-12">
      <div className="bg-dots pointer-events-none absolute inset-0 opacity-60" />
      <div className="relative mx-auto flex max-w-[1200px] flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-[0.14em] text-white/80">Your request</p>
          <p className="mt-1 truncate font-display text-2xl font-semibold text-white">{request}</p>
        </div>
        <p className="rounded-full bg-white/15 px-3 py-1 text-sm text-white ring-1 ring-white/30 backdrop-blur" role="status">
          {status}
        </p>
      </div>
    </section>
  );
}
