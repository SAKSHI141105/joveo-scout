"use client";

// Hand-made SVG and CSS charts. Every value comes from the brief, which code computed.

import { SpotlightCard } from "./Effects";
import type { EvidenceRequest } from "./EvidenceDrawer";
import { compactMoney, label, percent } from "@/lib/format";
import type { CountItem, FreshnessChart, RunNotes, SalaryChart } from "@/lib/types";

const SERIES = ["bg-data-indigo", "bg-data-teal", "bg-data-amber", "bg-data-pink", "bg-violet-500"];

type Open = (request: EvidenceRequest) => void;

export function ChartCard({
  title,
  caption,
  icon,
  children,
}: {
  title: string;
  caption?: string;
  icon?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <SpotlightCard className="animate-rise flex flex-col rounded-[var(--radius-card)] border border-border bg-surface p-5 shadow-[var(--shadow-card)]">
      <header className="flex items-start gap-3">
        {icon && (
          <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-lavender-100 text-brand-600">
            {icon}
          </span>
        )}
        <div>
          <h3 className="font-display text-base font-semibold text-ink-navy">{title}</h3>
          {caption && <p className="text-xs text-text-subtle">{caption}</p>}
        </div>
      </header>
      <div className="mt-4 flex-1">{children}</div>
    </SpotlightCard>
  );
}

/** Range from lowest to highest disclosed pay, the middle half shaded, the median marked. */
export function SalaryRange({ data, onOpen }: { data: SalaryChart; onOpen: Open }) {
  const span = data.maximum - data.minimum || 1;
  const at = (v: number) => `${((v - data.minimum) / span) * 100}%`;
  const money = (v: number) => compactMoney(v, data.currency);
  return (
    <div>
      <div className="flex items-end justify-between">
        <div>
          <p className="tabular font-display text-3xl font-semibold text-ink-navy">
            {money(data.median)}
          </p>
          <p className="text-sm text-text-muted">median a {data.period}</p>
        </div>
        <button
          onClick={() =>
            onOpen({ title: `${data.n_disclosed} postings that disclosed pay`, ids: data.evidence_ids })
          }
          className="text-sm text-brand-600 underline-offset-2 hover:underline"
        >
          {data.n_disclosed} salaries
        </button>
      </div>
      <div className="relative mt-8 h-12" role="img" aria-label={`Disclosed pay runs from ${money(data.minimum)} to ${money(data.maximum)}. The middle half is ${money(data.p25)} to ${money(data.p75)}, and the median is ${money(data.median)}.`}>
        <div className="absolute inset-x-0 top-5 h-2 rounded-full bg-lavender-100" />
        <div
          className="bg-cta animate-grow absolute top-3.5 h-5 rounded-full shadow-[0_4px_14px_rgb(77_68_218/0.35)]"
          style={{ left: at(data.p25), width: `calc(${at(data.p75)} - ${at(data.p25)})` }}
        />
        <div
          className="absolute top-1 h-10 w-1 -translate-x-1/2 rounded-full bg-ink-navy"
          style={{ left: at(data.median) }}
        />
        <span
          className="tabular absolute -top-6 -translate-x-1/2 whitespace-nowrap rounded-md bg-ink-navy px-1.5 py-0.5 text-[11px] font-medium text-white"
          style={{ left: at(data.median) }}
        >
          median
        </span>
      </div>
      <div className="tabular mt-2 grid grid-cols-4 text-xs text-text-muted">
        <span>
          <span className="block text-text-subtle">lowest</span>
          {money(data.minimum)}
        </span>
        <span className="text-center">
          <span className="block text-text-subtle">25th</span>
          {money(data.p25)}
        </span>
        <span className="text-center">
          <span className="block text-text-subtle">75th</span>
          {money(data.p75)}
        </span>
        <span className="text-right">
          <span className="block text-text-subtle">highest</span>
          {money(data.maximum)}
        </span>
      </div>
      <p className="mt-4 text-xs text-text-subtle">
        The shaded bar is the middle 50% of disclosed salaries. Job board estimates are left out.
      </p>
    </div>
  );
}

