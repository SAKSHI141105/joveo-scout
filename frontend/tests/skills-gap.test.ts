import { describe, expect, it } from "vitest";
import { normalizeSkill, parseSkills, skillsGap } from "../lib/skills-gap";
import type { CountItem } from "../lib/types";

const item = (name: string, count: number): CountItem => ({
  name,
  count,
  share: count / 10,
  evidence_ids: [],
});

describe("skills gap", () => {
  it("merges spellings", () => {
    expect(normalizeSkill("  MS  Excel ")).toBe("excel");
    expect(normalizeSkill("Postgres")).toBe("postgresql");
    expect(normalizeSkill("PowerBI")).toBe("power bi");
  });

  it("parses a pasted list once per skill", () => {
    expect(parseSkills("Python, SQL\nexcel; MS Excel • Tableau")).toEqual([
      "Python",
      "SQL",
      "excel",
      "Tableau",
    ]);
  });

  it("splits market skills into have and learn, keeping the market order", () => {
    const market = [item("SQL", 8), item("Excel", 6), item("Power BI", 4), item("Python", 3)];
    const gap = skillsGap(market, ["python", "MS Excel"]);
    expect(gap.have.map((i) => i.name)).toEqual(["Excel", "Python"]);
    expect(gap.learn.map((i) => i.name)).toEqual(["SQL", "Power BI"]);
    expect(gap.coverage).toBe(0.5);
  });

  it("handles no market skills", () => {
    expect(skillsGap([], ["SQL"]).coverage).toBe(0);
  });
});
