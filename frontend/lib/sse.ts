// Reads server-sent events from a fetch response. EventSource only does GET, and a run
// starts with a POST, so we parse the stream ourselves.

import type { ScoutEvent } from "./types";

export class SseParser {
  private buffer = "";

  /** Feed raw text; returns every complete event it now holds. */
  push(text: string): ScoutEvent[] {
    this.buffer += text.replace(/\r\n/g, "\n");
    const events: ScoutEvent[] = [];
    let end = this.buffer.indexOf("\n\n");
    while (end !== -1) {
      const block = this.buffer.slice(0, end);
      this.buffer = this.buffer.slice(end + 2);
      const parsed = parseBlock(block);
      if (parsed) events.push(parsed);
      end = this.buffer.indexOf("\n\n");
    }
    return events;
  }
}

export function parseBlock(block: string): ScoutEvent | null {
  let event = "message";
  const data: string[] = [];
  for (const line of block.split("\n")) {
    if (!line || line.startsWith(":")) continue;
    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    const value = colon === -1 ? "" : line.slice(colon + 1).replace(/^ /, "");
    if (field === "event") event = value;
    else if (field === "data") data.push(value);
  }
  if (!data.length) return null;
  try {
    return { event, data: JSON.parse(data.join("\n")) } as ScoutEvent;
  } catch {
    return null;
  }
}

export async function readEvents(
  response: Response,
  onEvent: (event: ScoutEvent) => void,
): Promise<void> {
  if (!response.body) throw new Error("The server sent no stream.");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  const parser = new SseParser();
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    for (const event of parser.push(value)) onEvent(event);
  }
}
