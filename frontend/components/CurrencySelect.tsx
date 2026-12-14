"use client";

import { useEffect, useId, useRef, useState } from "react";
import { CheckIcon, ChevronIcon } from "./Icons";
import { moveIndex } from "@/lib/listbox";

interface Props {
  value: string;
  options: string[];
  onChange: (code: string) => void;
  /** Read by screen readers before the button, for example "Salaries in". */
  label: string;
}

const NAMES: Record<string, string> = {
  "": "Local currency",
  USD: "US dollar",
  EUR: "Euro",
  GBP: "British pound",
  INR: "Indian rupee",
  AUD: "Australian dollar",
  CAD: "Canadian dollar",
  SGD: "Singapore dollar",
};

const shortName = (code: string) => code || "Local";

/**
 * A styled currency picker. Works with the keyboard, and closes on Escape or an outside click.
 * The list opens upward, because the hero below it clips anything that spills out.
 */
export function CurrencySelect({ value, options, onChange, label }: Props) {
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(() => Math.max(0, options.indexOf(value)));
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const id = useId();

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDown);
    list.current?.focus();
    return () => document.removeEventListener("mousedown", onDown);
  }, [open]);

  const show = () => {
    setActive(Math.max(0, options.indexOf(value)));
    setOpen(true);
  };

  const choose = (i: number) => {
    onChange(options[i]);
    setOpen(false);
    button.current?.focus();
  };

  const onListKey = (e: React.KeyboardEvent) => {
    const next = moveIndex(active, e.key, options.length);
    if (next !== null) {
      e.preventDefault();
      setActive(next);
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      choose(active);
    } else if (e.key === "Escape") {
      e.preventDefault();
      setOpen(false);
      button.current?.focus();
    } else if (e.key === "Tab") {
      setOpen(false);
    }
  };

  return (
    <div ref={root} className="relative inline-block">
      <button
        ref={button}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`${label}: ${NAMES[value] ?? value}`}
        onClick={() => (open ? setOpen(false) : show())}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown" || e.key === "ArrowUp") {
            e.preventDefault();
            show();
          }
        }}
        className="inline-flex items-center gap-1.5 rounded-full bg-white/15 py-1.5 pl-3 pr-2 text-sm font-medium text-white ring-1 ring-white/30 backdrop-blur transition-colors duration-150 hover:bg-white/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"
      >
        {shortName(value)}
        <ChevronIcon size={16} className={`transition-transform duration-150 ${open ? "rotate-180" : ""}`} />
      </button>
      {open && (
        <ul
          ref={list}
          role="listbox"
          tabIndex={-1}
          aria-label={label}
          aria-activedescendant={`${id}-${active}`}
          onKeyDown={onListKey}
          className="animate-rise absolute bottom-full left-0 z-50 mb-2 max-h-72 w-56 overflow-auto rounded-2xl border border-border bg-surface p-1.5 text-left text-sm text-text shadow-[0_16px_40px_-12px_rgb(30_30_84/0.45)] focus:outline-none"
        >
          {options.map((code, i) => {
            const selected = code === value;
            return (
              <li
                key={code || "local"}
                id={`${id}-${i}`}
                role="option"
                aria-selected={selected}
                onMouseEnter={() => setActive(i)}
                onClick={() => choose(i)}
                className={`flex cursor-pointer items-center justify-between gap-3 rounded-xl px-3 py-2 ${
                  i === active ? "bg-lavender-100 text-ink-navy" : ""
                }`}
              >
                <span>
                  <span className="font-medium">{shortName(code)}</span>
                  <span className="ml-2 text-xs text-text-muted">{NAMES[code] ?? ""}</span>
                </span>
                {selected && <CheckIcon size={16} className="shrink-0 text-brand-600" />}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
