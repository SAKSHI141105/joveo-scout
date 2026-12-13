// The state of one run in the UI, driven by the server's events. Pure, so it is easy to test.

import type { InterruptPayload, MarketBrief, ScoutEvent } from "./types";

export type Phase = "idle" | "running" | "paused" | "done" | "stopped" | "error";

export interface Step {
  node: string;
  label: string;
  detail: string;
  count: number;
}

export interface RunState {
  phase: Phase;
  request: string;
  threadId: string | null;
  steps: Step[];
  searches: string[];
  interrupt: { id: string; value: InterruptPayload } | null;
  brief: MarketBrief | null;
  markdown: string | null;
  error: string | null;
}

export type Action =
  | { type: "start"; request: string }
  | { type: "resume" }
  | { type: "event"; event: ScoutEvent }
  | { type: "fail"; message: string }
  | { type: "reset" };

export const NODE_LABEL: Record<string, string> = {
  intake_parse: "Reading your request",
  clarity_check: "Checking what's unclear",
  ask_user: "Got your answers",
  plan_search: "Planning the search",
  approve_plan: "Search plan confirmed",
  tools: "Searching Adzuna",
  dedupe_and_filter: "Removing duplicates",
  sufficiency_check: "Checking if we have enough",
  broaden_search: "Searching more broadly",
  analyse_batch: "Analysing postings",
  merge_analysis: "Combining the analysis",
  compute_stats: "Crunching the numbers",
  write_brief: "Writing the brief",
  validate_brief: "Checking every number in the wording",
  finalize: "Brief ready",
};

// Steps that repeat and read better as one row with a count.
const MERGED = new Set(["tools", "analyse_batch"]);
// Internal steps with nothing to tell the user.
const HIDDEN = new Set(["fetch_agent"]);

export const initialState: RunState = {
  phase: "idle",
  request: "",
  threadId: null,
  steps: [],
  searches: [],
  interrupt: null,
  brief: null,
  markdown: null,
  error: null,
};

function addStep(steps: Step[], node: string, summary: string): Step[] {
  if (HIDDEN.has(node)) return steps;
  const last = steps[steps.length - 1];
  if (last && last.node === node && MERGED.has(node)) {
    const count = last.count + 1;
    const label = `${NODE_LABEL[node] ?? node} (${count} ${node === "tools" ? "rounds" : "batches"})`;
    return [...steps.slice(0, -1), { ...last, label, detail: summary, count }];
  }
  return [...steps, { node, label: NODE_LABEL[node] ?? node, detail: summary, count: 1 }];
}

function describeSearch(args: Record<string, unknown>): string {
  const what = String(args.what ?? "").trim();
  const where = String(args.where ?? "").trim();
  return where ? `${what} in ${where}` : what;
}

function onEvent(state: RunState, event: ScoutEvent): RunState {
  switch (event.event) {
    case "run_started":
      return { ...state, threadId: event.data.thread_id };
    case "node_finished":
      return { ...state, steps: addStep(state.steps, event.data.node, event.data.summary) };
    case "tool_call":
      return { ...state, searches: [...state.searches, describeSearch(event.data.args)] };
    case "interrupt":
      return { ...state, phase: "paused", interrupt: event.data };
    case "done":
      return {
        ...state,
        phase: event.data.status === "stopped" ? "stopped" : "done",
        interrupt: null,
        brief: event.data.brief,
        markdown: event.data.markdown,
      };
    case "error":
      return { ...state, phase: "error", error: event.data.message };
    default:
      return state;
  }
}

export function reducer(state: RunState, action: Action): RunState {
  switch (action.type) {
    case "start":
      return { ...initialState, phase: "running", request: action.request };
    case "resume":
      return { ...state, phase: "running", interrupt: null, error: null };
    case "event":
      return onEvent(state, action.event);
    case "fail":
      return { ...state, phase: "error", error: action.message };
    case "reset":
      return initialState;
  }
}

/** What the timeline shows as the step under way, or null when nothing is moving. */
export function activeLabel(state: RunState): string | null {
  if (state.phase === "paused") {
    return state.interrupt?.value.type === "plan"
      ? "Waiting for your OK on the search plan"
      : "Waiting for your answers";
  }
  if (state.phase !== "running") return null;
  return state.steps.length ? "Working on the next step" : "Starting the run";
}
