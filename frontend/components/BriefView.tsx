"use client";

import { ConfidenceBadge, OutlookPill } from "./Badges";
import { ChartCard, Employers, Freshness, Funnel, MixBar, SalaryRange, SkillBars } from "./Charts";
import type { EvidenceRequest } from "./EvidenceDrawer";
import { SeekerPanel } from "./SeekerPanel";
import {
  AlertIcon,
  BandIcon,
  BriefcaseIcon,
  ChartIcon,
  ClockIcon,
  CoinsIcon,
  DownloadIcon,
  EyeIcon,
  InfoIcon,
  LayersIcon,
  SparkIcon,
  UsersIcon,
} from "./Icons";
import { percent } from "@/lib/format";
import type { Insight, MarketBrief } from "@/lib/types";

interface Props {
  brief: MarketBrief;
  markdown: string | null;
  onEvidence: (request: EvidenceRequest) => void;
}

function download(name: string, text: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const link = Object.assign(document.createElement("a"), { href: url, download: name });
  link.click();
  URL.revokeObjectURL(url);
}

function slug(text: string): string {
  return text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "brief";
}

const FIGURE_ICON: Record<string, React.ReactNode> = {
  relevant_postings: <BriefcaseIcon />,
  median_salary: <CoinsIcon />,
  salary_band: <BandIcon />,
  disclosure_share: <EyeIcon />,
};

const DIMENSION: Record<Insight["dimension"], { name: string; icon: React.ReactNode; tone: string }> = {
  demand: { name: "Demand", icon: <UsersIcon size={18} />, tone: "bg-data-teal/15 text-tone-teal" },
  compensation: { name: "Pay", icon: <CoinsIcon size={18} />, tone: "bg-data-amber/15 text-tone-amber" },
  skills: { name: "Skills", icon: <SparkIcon size={18} />, tone: "bg-data-indigo/15 text-data-indigo" },
};

