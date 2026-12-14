"use client";

// Small visual effects written for this app, in the spirit of React Bits (spotlight cards,
// count-up numbers, shiny text). They are our own code, so there is no extra dependency or
// licence to track. Each one respects prefers-reduced-motion.

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { MoonIcon, SunIcon } from "./Icons";

const MOTION = "(prefers-reduced-motion: reduce)";

function subscribeMotion(cb: () => void) {
  const media = window.matchMedia(MOTION);
  media.addEventListener("change", cb);
  return () => media.removeEventListener("change", cb);
}

export function useReducedMotion(): boolean {
  return useSyncExternalStore(
    subscribeMotion,
    () => window.matchMedia(MOTION).matches,
    () => true,
  );
}

/** A card with a soft light that follows the pointer. */
export function SpotlightCard({
  className = "",
  children,
  ...rest
}: React.HTMLAttributes<HTMLDivElement>) {
  const ref = useRef<HTMLDivElement>(null);
  return (
    <div
      ref={ref}
      onPointerMove={(e) => {
        const el = ref.current;
        if (!el) return;
        const box = el.getBoundingClientRect();
        el.style.setProperty("--x", `${e.clientX - box.left}px`);
        el.style.setProperty("--y", `${e.clientY - box.top}px`);
      }}
      className={`spotlight ${className}`}
      {...rest}
    >
      {children}
    </div>
  );
}

/**
 * Counts up to a number once, then shows the exact value. The final text is always the
 * formatted value the code computed, so the effect never changes a number.
 */
export function CountUp({
  value,
  format,
  durationMs = 900,
}: {
  value: number;
  format: (n: number) => string;
  durationMs?: number;
}) {
  const reduced = useReducedMotion();
  const [shown, setShown] = useState<number | null>(null);
  useEffect(() => {
    if (reduced) return;
    let frame = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs);
      const eased = 1 - (1 - t) ** 3;
      setShown(t < 1 ? value * eased : null);
      if (t < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value, durationMs, reduced]);
  return (
    <span className="tabular" aria-label={format(value)}>
      <span aria-hidden="true">{format(shown ?? value)}</span>
    </span>
  );
}

type Theme = "light" | "dark";

function readTheme(): Theme {
  return document.documentElement.dataset.theme === "dark" ? "dark" : "light";
}

const listeners = new Set<() => void>();

function subscribeTheme(cb: () => void) {
  listeners.add(cb);
  return () => listeners.delete(cb);
}

/** Switches between the light and dark themes and remembers the choice in this browser. */
export function ThemeToggle() {
  const theme = useSyncExternalStore(subscribeTheme, readTheme, () => "light" as Theme);
  const next: Theme = theme === "dark" ? "light" : "dark";
  return (
    <button
      type="button"
      onClick={() => {
        document.documentElement.dataset.theme = next;
        try {
          window.localStorage.setItem("scout-theme", next);
        } catch {
          // Private browsing can refuse storage; the theme still switches for this visit.
        }
        listeners.forEach((cb) => cb());
      }}
      aria-label={`Switch to the ${next} theme`}
      title={`Switch to the ${next} theme`}
      className="grid size-9 place-items-center rounded-full border border-border bg-surface text-text-muted transition-colors duration-150 hover:text-brand-600"
    >
      {theme === "dark" ? <SunIcon size={18} /> : <MoonIcon size={18} />}
    </button>
  );
}

// Four labels on the ring, one on each diagonal, so the layout is symmetric and nothing
// crosses the globe. Positions are percentages of the square scene, so they scale with it.
const ORBIT_CARDS = [
  { label: "Jobs open", left: "15%", top: "35%", delay: "0s" },
  { label: "Pay range", left: "85%", top: "35%", delay: "-1.5s" },
  { label: "Top skills", left: "15%", top: "65%", delay: "-3s" },
  { label: "Outlook", left: "85%", top: "65%", delay: "-4.5s" },
];

/**
 * The hero picture: a glowing globe on a tilted ring, with four brief labels pinned to the ring
 * and a small light travelling round it. Plain CSS, so it loads instantly. Labels only, no numbers.
 */
export function HeroScene() {
  return (
    <div className="relative mx-auto aspect-square w-full max-w-[340px]" aria-hidden="true">
      <div className="ring-tilt absolute left-1/2 top-1/2 aspect-square w-[97%]">
        <div className="absolute inset-0 rounded-full border border-white/30" />
        <div className="ring-spin absolute inset-0">
          <span className="absolute left-1/2 top-0 size-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-white shadow-[0_0_14px_4px_rgb(255_255_255/0.6)]" />
        </div>
      </div>
      <div className="globe absolute left-1/2 top-1/2 aspect-square w-[42%] -translate-x-1/2 -translate-y-1/2 overflow-hidden rounded-full">
        <div className="globe-lines absolute inset-0 rounded-full" />
      </div>
      {ORBIT_CARDS.map((card) => (
        <div
          key={card.label}
          className="absolute -translate-x-1/2 -translate-y-1/2"
          style={{ left: card.left, top: card.top }}
        >
          <div
            className="label-float glow-ring whitespace-nowrap rounded-xl bg-white/90 px-3 py-1.5 text-xs font-semibold text-[#1e1e54] backdrop-blur"
            style={{ animationDelay: card.delay }}
          >
            {card.label}
          </div>
        </div>
      ))}
    </div>
  );
}
