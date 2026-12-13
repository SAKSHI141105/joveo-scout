import type { Confidence, OutlookLabel } from "@/lib/types";

const CONFIDENCE_STYLE: Record<Confidence, string> = {
  High: "bg-high-bg text-high-fg",
  Medium: "bg-med-bg text-med-fg",
  Low: "bg-low-bg text-low-fg",
};

const CONFIDENCE_HELP: Record<Confidence, string> = {
  High: "30 or more postings, and the signal is consistent",
  Medium: "10 to 29 postings, or 30 or more with a mixed signal",
  Low: "fewer than 10 postings",
};

const CONFIDENCE_ICON: Record<Confidence, string> = { High: "●●●", Medium: "●●○", Low: "●○○" };

export function ConfidenceBadge({ level }: { level: Confidence }) {
  return (
    <span
      title={`${level} confidence: ${CONFIDENCE_HELP[level]}`}
      className={`inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium tracking-wide ${CONFIDENCE_STYLE[level]}`}
    >
      <span aria-hidden="true" className="text-[8px] tracking-tighter">
        {CONFIDENCE_ICON[level]}
      </span>
      {level}
      <span className="sr-only"> confidence: {CONFIDENCE_HELP[level]}</span>
    </span>
  );
}

const OUTLOOK_STYLE: Record<OutlookLabel, string> = {
  Favourable: "bg-high-bg text-high-fg",
  Competitive: "bg-med-bg text-med-fg",
  "Hard to fill": "bg-hard-bg text-hard-fg",
};

const OUTLOOK_ICON: Record<OutlookLabel, string> = {
  Favourable: "↗",
  Competitive: "⇄",
  "Hard to fill": "!",
};

export function OutlookPill({ label }: { label: OutlookLabel }) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full px-4 py-1.5 text-sm font-semibold ${OUTLOOK_STYLE[label]}`}
    >
      <span aria-hidden="true">{OUTLOOK_ICON[label]}</span>
      {label}
    </span>
  );
}