export function BriefView({ brief, markdown, onEvidence }: Props) {
  const { recommendations: rec, hiring_outlook: outlook, run_notes: notes, charts } = brief;
  const name = slug(`${brief.role}-${brief.location}`);
  const generated = new Date(brief.generated_at).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
  const skillShare = new Map((charts?.skills ?? []).map((s) => [s.name, s.share]));

  return (
    <article className="space-y-6">
      {/* Headline */}
      <header className="bg-hero animate-rise relative overflow-hidden rounded-[var(--radius-card)] p-6 text-white shadow-[var(--shadow-float)] md:p-8">
        <div className="bg-dots pointer-events-none absolute inset-0 opacity-60" />
        <div className="relative flex flex-wrap items-start justify-between gap-6">
          <div className="min-w-0">
            <p className="text-xs font-medium uppercase tracking-[0.14em] text-white/80">
              Hiring market brief
            </p>
            <h2 className="mt-2 font-display text-3xl font-semibold tracking-tight md:text-[40px] md:leading-[48px]">
              {brief.role}
            </h2>
            <p className="mt-1 text-lg text-white/90">{brief.location}</p>
            <p className="mt-3 text-sm text-white/75">
              {brief.demo ? "From made-up demo postings" : "From live job postings"} · {generated}
            </p>
            {brief.demo && (
              <p className="mt-3 inline-flex items-center gap-2 rounded-full bg-surface/95 px-3 py-1 text-xs font-semibold text-med-fg">
                <AlertIcon size={14} /> Demo data, not real postings
              </p>
            )}
          </div>
          <div className="w-full max-w-sm rounded-2xl bg-surface/95 p-4 text-text shadow-[var(--shadow-card)] md:w-auto">
            <p className="text-xs font-medium uppercase tracking-wide text-text-subtle">Hiring outlook</p>
            <div className="mt-2 flex items-center gap-2">
              <OutlookPill label={outlook.label} />
              <ConfidenceBadge level={outlook.confidence} />
            </div>
            <p className="mt-3 text-sm leading-6">{outlook.reason}</p>
            <p className="mt-2 text-xs text-text-subtle">
              Based on demand only: ads show how many employers are hiring, not how many people are
              free.
            </p>
          </div>
        </div>
      </header>

      {/* Headline numbers */}
      {brief.figures.length > 0 && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {brief.figures.map((f, i) => (
            <button
              key={f.id}
              onClick={() => onEvidence({ title: `${f.value} ${f.label}`, ids: f.evidence_ids })}
              aria-label={`${f.value} ${f.label}, ${f.confidence} confidence, show the postings`}
              className="animate-rise group rounded-[var(--radius-card)] border border-border bg-surface p-5 text-left shadow-[var(--shadow-card)] transition-[transform,box-shadow] duration-150 hover:-translate-y-0.5 hover:shadow-[var(--shadow-float)]"
              style={{ animationDelay: `${i * 60}ms` }}
            >
              <span className="flex items-center justify-between">
                <span className="grid size-9 place-items-center rounded-xl bg-lavender-100 text-brand-600">
                  {FIGURE_ICON[f.id] ?? <ChartIcon />}
                </span>
                <ConfidenceBadge level={f.confidence} />
              </span>
              <span className="tabular mt-4 block font-display text-2xl font-semibold text-ink-navy md:text-[28px] md:leading-9">
                {f.value}
              </span>
              <span className="mt-1 block text-sm text-text-muted">{f.label}</span>
              <span className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-brand-600 opacity-80 group-hover:opacity-100">
                See the postings →
              </span>
            </button>
          ))}
        </div>
      )}

      {/* Summary */}
      <section className="animate-rise rounded-[var(--radius-card)] border-gradient p-6 shadow-[var(--shadow-card)]">
        <h3 className="flex items-center gap-2 text-xs font-medium uppercase tracking-wide text-brand-600">
          <SparkIcon size={16} /> Summary
        </h3>
        <p className="mt-3 text-lg leading-8 text-text">{brief.summary}</p>
      </section>

      {/* Charts */}
      {charts && (
        <div className="grid gap-6 lg:grid-cols-2">
          {charts.salary ? (
            <ChartCard title="Salary range" caption="Disclosed yearly pay, computed in code" icon={<CoinsIcon size={18} />}>
              <SalaryRange data={charts.salary} onOpen={onEvidence} />
            </ChartCard>
          ) : (
            <ChartCard title="Salary range" icon={<CoinsIcon size={18} />}>
              <p className="text-sm text-text-muted">
                {rec.salary_band_note ?? "Too few postings disclosed pay to show a fair range."}
              </p>
            </ChartCard>
          )}
          {charts.skills.length > 0 && (
            <ChartCard title="Top skills" caption="Share of relevant postings that ask for each" icon={<SparkIcon size={18} />}>
              <SkillBars items={charts.skills} onOpen={onEvidence} />
            </ChartCard>
          )}
          {charts.seniority.length > 0 && (
            <ChartCard title="Experience level" caption="Among postings that state a level" icon={<LayersIcon size={18} />}>
              <MixBar items={charts.seniority} onOpen={onEvidence} noun="postings" />
            </ChartCard>
          )}
          {charts.work_mode.length > 0 && (
            <ChartCard title="Where people work" caption="Among postings that say" icon={<BriefcaseIcon size={18} />}>
              <MixBar items={charts.work_mode} onOpen={onEvidence} noun="postings" />
            </ChartCard>
          )}
          {charts.freshness && (
            <ChartCard title="How fresh the postings are" caption={`${charts.freshness.n_dated} dated postings`} icon={<ClockIcon size={18} />}>
              <Freshness data={charts.freshness} />
            </ChartCard>
          )}
          <ChartCard title="From search to evidence" caption="How the postings were narrowed down" icon={<ChartIcon size={18} />}>
            <Funnel notes={notes} />
          </ChartCard>
          {charts.employers.length > 0 && (
            <ChartCard title="Who is hiring most" caption="Employers with the most relevant postings" icon={<UsersIcon size={18} />}>
              <Employers items={charts.employers} onOpen={onEvidence} />
            </ChartCard>
          )}
        </div>
      )}

      {charts?.seeker && (
        <SeekerPanel data={charts.seeker} skills={charts.skills} onOpen={onEvidence} />
      )}

      {/* Insights */}
      <section className="animate-rise rounded-[var(--radius-card)] border border-border bg-surface p-6 shadow-[var(--shadow-card)]">
        <h3 className="font-display text-xl font-semibold text-ink-navy">What the postings say</h3>
        {brief.insights.length === 0 ? (
          <p className="mt-2 text-sm text-text-muted">
            No matching postings were found, so there are no insights. Try a broader role or a
            bigger area.
          </p>
        ) : (
          <ul className="mt-4 grid gap-3">
            {brief.insights.map((insight) => {
              const dim = DIMENSION[insight.dimension];
              return (
                <li key={insight.id} className="flex gap-4 rounded-2xl bg-bg p-4">
                  <span className={`grid size-10 shrink-0 place-items-center rounded-xl ${dim.tone}`}>
                    {dim.icon}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-semibold uppercase tracking-wide text-text-subtle">
                      {dim.name}
                    </p>
                    <p className="mt-1 leading-6">{insight.finding}</p>
                    <div className="mt-2 flex flex-wrap items-center gap-3">
                      <ConfidenceBadge level={insight.confidence} />
                      <button
                        onClick={() => onEvidence({ title: insight.finding, ids: insight.evidence_ids })}
                        disabled={!insight.evidence_ids.length}
                        className="text-sm font-medium text-brand-600 underline-offset-2 hover:underline disabled:text-text-subtle"
                      >
                        Based on {insight.postings_count} postings
                      </button>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {/* Recommendations */}
      <section className="animate-rise rounded-[var(--radius-card)] border-gradient p-6 shadow-[var(--shadow-card)]">
        <h3 className="font-display text-xl font-semibold text-ink-navy">What I would recommend</h3>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          <div className="rounded-2xl bg-bg p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-text-subtle">Job title</p>
            <p className="mt-2 font-display text-lg font-semibold">{rec.job_title}</p>
          </div>
          <div className="rounded-2xl bg-bg p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-text-subtle">Salary band</p>
            {rec.salary_band ? (
              <>
                <p className="tabular mt-2 font-display text-lg font-semibold">
                  {brief.figures.find((f) => f.id === "salary_band")?.value} a year
                </p>
                <p className="mt-1 text-xs text-text-subtle">The {rec.salary_band.basis}</p>
              </>
            ) : (
              <p className="mt-2 text-sm text-text-muted">
                {rec.salary_band_note ?? "Not enough disclosed salaries."}
              </p>
            )}
          </div>
          <div className="rounded-2xl bg-bg p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-text-subtle">Lead the ad with</p>
            <ul className="mt-2 flex flex-wrap gap-1.5">
              {rec.top_skills.map((skill) => (
                <li key={skill} className="rounded-full bg-lavender-100 px-2.5 py-1 text-sm text-ink-navy">
                  {skill}
                  {skillShare.has(skill) && (
                    <span className="ml-1 text-xs text-text-muted">{percent(skillShare.get(skill) ?? 0)}</span>
                  )}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      {/* Run notes */}
      <details className="group rounded-[var(--radius-card)] border border-border bg-surface p-5 shadow-[var(--shadow-card)]">
        <summary className="flex cursor-pointer list-none items-center justify-between gap-2 font-medium">
          <span className="flex items-center gap-2">
            <InfoIcon size={18} className="text-brand-600" />
            Run notes: questions, searches, assumptions and caveats
          </span>
          <span className="text-sm text-text-subtle group-open:hidden">Show</span>
          <span className="hidden text-sm text-text-subtle group-open:inline">Hide</span>
        </summary>
        <div className="mt-4 grid gap-6 text-sm md:grid-cols-2">
          <div className="space-y-4">
            <div>
              <h4 className="font-medium">Questions asked</h4>
              {notes.questions_and_answers.length > 0 ? (
                <ul className="mt-1 space-y-1">
                  {notes.questions_and_answers.map((qa) => (
                    <li key={qa.question}>
                      <span className="text-text-muted">{qa.question}</span>{" "}
                      <span className="font-medium">{qa.answer}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-1 text-text-muted">The request was clear, so no questions were asked.</p>
              )}
            </div>
            {notes.searches.length > 0 && (
              <div>
                <h4 className="font-medium">Searches</h4>
                <ul className="mt-1 flex flex-wrap gap-1.5">
                  {notes.searches.map((s) => (
                    <li key={s} className="rounded-[var(--radius-chip)] bg-lavender-100 px-2 py-0.5 text-xs text-ink-navy">
                      {s}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {notes.broaden_attempts.length > 0 && (
              <div>
                <h4 className="font-medium">Widened</h4>
                <ul className="mt-1 list-disc space-y-1 pl-5 text-text-muted">
                  {notes.broaden_attempts.map((b) => (
                    <li key={b}>{b}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
          <div className="space-y-4">
            {notes.assumptions.length > 0 && (
              <div>
                <h4 className="font-medium">Assumptions</h4>
                <ul className="mt-1 list-disc space-y-1 pl-5">
                  {notes.assumptions.map((a) => (
                    <li key={a}>{a}</li>
                  ))}
                </ul>
              </div>
            )}
            {notes.issues.length > 0 && (
              <div>
                <h4 className="font-medium">Caveats</h4>
                <ul className="mt-1 space-y-1.5">
                  {notes.issues.map((issue) => (
                    <li key={issue} className="flex gap-2 text-text-muted">
                      <InfoIcon size={16} className="mt-0.5 shrink-0" />
                      {issue}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      </details>

      <div className="flex flex-wrap justify-end gap-2">
        <button
          onClick={() => download(`${name}.json`, JSON.stringify(brief, null, 2), "application/json")}
          className="inline-flex items-center gap-2 rounded-[var(--radius-btn)] border border-text bg-surface px-4 py-2 text-sm"
        >
          <DownloadIcon size={16} /> Download JSON
        </button>
        {markdown && (
          <button
            onClick={() => download(`${name}.md`, markdown, "text/markdown")}
            className="bg-cta inline-flex items-center gap-2 rounded-[var(--radius-btn)] px-4 py-2 text-sm font-medium text-white"
          >
            <DownloadIcon size={16} /> Download Markdown
          </button>
        )}
      </div>
    </article>
  );
}

/** The plain explanation shown when a run stops before a brief. */
export function StopNotice({ markdown }: { markdown: string | null }) {
  const lines = (markdown ?? "The run stopped before a brief could be written.")
    .split("\n")
    .map((line) => line.replace(/\*\*|_/g, "").trim())
    .filter(Boolean);
  return (
    <section className="animate-rise rounded-[var(--radius-card)] border border-border bg-surface p-6 shadow-[var(--shadow-card)]">
      <span className="grid size-10 place-items-center rounded-xl bg-med-bg text-med-fg">
        <InfoIcon />
      </span>
      {lines.map((line, i) =>
        line.startsWith("#") ? (
          <h2 key={i} className="mt-4 font-display text-lg font-semibold">
            {line.replace(/^#+\s*/, "")}
          </h2>
        ) : line.startsWith("- ") ? (
          <p key={i} className="pl-4 text-sm text-text-muted">
            • {line.slice(2)}
          </p>
        ) : (
          <p key={i} className="mt-1 text-sm">
            {line}
          </p>
        ),
      )}
    </section>
  );
}
