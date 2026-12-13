// Compares the skills a person has with the skills the postings ask for. Pure functions, so
// the result only reorders what the brief already counted; it adds no numbers of its own.

import type { CountItem } from "./types";

// Common spellings of the same skill, keyed by their plain form. Kept short on purpose.
const ALIASES: Record<string, string> = {
  "ms excel": "excel",
  "microsoft excel": "excel",
  "advanced excel": "excel",
  powerbi: "power bi",
  "microsoft power bi": "power bi",
  postgres: "postgresql",
  "postgre sql": "postgresql",
  js: "javascript",
  ts: "typescript",
  "node": "node.js",
  nodejs: "node.js",
  reactjs: "react",
  "react.js": "react",
  py: "python",
  ml: "machine learning",
  "amazon web services": "aws",
  "google cloud": "gcp",
  "google cloud platform": "gcp",
  "communication skills": "communication",
};

/** Lower case, single spaces, no trailing dots, common aliases merged. */
export function normalizeSkill(text: string): string {
  const plain = text.toLowerCase().replace(/\s+/g, " ").trim().replace(/\.$/, "");
  return ALIASES[plain] ?? plain;
}

/** Splits a pasted list on commas, semicolons, new lines and bullets. */
export function parseSkills(text: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const part of text.split(/[,;\n•|]+/)) {
    const name = part.trim();
    const key = normalizeSkill(name);
    if (key && !seen.has(key)) {
      seen.add(key);
      out.push(name);
    }
  }
  return out;
}

export interface SkillsGap {
  have: CountItem[];
  learn: CountItem[];
  /** Share of the listed market skills the person already has, by count of skills. */
  coverage: number;
}

/** Splits the market's top skills into ones the person has and ones to learn, most asked first. */
export function skillsGap(market: CountItem[], mine: string[]): SkillsGap {
  const owned = new Set(mine.map(normalizeSkill));
  const have: CountItem[] = [];
  const learn: CountItem[] = [];
  for (const item of market) {
    (owned.has(normalizeSkill(item.name)) ? have : learn).push(item);
  }
  return { have, learn, coverage: market.length ? have.length / market.length : 0 };
}
