"use client";

// Checks for students and freshers. Every count comes from the brief's seeker block, which
// the backend computed with plain rules over the postings, and each one opens its ads.

import { useMemo, useState } from "react";
import { CountUp, SpotlightCard } from "./Effects";
import type { EvidenceRequest } from "./EvidenceDrawer";
import { AlertIcon, CheckIcon, ClockIcon, EyeIcon, GradCapIcon, TargetIcon } from "./Icons";
import { percent } from "@/lib/format";
import { parseSkills, skillsGap } from "@/lib/skills-gap";
import type { CountItem, SeekerChart } from "@/lib/types";

type Open = (request: EvidenceRequest) => void;

function plural(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

function Check({
  icon,
  tone,
  value,
  format,
  title,
  text,
  ids,
  onOpen,
}: {
  icon: React.ReactNode;
  tone: string;
  value: number;
  format: (n: number) => string;
  title: string;
  text: string;
  ids: string[];
  onOpen: Open;
}) {
  return (
    <SpotlightCard className="flex flex-col rounded-2xl border border-border bg-bg p-4">
      <span className={`grid size-9 place-items-center rounded-xl ${tone}`}>{icon}</span>
      <p className="mt-3 font-display text-2xl font-semibold text-ink-navy">
        <CountUp value={value} format={format} />
      </p>
      <p className="font-medium">{title}</p>
      <p className="mt-1 flex-1 text-sm text-text-muted">{text}</p>
      <button
        onClick={() => onOpen({ title, ids })}
        disabled={!ids.length}
        className="mt-3 self-start text-sm font-medium text-brand-600 underline-offset-2 hover:underline disabled:text-text-subtle disabled:no-underline"
      >
        {ids.length ? `Open ${plural(ids.length, "posting")}` : "No postings to show"}
      </button>
    </SpotlightCard>
  );
}

function SkillChips({ items, tone }: { items: CountItem[]; tone: string }) {
  return (
    <ul className="mt-2 flex flex-wrap gap-1.5">
      {items.map((s) => (
        <li key={s.name} className={`rounded-full px-2.5 py-1 text-sm ${tone}`}>
          {s.name} <span className="text-xs opacity-75">{percent(s.share)}</span>
        </li>
      ))}
    </ul>
  );
}

function SkillsGapCheck({ market }: { market: CountItem[] }) {
  const [text, setText] = useState("");
  const mine = useMemo(() => parseSkills(text), [text]);
  const gap = useMemo(() => skillsGap(market, mine), [market, mine]);
  return (
    <div className="rounded-2xl border border-border bg-bg p-4">
      <h4 className="flex items-center gap-2 font-medium">
        <TargetIcon size={18} className="text-brand-600" /> Your skills gap
      </h4>
      <p className="mt-1 text-sm text-text-muted">
        Paste your skills, separated by commas. They stay in your browser and are compared with
        the {market.length} skills these employers ask for most.
      </p>
      <label htmlFor="my-skills" className="sr-only">
        Your skills
      </label>
      <textarea
        id="my-skills"
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={2}
        maxLength={1000}
        placeholder="e.g. Python, SQL, Excel"
        className="mt-3 w-full rounded-[var(--radius-input)] border border-border bg-surface px-3 py-2 text-sm outline-none focus:border-brand-600"
      />
      {mine.length > 0 && (
        <div className="mt-3 space-y-3" aria-live="polite">
          <div>
            <div className="flex items-center justify-between text-sm">
              <span>
                You have {gap.have.length} of the {market.length} most-asked skills
              </span>
              <span className="tabular font-medium">{percent(gap.coverage)}</span>
            </div>
            <div className="mt-1.5 h-2.5 overflow-hidden rounded-full bg-border">
              <div
                className="bg-cta animate-grow h-full rounded-full"
                style={{ width: `${gap.coverage * 100}%` }}
              />
            </div>
          </div>
          {gap.have.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-text-subtle">
                You already have
              </p>
              <SkillChips items={gap.have} tone="bg-high-bg text-high-fg" />
            </div>
          )}
          {gap.learn.length > 0 && (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-text-subtle">
                Worth learning next, most asked first
              </p>
              <SkillChips items={gap.learn} tone="bg-lavender-100 text-ink-navy" />
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/** "Before you apply": job-seeker checks over the same postings as the brief. */
export function SeekerPanel({
  data,
  skills,
  onOpen,
}: {
  data: SeekerChart;
  skills: CountItem[];
  onOpen: Open;
}) {
  const s = data.stats;
  const n = s.n_postings;
  const count = (v: number) => String(Math.round(v));
  const share = (v: number) => percent(v);
  return (
    <section className="animate-rise rounded-[var(--radius-card)] border border-border bg-surface p-6 shadow-[var(--shadow-card)]">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="flex items-center gap-2 font-display text-xl font-semibold text-ink-navy">
            <GradCapIcon size={20} className="text-brand-600" /> Ad quality and job seeker checks
          </h3>
          <p className="mt-1 max-w-2xl text-sm text-text-muted">
            The problems students and freshers meet most when applying, checked on these{" "}
            {plural(n, "posting")}. Useful for writing a better ad too.
          </p>
        </div>
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Check
          icon={<GradCapIcon size={18} />}
          tone="bg-high-bg text-high-fg"
          value={s.fresher_ids.length}
          format={count}
          title="Say freshers are welcome"
          text={`${percent(s.fresher_share)} of the ads say so, or ask for no experience.`}
          ids={s.fresher_ids}
          onOpen={onOpen}
        />
        <Check
          icon={<AlertIcon size={18} />}
          tone="bg-med-bg text-med-fg"
          value={s.entry_mismatch_ids.length}
          format={count}
          title="Entry-level ads asking for 2+ years"
          text={`Out of ${plural(s.entry_ids.length, "ad")} with a junior, graduate or trainee title or level.`}
          ids={s.entry_mismatch_ids}
          onOpen={onOpen}
        />
        <Check
          icon={<ClockIcon size={18} />}
          tone="bg-low-bg text-low-fg"
          value={s.stale_ids.length}
          format={count}
          title="Ads older than 30 days"
          text="These may already be filled, so apply to the newer ones first."
          ids={s.stale_ids}
          onOpen={onOpen}
        />
        <Check
          icon={<EyeIcon size={18} />}
          tone="bg-lavender-100 text-brand-600"
          value={data.pay_disclosed_share}
          format={share}
          title="State a salary"
          text={`${plural(data.n_pay_predicted, "more ad")} show only an estimate from the job board.`}
          ids={[]}
          onOpen={onOpen}
        />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <div className="rounded-2xl border border-border bg-bg p-4">
          <h4 className="flex items-center gap-2 font-medium">
            <AlertIcon size={18} className={s.red_flags.length ? "text-hard-fg" : "text-high-fg"} />
            Scam warning signs
          </h4>
          {s.red_flags.length ? (
            <ul className="mt-2 space-y-2">
              {s.red_flags.map((flag) => (
                <li key={flag.name} className="flex items-center justify-between gap-3 text-sm">
                  <span>{flag.name}</span>
                  <button
                    onClick={() => onOpen({ title: `Scam warning sign: ${flag.name}`, ids: flag.evidence_ids })}
                    className="shrink-0 rounded-full bg-hard-bg px-2.5 py-0.5 font-medium text-hard-fg"
                  >
                    {plural(flag.count, "ad")}
                  </button>
                </li>
              ))}
              <li className="text-xs text-text-subtle">
                A match is a reason to check the ad, not proof. Real employers never ask you to pay
                to apply.
              </li>
            </ul>
          ) : (
            <p className="mt-2 flex items-center gap-2 text-sm text-text-muted">
              <CheckIcon size={16} className="text-high-fg" /> None of the warning phrases appear
              in these ads.
            </p>
          )}
          {s.experience.length > 0 && (
            <>
              <h4 className="mt-4 font-medium">Experience asked for</h4>
              <p className="text-xs text-text-subtle">
                {s.n_years_stated} of {n} ads name a number of years
              </p>
              <ul className="mt-2 space-y-1.5">
                {s.experience.map((e) => (
                  <li key={e.name}>
                    <button
                      onClick={() => onOpen({ title: `Ads asking for ${e.name}`, ids: e.evidence_ids })}
                      className="group w-full text-left text-sm"
                    >
                      <span className="flex justify-between">
                        <span>{e.name}</span>
                        <span className="tabular text-text-muted">{plural(e.count, "ad")}</span>
                      </span>
                      <span className="mt-1 block h-2 overflow-hidden rounded-full bg-border">
                        <span
                          className="bg-data-indigo animate-grow block h-full rounded-full group-hover:opacity-80"
                          style={{ width: `${(e.count / Math.max(1, s.n_years_stated)) * 100}%` }}
                        />
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </>
          )}
        </div>
        {skills.length > 0 && <SkillsGapCheck market={skills} />}
      </div>
      <p className="mt-4 text-xs text-text-subtle">
        These are rule-based counts over the short ad text the job board returns, so the real
        numbers can be higher.
      </p>
    </section>
  );
}
