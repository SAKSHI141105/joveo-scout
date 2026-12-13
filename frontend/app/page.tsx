"use client";

import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { BriefView, StopNotice } from "@/components/BriefView";
import { EvidenceDrawer, type EvidenceRequest } from "@/components/EvidenceDrawer";
import { PlanCard } from "@/components/PlanCard";
import { QuestionCard } from "@/components/QuestionCard";
import { RequestBar } from "@/components/RequestBar";
import { Timeline } from "@/components/Timeline";
import { getCurrency, isDemo, resumeRun, setCurrency, startRun } from "@/lib/api";
import { activeLabel, initialState, reducer } from "@/lib/run";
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

  return (
    <>
      <header className="border-b border-border bg-surface">
        <div className="mx-auto flex max-w-[1200px] items-center justify-between px-6 py-4 md:px-12">
          <p className="font-display text-lg font-semibold text-ink-navy">
            Talent Market Scout
            <span className="ml-2 text-sm font-normal text-text-subtle">built for Joveo CSMs</span>
          </p>
          {state.phase !== "idle" && (
            <button
              onClick={() => {
                abort.current?.abort();
                dispatch({ type: "reset" });
              }}
              className="rounded-[var(--radius-btn)] border border-text px-4 py-1.5 text-sm"
            >
              New run
            </button>
          )}
        </div>
      </header>

      {demo && (
        <p className="bg-med-bg px-6 py-2 text-center text-sm text-med-fg">
          Demo mode: the postings are made up so you can try the app without API keys. They are
          not real job market data.
        </p>
      )}

      <RequestBar
        key={state.phase === "idle" ? "idle" : "used"}
        busy={busy}
        currency={currency}
        onCurrency={changeCurrency}
        onSubmit={start}
      />

      <main className="mx-auto max-w-[1200px] px-6 py-10 md:px-12">
        {state.phase === "idle" ? (
          <section className="grid gap-6 text-sm text-text-muted md:grid-cols-3">
            <p>
              <strong className="block text-text">Ask in plain words.</strong>
              &ldquo;Data Analyst, Bangalore&rdquo; or &ldquo;Engineer, Texas&rdquo;. If something
              is unclear, I ask up to three short questions first.
            </p>
            <p>
              <strong className="block text-text">Every number is checked.</strong>
              Figures are computed from the postings in code, and each one opens the ads behind it.
            </p>
            <p>
              <strong className="block text-text">Honest about gaps.</strong>
              Each finding shows its confidence, and the run notes say what was assumed or missing.
            </p>
          </section>
        ) : (
          <div className="grid gap-8 lg:grid-cols-[320px_1fr]">
            <aside>
              <p className="mb-4 text-sm">
                <span className="text-text-subtle">Request:</span>{" "}
                <span className="font-medium">{state.request}</span>
              </p>
              <Timeline
                steps={state.steps}
                active={activeLabel(state)}
                searches={state.searches}
                failed={state.phase === "error"}
              />
              {slowStart && (
                <p className="mt-4 text-sm text-text-muted" role="status">
                  Waking the server. The free host sleeps when idle, so the first run can take up
                  to a minute.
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
                <p className="text-sm text-text-muted">
                  Working on it. Searches and analysis usually take under a minute.
                </p>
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
                  className="rounded-[var(--radius-card)] bg-hard-bg p-6 text-hard-fg"
                >
                  <p className="font-medium">The run did not finish.</p>
                  <p className="mt-1 text-sm">{state.error}</p>
                  <div className="mt-4 flex gap-2">
                    {state.threadId && (
                      <button
                        onClick={() => resume()}
                        className="rounded-[var(--radius-btn)] bg-surface px-4 py-2 text-sm text-text"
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
        )}
      </main>

      {state.threadId && (
        <EvidenceDrawer threadId={state.threadId} request={evidence} onClose={closeEvidence} />
      )}
    </>
  );
}
