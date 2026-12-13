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
