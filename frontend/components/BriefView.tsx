"use client";

import { ConfidenceBadge, OutlookPill } from "./Badges";
import type { EvidenceRequest } from "./EvidenceDrawer";
import type { MarketBrief } from "@/lib/types";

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

const SECTION = "text-xs font-medium uppercase tracking-wide text-text-subtle";

export function BriefView({ brief, markdown, onEvidence }: Props) {
  const { recommendations: rec, hiring_outlook: outlook, run_notes: notes } = brief;
  const name = slug(`${brief.role}-${brief.location}`);
  const generated = new Date(brief.generated_at).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });

  return (
    <article className="animate-rise rounded-[var(--radius-card)] bg-surface shadow-[var(--shadow-card)]">
      <header className="flex flex-wrap items-start justify-between gap-4 border-b border-border p-6">
        <div>
          <h2 className="font-display text-2xl font-semibold text-ink-navy md:text-[28px] md:leading-9">
            {brief.role}, {brief.location}
          </h2>
          <p className="mt-1 text-sm text-text-subtle">
            {brief.demo ? "From made-up demo postings" : "From live job postings"}, {generated}
          </p>
          {brief.demo && (
            <p className="mt-2 inline-block rounded-full bg-med-bg px-3 py-1 text-xs font-medium text-med-fg">
              Demo data, not real postings
            </p>
          )}
        </div>
        <div className="max-w-sm text-right">
          <OutlookPill label={outlook.label} />
          <p className="mt-2 text-sm text-text-muted">{outlook.reason}</p>
          <p className="mt-1 text-xs text-text-subtle">
            Based on demand only: ads show how many employers are hiring, not how many people are
            free. <ConfidenceBadge level={outlook.confidence} />
          </p>
        </div>
      </header>

      {brief.figures.length > 0 && (
        <div className="grid grid-cols-2 gap-px border-b border-border bg-border lg:grid-cols-4">
          {brief.figures.map((f) => (
            <button
              key={f.id}
              onClick={() => onEvidence({ title: `${f.value} ${f.label}`, ids: f.evidence_ids })}
              aria-label={`${f.value} ${f.label}, ${f.confidence} confidence, show evidence`}
              className="bg-surface p-5 text-left transition-colors duration-150 hover:bg-lavender-100/40"
            >
              <span className="tabular block font-display text-2xl font-semibold md:text-[28px]">
                {f.value}
              </span>
              <span className="mt-1 block text-sm text-text-muted">{f.label}</span>
              <span className="mt-2 block">
                <ConfidenceBadge level={f.confidence} />
              </span>
            </button>
          ))}
        </div>
      )}

      <div className="space-y-8 p-6">
        <section>
          <h3 className={SECTION}>Summary</h3>
          <p className="mt-2 text-base leading-7">{brief.summary}</p>
        </section>

        <section>
          <h3 className={SECTION}>Insights</h3>
          {brief.insights.length === 0 ? (
            <p className="mt-2 text-sm text-text-muted">
              No matching postings were found, so there are no insights. Try a broader role or a
              bigger area.
            </p>
          ) : (
            <ul className="mt-3 space-y-3">
              {brief.insights.map((insight) => (
                <li key={insight.id} className="flex flex-col gap-2 md:flex-row md:items-start md:justify-between">
                  <p className="leading-6">{insight.finding}</p>
                  <div className="flex shrink-0 items-center gap-2">
                    <ConfidenceBadge level={insight.confidence} />
                    <button
                      onClick={() =>
                        onEvidence({ title: insight.finding, ids: insight.evidence_ids })
                      }
                      disabled={!insight.evidence_ids.length}
                      className="whitespace-nowrap text-sm text-brand-600 underline-offset-2 hover:underline disabled:text-text-subtle"
                    >
                      Based on {insight.postings_count} postings
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h3 className={SECTION}>Recommendations</h3>
          <dl className="mt-3 grid gap-x-6 gap-y-3 text-sm md:grid-cols-[auto_1fr]">
            <dt className="text-text-subtle">Job title</dt>
            <dd className="font-medium">{rec.job_title}</dd>
            <dt className="text-text-subtle">Salary band</dt>
            <dd>
              {rec.salary_band ? (
                <>
                  <span className="font-medium">
                    {brief.figures.find((f) => f.id === "salary_band")?.value} a year
                  </span>
                  <span className="text-text-muted">, the {rec.salary_band.basis}</span>
                </>
              ) : (
                <span className="text-text-muted">{rec.salary_band_note ?? "Not enough disclosed salaries."}</span>
              )}
            </dd>
            <dt className="text-text-subtle">Lead the ad with</dt>
            <dd>
              <ul className="flex flex-wrap gap-2">
                {rec.top_skills.map((skill) => (
                  <li key={skill} className="rounded-[var(--radius-chip)] bg-lavender-100 px-2.5 py-1 text-ink-navy">
                    {skill}
                  </li>
                ))}
              </ul>
            </dd>
          </dl>
        </section>

        <details className="group rounded-[var(--radius-input)] border border-border p-4">
          <summary className="cursor-pointer text-sm font-medium">
            Run notes: questions, counts, assumptions and caveats
          </summary>
          <div className="mt-4 space-y-4 text-sm">
            {notes.questions_and_answers.length > 0 ? (
              <ul className="space-y-1">
                {notes.questions_and_answers.map((qa) => (
                  <li key={qa.question}>
                    <span className="text-text-muted">{qa.question}</span> {qa.answer}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-text-muted">The request was clear, so no questions were asked.</p>
            )}
            <p className="tabular text-text-muted">
              Fetched {notes.postings_fetched}, unique {notes.postings_unique}, analysed{" "}
              {notes.postings_analysed}, relevant {notes.postings_relevant}.
            </p>
            {notes.searches.length > 0 && <p>Searches: {notes.searches.join("; ")}</p>}
            {notes.broaden_attempts.length > 0 && <p>Widened: {notes.broaden_attempts.join("; ")}</p>}
            {notes.assumptions.length > 0 && (
              <ul className="list-disc space-y-1 pl-5">
                {notes.assumptions.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            )}
            {notes.issues.length > 0 && (
              <ul className="space-y-1">
                {notes.issues.map((issue) => (
                  <li key={issue} className="flex gap-2 text-text-muted">
                    <span aria-hidden="true">ⓘ</span>
                    {issue}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </details>

        <div className="flex flex-wrap justify-end gap-2">
          <button
            onClick={() => download(`${name}.json`, JSON.stringify(brief, null, 2), "application/json")}
            className="rounded-[var(--radius-btn)] border border-text px-4 py-2 text-sm"
          >
            Download JSON
          </button>
          {markdown && (
            <button
              onClick={() => download(`${name}.md`, markdown, "text/markdown")}
              className="rounded-[var(--radius-btn)] border border-text px-4 py-2 text-sm"
            >
              Download Markdown
            </button>
          )}
        </div>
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
    <section className="animate-rise rounded-[var(--radius-card)] bg-surface p-6 shadow-[var(--shadow-card)]">
      {lines.map((line, i) =>
        line.startsWith("#") ? (
          <h2 key={i} className="mt-4 font-display text-lg font-semibold first:mt-0">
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
