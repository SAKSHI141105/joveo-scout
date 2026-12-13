import { describe, expect, it } from "vitest";
import { initialState, progress, reducer, stages, type RunState } from "../lib/run";
import type { ScoutEvent } from "../lib/types";

function play(events: ScoutEvent[]): RunState {
  let state = reducer(initialState, { type: "start", request: "Engineer, Texas" });
  for (const event of events) state = reducer(state, { type: "event", event });
  return state;
}

const node = (name: string): ScoutEvent => ({
  event: "node_finished",
  data: { node: name, summary: "" },
});

describe("stages", () => {
  it("starts with the first stage under way", () => {
    expect(stages(play([])).map((s) => s.status)).toEqual([
      "active",
      "pending",
      "pending",
      "pending",
      "pending",
    ]);
  });

  it("waits on the plan stage at plan approval", () => {
    const state = play([
      node("intake_parse"),
      node("clarity_check"),
      node("plan_search"),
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
    expect(stages(state).map((s) => s.status)).toEqual([
      "done",
      "waiting",
      "pending",
      "pending",
      "pending",
    ]);
  });

  it("moves to analysis after the sufficiency check and marks all done at the end", () => {
    const mid = play([node("intake_parse"), node("clarity_check"), node("plan_search"), node("tools"), node("sufficiency_check")]);
    expect(stages(mid)[3].status).toBe("active");
    expect(progress(stages(mid))).toBe(60);
    const end = reducer(mid, {
      type: "event",
      event: { event: "done", data: { status: "done", brief: null, markdown: null } },
    });
    expect(stages(end).every((s) => s.status === "done")).toBe(true);
  });

  it("marks the current stage failed on an error", () => {
    const state = reducer(play([node("intake_parse")]), { type: "fail", message: "x" });
    expect(stages(state)[0].status).toBe("failed");
  });
});
