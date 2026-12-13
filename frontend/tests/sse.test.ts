import { describe, expect, it } from "vitest";
import { SseParser, parseBlock } from "../lib/sse";

describe("SseParser", () => {
  it("joins events split across chunks", () => {
    const parser = new SseParser();
    expect(parser.push('event: run_started\ndata: {"thread_')).toEqual([]);
    const events = parser.push('id":"abc"}\n\nevent: heartbeat\ndata: {}\n\n');
    expect(events).toEqual([
      { event: "run_started", data: { thread_id: "abc" } },
      { event: "heartbeat", data: {} },
    ]);
  });

  it("handles CRLF line endings", () => {
    const events = new SseParser().push('event: error\r\ndata: {"message":"x"}\r\n\r\n');
    expect(events).toEqual([{ event: "error", data: { message: "x" } }]);
  });

  it("skips comments, empty data and bad JSON", () => {
    expect(parseBlock(": keep alive")).toBeNull();
    expect(parseBlock("event: done")).toBeNull();
    expect(parseBlock("event: done\ndata: {nope")).toBeNull();
  });

  it("keeps a colon inside the data", () => {
    expect(parseBlock('event: node_finished\ndata: {"node":"a","summary":"b: c"}')).toEqual({
      event: "node_finished",
      data: { node: "a", summary: "b: c" },
    });
  });
});
