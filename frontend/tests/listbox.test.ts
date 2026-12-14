import { describe, expect, it } from "vitest";
import { moveIndex } from "../lib/listbox";

describe("moveIndex", () => {
  it("moves down and up within the list", () => {
    expect(moveIndex(0, "ArrowDown", 3)).toBe(1);
    expect(moveIndex(2, "ArrowDown", 3)).toBe(2);
    expect(moveIndex(1, "ArrowUp", 3)).toBe(0);
    expect(moveIndex(0, "ArrowUp", 3)).toBe(0);
  });
  it("jumps to the ends", () => {
    expect(moveIndex(1, "Home", 5)).toBe(0);
    expect(moveIndex(1, "End", 5)).toBe(4);
  });
  it("ignores other keys and empty lists", () => {
    expect(moveIndex(1, "a", 3)).toBeNull();
    expect(moveIndex(0, "ArrowDown", 0)).toBeNull();
  });
});
