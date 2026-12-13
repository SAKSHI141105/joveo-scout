"use client";

import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { BriefView, StopNotice } from "@/components/BriefView";
import { EvidenceDrawer, type EvidenceRequest } from "@/components/EvidenceDrawer";
import { PlanCard } from "@/components/PlanCard";
import { QuestionCard } from "@/components/QuestionCard";
import { ThemeToggle } from "@/components/Effects";
import { AlertIcon, SparkIcon } from "@/components/Icons";
import { Hero, RunBar } from "@/components/RequestBar";
import { Timeline } from "@/components/Timeline";
import { getCurrency, isDemo, resumeRun, setCurrency, startRun } from "@/lib/api";
import { activeLabel, initialState, reducer, stages } from "@/lib/run";
import type { ScoutEvent } from "@/lib/types";

const USER_KEY = "scout-user-id";
const SLOW_START_MS = 6000;

function userId(): string {
  let id = window.localStorage.getItem(USER_KEY);
  if (!id) {
    id = `u-${crypto.randomUUID().slice(0, 12)}`;
    window.localStorage.setItem(USER_KEY, id);
  }
  return id;
}

export default function ScoutPage() {
  const [state, dispatch] = useReducer(reducer, initialState);
  const [currency, setCurrencyState] = useState("");
  const [slowStart, setSlowStart] = useState(false);
  const [demo, setDemo] = useState(false);
  const [evidence, setEvidence] = useState<EvidenceRequest | null>(null);
  const abort = useRef<AbortController | null>(null);
  const user = useRef<string>("");

  useEffect(() => {
    user.current = userId();
    getCurrency(user.current)
      .then((code) => setCurrencyState(code ?? ""))
      .catch(() => undefined);
    isDemo()
      .then(setDemo)
      .catch(() => undefined);
    return () => abort.current?.abort();
  }, []);

  const drive = useCallback(async (call: (onEvent: (e: ScoutEvent) => void, signal: AbortSignal) => Promise<void>) => {
    abort.current?.abort();
    const controller = new AbortController();
    abort.current = controller;
    const timer = window.setTimeout(() => setSlowStart(true), SLOW_START_MS);
    try {
      await call((event) => {
        window.clearTimeout(timer);
        setSlowStart(false);
        dispatch({ type: "event", event });
      }, controller.signal);
    } catch (e) {
      if (!controller.signal.aborted) {
        dispatch({
          type: "fail",
          message:
            e instanceof TypeError
              ? "Could not reach the scout server. Check that it is running, then try again."
              : (e as Error).message,
        });
      }
    } finally {
      window.clearTimeout(timer);
      setSlowStart(false);
    }
  }, []);

  const start = (request: string, reviewPlan: boolean) => {
    dispatch({ type: "start", request });
    void drive((onEvent, signal) =>
      startRun(request, { userId: user.current, requirePlanApproval: reviewPlan }, onEvent, signal),
    );
  };

  const resume = (resumeValue?: unknown) => {
    const threadId = state.threadId;
    if (!threadId) return;
    const interruptId = state.interrupt?.id;
    dispatch({ type: "resume" });
    void drive((onEvent, signal) =>
      resumeRun(
        threadId,
        resumeValue === undefined ? {} : { resume: resumeValue, interrupt_id: interruptId },
        onEvent,
        signal,
      ),
    );
  };

  const changeCurrency = (code: string) => {
    setCurrencyState(code);
    setCurrency(user.current, code || null).catch(() => undefined);
  };

  const closeEvidence = useCallback(() => setEvidence(null), []);
  const busy = state.phase === "running" || state.phase === "paused";
  const pending = state.interrupt?.value;

  const status =
    state.phase === "paused"
      ? "Waiting for you"
      : state.phase === "running"
        ? "Working"
        : state.phase === "done"
          ? "Brief ready"
          : state.phase === "error"
            ? "Stopped by an error"
            : state.phase === "stopped"
              ? "Stopped"
              : "";

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-border/70 bg-bg/85 backdrop-blur">
        <div className="mx-auto flex max-w-[1200px] items-center justify-between px-6 py-3 md:px-12">
          <button
            onClick={() => {
              abort.current?.abort();
              dispatch({ type: "reset" });
            }}
            className="flex items-center gap-3 text-left"
            aria-label="Talent Market Scout, start a new run"
          >
            <span className="bg-cta grid size-9 place-items-center rounded-xl text-white shadow-[0_4px_14px_rgb(77_68_218/0.35)]">
              <SparkIcon size={18} />
            </span>
            <span>
              <span className="block font-display text-base font-semibold leading-5 text-ink-navy">
                Talent Market Scout
              </span>
              <span className="block text-xs text-text-subtle">built for Joveo CSMs</span>
            </span>
          </button>
          <div className="flex items-center gap-3">
            {demo && (
              <span className="hidden rounded-full bg-med-bg px-3 py-1 text-xs font-semibold text-med-fg sm:inline">
                Demo mode
              </span>
            )}
            <ThemeToggle />
            {state.phase !== "idle" && (
              <button
                onClick={() => {
                  abort.current?.abort();
                  dispatch({ type: "reset" });
                }}
                className="bg-cta rounded-[var(--radius-btn)] px-4 py-2 text-sm font-medium text-white"
              >
                New run
              </button>
            )}
          </div>
        </div>
      </header>

      {demo && (
        <p className="flex items-center justify-center gap-2 bg-med-bg px-6 py-2 text-center text-sm text-med-fg">
          <AlertIcon size={16} className="shrink-0" />
          Demo mode: the postings are made up so you can try the app without API keys. They are
          not real job market data.
        </p>
      )}

      {state.phase === "idle" ? (
        <Hero busy={busy} currency={currency} onCurrency={changeCurrency} onSubmit={start} />
      ) : (
        <>
          <RunBar request={state.request} status={status} />
          <main className="mx-auto max-w-[1200px] px-6 py-8 md:px-12">
            <div className="grid gap-8 lg:grid-cols-[340px_1fr]">
              <aside className="lg:sticky lg:top-20 lg:self-start">
                <Timeline stages={stages(state)} steps={state.steps} searches={state.searches} />
                {slowStart && (
                  <p className="mt-4 rounded-2xl bg-med-bg p-4 text-sm text-med-fg" role="status">
                    Waking the server. The free host sleeps when idle, so the first run can take
                    up to a minute.
                  </p>
                )}
              </aside>

              <div className="min-w-0 space-y-6">
                {state.phase === "paused" && pending?.type === "clarify" && (
                  <QuestionCard
                    key={state.interrupt?.id}
                    payload={pending}
                    onAnswer={(answers) => resume({ answers })}
                  />
                )}
                {state.phase === "paused" && pending?.type === "plan" && (
                  <PlanCard key={state.interrupt?.id} payload={pending} onDecision={resume} />
                )}
                {state.phase === "running" && (
                  <Working
                    label={stages(state).find((s) => s.status === "active")?.label ?? activeLabel(state)}
                  />
                )}
                {state.phase === "done" && state.brief && state.threadId && (
                  <BriefView brief={state.brief} markdown={state.markdown} onEvidence={setEvidence} />
                )}
                {(state.phase === "stopped" || (state.phase === "done" && !state.brief)) && (
                  <StopNotice markdown={state.markdown} />
                )}
                {state.phase === "error" && (
                  <section
                    role="alert"
                    className="animate-rise rounded-[var(--radius-card)] border border-hard-fg/20 bg-hard-bg p-6 text-hard-fg"
                  >
                    <p className="flex items-center gap-2 font-display text-lg font-semibold">
                      <AlertIcon /> The run did not finish
                    </p>
                    <p className="mt-1 text-sm">{state.error}</p>
                    <div className="mt-4 flex gap-2">
                      {state.threadId && (
                        <button
                          onClick={() => resume()}
                          className="rounded-[var(--radius-btn)] bg-surface px-4 py-2 text-sm font-medium text-text"
                        >
                          Try again
                        </button>
                      )}
                      <button
                        onClick={() => dispatch({ type: "reset" })}
                        className="rounded-[var(--radius-btn)] px-4 py-2 text-sm underline"
                      >
                        Start over
                      </button>
                    </div>
                  </section>
                )}
              </div>
            </div>
          </main>
        </>
      )}

      <footer className="mx-auto max-w-[1200px] px-6 py-10 text-xs text-text-subtle md:px-12">
        Job data from Adzuna. Figures are computed in code from the postings, and each one links to
        its evidence. Not an official Joveo product.
      </footer>

      {state.threadId && (
        <EvidenceDrawer threadId={state.threadId} request={evidence} onClose={closeEvidence} />
      )}
    </>
  );
}

/** What the main panel shows while the agent works: the current step and a sketch of the brief. */
function Working({ label }: { label: string | null }) {
  return (
    <section aria-busy="true" className="space-y-4">
      <div className="flex items-center gap-3 rounded-[var(--radius-card)] border border-border bg-surface p-5 shadow-[var(--shadow-card)]">
        <span className="relative grid size-10 place-items-center">
          <span className="bg-cta absolute inset-0 animate-ping rounded-full opacity-20" />
          <span className="bg-cta relative size-3 rounded-full" />
        </span>
        <div>
          <p className="font-medium" role="status">
            {label ?? "Working"}
          </p>
          <p className="text-sm text-text-muted">
            Searches and analysis usually take under a minute.
          </p>
        </div>
      </div>
      <div aria-hidden="true" className="space-y-4">
        <div className="skeleton h-40 rounded-[var(--radius-card)]" />
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="skeleton h-28 rounded-[var(--radius-card)]" />
          ))}
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="skeleton h-52 rounded-[var(--radius-card)]" />
          <div className="skeleton h-52 rounded-[var(--radius-card)]" />
        </div>
      </div>
    </section>
  );
}
