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

const ORBIT_CARDS = [
  { label: "Jobs open", angle: 0 },
  { label: "Pay range", angle: 90 },
  { label: "Top skills", angle: 180 },
  { label: "Outlook", angle: 270 },
];

/**
 * A 3D scene for the hero: a glowing globe with four brief cards circling it. Pure CSS
 * transforms, so it loads instantly and needs no 3D library. It shows labels only, no numbers.
 */
export function HeroScene() {
  return (
    <div className="scene relative mx-auto aspect-square w-full max-w-[340px]" aria-hidden="true">
      <div className="globe absolute left-1/2 top-1/2 size-40 -translate-x-1/2 -translate-y-1/2 overflow-hidden rounded-full">
        <div className="globe-lines absolute inset-0 rounded-full" />
      </div>
      <div className="orbit absolute inset-0">
        <div className="absolute left-1/2 top-1/2 size-[280px] -translate-x-1/2 -translate-y-1/2 rounded-full border border-white/25" />
        {ORBIT_CARDS.map((card) => (
          <div
            key={card.label}
            style={
              {
                transform: `rotateZ(${card.angle}deg) translateX(140px)`,
                "--a": `${card.angle}deg`,
              } as React.CSSProperties
            }
          >
            <div className="face-front">
              <div className="glow-ring -translate-x-1/2 -translate-y-1/2 whitespace-nowrap rounded-xl bg-white/90 px-3 py-1.5 text-xs font-semibold text-[#1e1e54] backdrop-blur">
                {card.label}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
