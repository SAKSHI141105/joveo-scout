import { describe, expect, it } from "vitest";
import { activeLabel, initialState, reducer, type RunState } from "../lib/run";
import type { ScoutEvent } from "../lib/types";

function play(events: ScoutEvent[], start: RunState = initialState): RunState {
  let state = reducer(start, { type: "start", request: "Engineer, Texas" });
  for (const event of events) state = reducer(state, { type: "event", event });
  return state;
}

describe("run reducer", () => {
  it("pauses on questions and records the thread", () => {
    const state = play([
      { event: "run_started", data: { thread_id: "t1" } },
      { event: "node_finished", data: { node: "intake_parse", summary: "Read it." } },
      {
        event: "interrupt",
        data: { id: "i1", value: { type: "clarify", round: 1, questions: [] } },
      },
    ]);
    expect(state.phase).toBe("paused");
    expect(state.threadId).toBe("t1");
    expect(state.steps.map((s) => s.label)).toEqual(["Reading your request"]);
    expect(activeLabel(state)).toBe("Waiting for your answers");
  });

  it("merges repeated searches and batches, hides internal steps", () => {
    const state = play([
      { event: "node_finished", data: { node: "fetch_agent", summary: "" } },
      { event: "tool_call", data: { name: "search_jobs", args: { what: "SWE", where: "Austin" } } },
      { event: "node_finished", data: { node: "tools", summary: "10 back" } },
      { event: "node_finished", data: { node: "fetch_agent", summary: "" } },
      { event: "node_finished", data: { node: "tools", summary: "20 back" } },
      { event: "node_finished", data: { node: "analyse_batch", summary: "a" } },
      { event: "node_finished", data: { node: "analyse_batch", summary: "b" } },
    ]);
    expect(state.steps.map((s) => s.label)).toEqual([
      "Searching Adzuna (2 rounds)",
      "Analysing postings (2 batches)",
    ]);
    expect(state.searches).toEqual(["SWE in Austin"]);
  });

  it("finishes with the brief or a stop", () => {
    const done = play([
      { event: "done", data: { status: "stopped", brief: null, markdown: "# Stopped" } },
    ]);
    expect(done.phase).toBe("stopped");
    expect(done.markdown).toBe("# Stopped");
    expect(activeLabel(done)).toBeNull();
  });

  it("keeps the thread on error so the run can be retried", () => {
    const failed = play([
      { event: "run_started", data: { thread_id: "t9" } },
      { event: "error", data: { message: "The run failed: RuntimeError." } },
    ]);
    expect(failed.phase).toBe("error");
    expect(failed.threadId).toBe("t9");
    const resumed = reducer(failed, { type: "resume" });
    expect(resumed.phase).toBe("running");
    expect(resumed.error).toBeNull();
    expect(resumed.threadId).toBe("t9");
  });

  it("shows the plan wait", () => {
    const state = play([
      {
        event: "interrupt",
        data: {
          id: "p",
          value: {
            type: "plan",
            attempt: 1,
            problem: null,
            plan: {
              title_variants: ["SWE"],
              location: "Austin",
              country_code: "us",
              max_days_old: 60,
              target_postings: 150,
            },
          },
        },
      },
    ]);
    expect(activeLabel(state)).toBe("Waiting for your OK on the search plan");
  });
});