/** One bar per skill: how many relevant postings ask for it. Each bar opens its postings. */
export function SkillBars({ items, onOpen }: { items: CountItem[]; onOpen: Open }) {
  const top = Math.max(...items.map((i) => i.share), 0.01);
  return (
    <ol className="space-y-2.5">
      {items.map((item, i) => (
        <li key={item.name}>
          <button
            onClick={() => onOpen({ title: `Postings asking for ${item.name}`, ids: item.evidence_ids })}
            className="group block w-full text-left"
            aria-label={`${item.name}: ${percent(item.share)} of relevant postings, ${item.count} postings. Show them.`}
          >
            <span className="flex justify-between text-sm">
              <span className="font-medium group-hover:text-brand-600">{item.name}</span>
              <span className="tabular text-text-muted">
                {percent(item.share)} <span className="text-text-subtle">· {item.count}</span>
              </span>
            </span>
            <span className="mt-1 block h-2.5 rounded-full bg-lavender-100/60">
              <span
                className={`animate-grow block h-full rounded-full ${i === 0 ? "bg-cta" : "bg-data-indigo/75"} group-hover:opacity-80`}
                style={{ width: `${(item.share / top) * 100}%`, animationDelay: `${i * 40}ms` }}
              />
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}

/** A stacked bar with a legend, for shares that add up, like experience levels. */
export function MixBar({ items, onOpen, noun }: { items: CountItem[]; onOpen: Open; noun: string }) {
  const total = items.reduce((sum, i) => sum + i.count, 0) || 1;
  return (
    <div>
      <div className="flex h-4 overflow-hidden rounded-full" role="img" aria-label={items.map((i) => `${label(i.name)} ${percent(i.count / total)}`).join(", ")}>
        {items.map((item, i) => (
          <span
            key={item.name}
            className={`${SERIES[i % SERIES.length]} animate-grow h-full`}
            style={{ width: `${(item.count / total) * 100}%` }}
          />
        ))}
      </div>
      <ul className="mt-4 space-y-2 text-sm">
        {items.map((item, i) => (
          <li key={item.name}>
            <button
              onClick={() => onOpen({ title: `${label(item.name)} ${noun}`, ids: item.evidence_ids })}
              className="flex w-full items-center justify-between gap-2 hover:text-brand-600"
            >
              <span className="flex items-center gap-2">
                <span className={`size-2.5 rounded-full ${SERIES[i % SERIES.length]}`} />
                {label(item.name)}
              </span>
              <span className="tabular text-text-muted">
                {percent(item.count / total)} <span className="text-text-subtle">· {item.count}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** How new the postings are: a ring for the last month, and the week and stale shares. */
export function Freshness({ data }: { data: FreshnessChart }) {
  const r = 34;
  const c = 2 * Math.PI * r;
  return (
    <div className="flex items-center gap-6">
      <svg viewBox="0 0 90 90" className="size-28 shrink-0" role="img" aria-label={`${percent(data.share_30d)} posted in the last 30 days`}>
        <circle cx="45" cy="45" r={r} strokeWidth="10" className="fill-none stroke-lavender-100" />
        <circle
          cx="45"
          cy="45"
          r={r}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={`${c * data.share_30d} ${c}`}
          transform="rotate(-90 45 45)"
          className="fill-none stroke-data-teal transition-[stroke-dasharray] duration-700"
        />
        <text x="45" y="51" textAnchor="middle" className="fill-ink-navy font-display text-[18px] font-semibold">
          {percent(data.share_30d)}
        </text>
      </svg>
      <dl className="tabular grid gap-2 text-sm">
        <div>
          <dt className="text-text-subtle">Posted in the last 30 days</dt>
          <dd className="font-medium">{percent(data.share_30d)}</dd>
        </div>
        <div>
          <dt className="text-text-subtle">In the last 7 days</dt>
          <dd className="font-medium">{percent(data.share_7d)}</dd>
        </div>
        <div>
          <dt className="text-text-subtle">Typical age</dt>
          <dd className="font-medium">
            {data.median_age_days == null ? "not known" : `${Math.round(data.median_age_days)} days`}
          </dd>
        </div>
      </dl>
    </div>
  );
}

/** Fetched, unique, analysed, relevant: how the postings were narrowed down. */
export function Funnel({ notes }: { notes: RunNotes }) {
  const rows = [
    { name: "Fetched", value: notes.postings_fetched, tone: "bg-data-teal" },
    { name: "Unique", value: notes.postings_unique, tone: "bg-data-indigo" },
    { name: "Analysed", value: notes.postings_analysed, tone: "bg-violet-500" },
    { name: "Relevant", value: notes.postings_relevant, tone: "bg-brand-600" },
  ];
  const top = Math.max(...rows.map((r) => r.value), 1);
  return (
    <ol className="space-y-2">
      {rows.map((row, i) => (
        <li key={row.name} className="grid grid-cols-[72px_1fr_44px] items-center gap-3 text-sm">
          <span className="text-text-muted">{row.name}</span>
          <span className="h-6 overflow-hidden rounded-md bg-lavender-100/50">
            <span
              className={`animate-grow block h-full rounded-md ${row.tone}`}
              style={{ width: `${(row.value / top) * 100}%`, animationDelay: `${i * 80}ms` }}
            />
          </span>
          <span className="tabular text-right font-medium">{row.value}</span>
        </li>
      ))}
    </ol>
  );
}

/** The employers with the most relevant postings. */
export function Employers({ items, onOpen }: { items: CountItem[]; onOpen: Open }) {
  return (
    <ol className="divide-y divide-border text-sm">
      {items.map((item, i) => (
        <li key={item.name}>
          <button
            onClick={() => onOpen({ title: `Postings from ${item.name}`, ids: item.evidence_ids })}
            className="flex w-full items-center gap-3 py-2 text-left hover:text-brand-600"
          >
            <span className="grid size-7 place-items-center rounded-lg bg-lavender-100 text-xs font-semibold text-ink-navy">
              {i + 1}
            </span>
            <span className="flex-1 truncate">{item.name}</span>
            <span className="tabular text-text-muted">
              {item.count} · {percent(item.share)}
            </span>
          </button>
        </li>
      ))}
    </ol>
  );
}
