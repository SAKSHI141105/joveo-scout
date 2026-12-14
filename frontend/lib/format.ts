// Display helpers for the evidence drawer. Brief figures come pre-formatted from the backend.

export function postedAgo(iso: string | null, now: Date = new Date()): string {
  if (!iso) return "date not given";
  const days = Math.floor((now.getTime() - new Date(iso).getTime()) / 86_400_000);
  if (Number.isNaN(days)) return "date not given";
  if (days <= 0) return "posted today";
  if (days === 1) return "posted yesterday";
  return `posted ${days} days ago`;
}

export function salaryText(min: number | null, max: number | null, currency: string): string {
  if (min == null && max == null) return "";
  const fmt = (n: number) =>
    new Intl.NumberFormat(currency === "INR" ? "en-IN" : "en", {
      style: currency ? "currency" : "decimal",
      currency: currency || undefined,
      maximumFractionDigits: 0,
    }).format(n);
  if (min != null && max != null && min !== max) return `${fmt(min)} to ${fmt(max)}`;
  return fmt((min ?? max) as number);
}

/** Only http(s) links from the job board are shown as links. */
export function safeUrl(url: string): string | null {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.href : null;
  } catch {
    return null;
  }
}

/** A short money label for charts: lakh for rupees, K or M elsewhere. */
export function compactMoney(n: number, currency: string): string {
  if (currency === "INR") {
    if (n >= 1e7) return `₹${trim(n / 1e7)} Cr`;
    if (n >= 1e5) return `₹${trim(n / 1e5)}L`;
  }
  try {
    return new Intl.NumberFormat("en", {
      style: currency ? "currency" : "decimal",
      currency: currency || undefined,
      notation: "compact",
      minimumFractionDigits: 0,
      maximumFractionDigits: 1,
    }).format(n);
  } catch {
    return `${currency} ${Math.round(n)}`.trim();
  }
}

function trim(n: number): string {
  return n.toFixed(1).replace(/\.0$/, "");
}

export function percent(share: number): string {
  return `${Math.round(share * 100)}%`;
}

/** "senior" becomes "Senior", "on_site" becomes "On site". */
export function label(text: string): string {
  const clean = text.replace(/[_-]+/g, " ").trim();
  return clean.charAt(0).toUpperCase() + clean.slice(1);
}

/** Time spent so far, as "12s" or "3m 05s". */
export function elapsedText(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  return `${m}m ${String(s % 60).padStart(2, "0")}s`;
}

// After this long on one step, the waiting view says the step is likely waiting out a limit.
export const SLOW_STEP_SECONDS = 40;

/** The plain note under the timer. It changes once a step runs long, which on free tiers means a retry. */
export function waitingNote(stepSeconds: number): string {
  if (stepSeconds >= SLOW_STEP_SECONDS) {
    return "This step is taking longer, usually because the free AI service asked us to slow down. It retries on its own, so there is nothing to do but wait.";
  }
  return "Free AI services can take a few minutes for a full run. Each step shows here as it finishes.";
}
