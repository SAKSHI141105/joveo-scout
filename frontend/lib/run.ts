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

export type StageStatus = "done" | "active" | "waiting" | "pending" | "failed";

export interface Stage {
  id: string;
  label: string;
  hint: string;
  status: StageStatus;
}

// The run's big stages, in order. Each graph node belongs to one.
export const STAGES: { id: string; label: string; hint: string; nodes: string[] }[] = [
  {
    id: "understand",
    label: "Understand the request",
    hint: "Reads the role and place, and asks if something is unclear",
    nodes: ["intake_parse", "clarity_check", "ask_user"],
  },
  {
    id: "plan",
    label: "Plan the search",
    hint: "Picks title variants, place and date range",
    nodes: ["plan_search", "approve_plan"],
  },
  {
    id: "search",
    label: "Search job postings",
    hint: "The agent calls the jobs search tool and removes duplicates",
    nodes: ["fetch_agent", "tools", "dedupe_and_filter", "sufficiency_check", "broaden_search"],
  },
  {
    id: "analyse",
    label: "Analyse postings",
    hint: "Reads postings in parallel batches, then computes every figure in code",
    nodes: ["analyse_batch", "merge_analysis", "compute_stats"],
  },
  {
    id: "write",
    label: "Write and check the brief",
    hint: "Wording is checked so that no number is made up",
    nodes: ["write_brief", "validate_brief", "finalize"],
  },
];

// Nodes after which the run moves on to the next stage.
const STAGE_ENDS = new Set([
  "clarity_check",
  "plan_search",
  "approve_plan",
  "sufficiency_check",
  "compute_stats",
  "finalize",
]);

const STAGE_OF = new Map(STAGES.flatMap((s, i) => s.nodes.map((n) => [n, i] as const)));

/** Where each stage stands, from the steps seen so far and the run's phase. */
export function stages(state: RunState): Stage[] {
  let reached = -1;
  for (const step of state.steps) reached = Math.max(reached, STAGE_OF.get(step.node) ?? -1);
  const finished = state.phase === "done" || state.phase === "stopped";
  const pausedAt =
    state.phase === "paused" ? (state.interrupt?.value.type === "plan" ? 1 : 0) : null;
  // The stage under way: the one after the last finished node, unless that node ended its stage.
  let current = Math.max(reached, 0);
  const last = state.steps[state.steps.length - 1]?.node;
  const lastStage = last === undefined ? undefined : STAGE_OF.get(last);
  if (lastStage !== undefined && last !== undefined && STAGE_ENDS.has(last)) {
    current = Math.min(lastStage + 1, STAGES.length - 1);
  }
  if (pausedAt !== null) current = pausedAt;

  return STAGES.map((s, i) => {
    let status: StageStatus;
    if (finished) status = i <= reached || state.phase === "done" ? "done" : "pending";
    else if (i < current) status = "done";
    else if (i === current) {
      if (state.phase === "error") status = "failed";
      else if (pausedAt !== null) status = "waiting";
      else status = state.phase === "running" ? "active" : "pending";
    } else status = "pending";
    return { id: s.id, label: s.label, hint: s.hint, status };
  });
}

/** Share of stages done, for the progress bar. */
export function progress(list: Stage[]): number {
  const done = list.filter((s) => s.status === "done").length;
  return Math.round((done / list.length) * 100);
}
