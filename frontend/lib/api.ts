// Calls to the backend API. The base URL comes from NEXT_PUBLIC_API_URL.

import { readEvents } from "./sse";
import type { Posting, ScoutEvent } from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(
  /\/$/,
  "",
);

export class ApiError extends Error {}

async function detail(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body?.detail === "string") return body.detail;
  } catch {
    // not JSON
  }
  return `The server answered ${response.status}.`;
}

async function stream(
  path: string,
  body: unknown,
  onEvent: (event: ScoutEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_URL}${path}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok) throw new ApiError(await detail(response));
  await readEvents(response, onEvent);
}

export function startRun(
  request: string,
  options: { userId?: string; requirePlanApproval?: boolean },
  onEvent: (event: ScoutEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  return stream(
    "/api/runs",
    {
      request,
      user_id: options.userId,
      require_plan_approval: options.requirePlanApproval ?? false,
    },
    onEvent,
    signal,
  );
}

export function resumeRun(
  threadId: string,
  body: { resume?: unknown; interrupt_id?: string },
  onEvent: (event: ScoutEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  return stream(`/api/runs/${encodeURIComponent(threadId)}/resume`, body, onEvent, signal);
}

export async function getPostings(threadId: string, ids: string[]): Promise<Posting[]> {
  const query = new URLSearchParams({ ids: ids.slice(0, 200).join(",") });
  const response = await fetch(
    `${API_URL}/api/runs/${encodeURIComponent(threadId)}/postings?${query}`,
  );
  if (!response.ok) throw new ApiError(await detail(response));
  return response.json();
}

export async function isDemo(): Promise<boolean> {
  const response = await fetch(`${API_URL}/api/health`);
  if (!response.ok) return false;
  return Boolean((await response.json()).demo);
}

export async function getCurrency(userId: string): Promise<string | null> {
  const response = await fetch(`${API_URL}/api/users/${encodeURIComponent(userId)}/preferences`);
  if (!response.ok) return null;
  return (await response.json()).currency ?? null;
}

export async function setCurrency(userId: string, currency: string | null): Promise<void> {
  const response = await fetch(`${API_URL}/api/users/${encodeURIComponent(userId)}/preferences`, {
    method: "PUT",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ currency }),
  });
  if (!response.ok) throw new ApiError(await detail(response));
}
