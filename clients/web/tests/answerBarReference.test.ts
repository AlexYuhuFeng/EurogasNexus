/**
 * Answer bar reference loading and cold-loading behavior (Issue #62 Comment 3):
 * - Units (`api.ontology`) and FX (`api.priceConversion`) load as independent cached promises
 *   behind the `market.read` permission gate without duplicating in-flight requests.
 * - Energy conversions work immediately once `units` resolves even while `fx` is pending or failed.
 * - Failed `fx` clears only the FX cache so reopening retries FX while keeping `units` intact;
 *   failed `units` clears only the units cache.
 * - Cold-loading before `units` resolves shows a loading conversion state (`convert-loading`)
 *   and never offers or triggers Ask for recognized conversions, while unrelated questions
 *   still route to Ask.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test, { after, beforeEach } from "node:test";
import React from "react";

import type { UnitsReferenceDTO } from "../src/api/client.ts";
import { instantAnswer } from "../src/app/answer/instant.ts";
import { routeQuery } from "../src/app/answer/route.ts";
import {
  closeApiStoreHarness,
  deferred,
  loadApiStore,
  settle,
  type ApiStoreHarness,
} from "./support/apiStoreHarness.ts";

after(closeApiStoreHarness);

const UNITS = JSON.parse(
  readFileSync(new URL("./fixtures/unitsReference.json", import.meta.url), "utf8"),
) as UnitsReferenceDTO;

const FX_RESPONSE = {
  value: 1,
  from_unit: "EUR/MWh",
  converted: {},
  fx: {
    GBP: { rate: 0.85, source: "ECB", value_dates: ["2026-11-16"] },
    USD: { rate: 1.08, source: "ECB", value_dates: ["2026-11-16"] },
  },
  fx_fixing: {
    fixing_id: "ecb",
    source_system: "ECB",
    label: "ECB",
    licensed: false,
    fixings_used: 1,
    averaged: false,
  },
  factors: {},
};

const REACT_INTERNALS = (
  React as unknown as {
    __CLIENT_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE?: { H: unknown };
  }
).__CLIENT_INTERNALS_DO_NOT_USE_OR_WARN_USERS_THEY_CANNOT_UPGRADE;

if (!REACT_INTERNALS) {
  throw new Error("React 19 internals required for hook probe");
}

function sameDeps(left: readonly unknown[] | undefined, right: readonly unknown[] | undefined): boolean {
  return Boolean(left && right && left.length === right.length && left.every((value, i) => Object.is(value, right[i])));
}

interface HookSlot {
  kind: "state" | "ref" | "memo" | "effect";
  value?: unknown;
  current?: unknown;
  deps?: unknown[] | null;
}

class HookProbe<P, R> {
  private readonly fn: (props: P) => R;
  private props: P;
  private hooks: HookSlot[] = [];
  private effects = new Map<number, (() => void) | void>();
  private scheduled: Array<{ index: number; create: () => void | (() => void) }> = [];
  private hookIndex = 0;
  private unmounted = false;
  private flushing = false;
  public current!: R;

  constructor(fn: (props: P) => R, initialProps: P) {
    this.fn = fn;
    this.props = initialProps;
    this.render();
  }

  update(nextProps: P): R {
    this.props = nextProps;
    this.render();
    return this.current;
  }

  unmount(): void {
    this.unmounted = true;
    for (const cleanup of this.effects.values()) {
      if (typeof cleanup === "function") cleanup();
    }
    this.effects.clear();
  }

  private render(): void {
    if (this.unmounted) return;
    this.hookIndex = 0;
    this.scheduled = [];
    const previous = REACT_INTERNALS!.H;
    REACT_INTERNALS!.H = {
      useState: (initial: unknown) => {
        const index = this.hookIndex++;
        let slot = this.hooks[index];
        if (!slot) {
          slot = {
            kind: "state",
            value: typeof initial === "function" ? (initial as () => unknown)() : initial,
          };
          this.hooks[index] = slot;
        }
        const setState = (next: unknown) => {
          if (this.unmounted) return;
          const value = typeof next === "function" ? (next as (prev: unknown) => unknown)(slot!.value) : next;
          if (Object.is(value, slot!.value)) return;
          slot!.value = value;
          this.render();
        };
        return [slot.value, setState];
      },
      useReducer: (reducer: (s: unknown, a: unknown) => unknown, arg: unknown, init?: (a: unknown) => unknown) => {
        const index = this.hookIndex++;
        let slot = this.hooks[index];
        if (!slot) {
          slot = { kind: "state", value: init ? init(arg) : arg };
          this.hooks[index] = slot;
        }
        const dispatch = (action: unknown) => {
          if (this.unmounted) return;
          const next = reducer(slot!.value, action);
          if (Object.is(next, slot!.value)) return;
          slot!.value = next;
          this.render();
        };
        return [slot.value, dispatch];
      },
      useRef: (initial: unknown) => {
        const index = this.hookIndex++;
        let slot = this.hooks[index];
        if (!slot) {
          slot = { kind: "ref", current: initial };
          this.hooks[index] = slot;
        }
        return slot;
      },
      useMemo: (factory: () => unknown, deps?: unknown[]) => {
        const index = this.hookIndex++;
        let slot = this.hooks[index];
        if (!slot || deps === undefined || !sameDeps(slot.deps ?? undefined, deps)) {
          slot = { kind: "memo", value: factory(), deps: deps ? deps.slice() : null };
          this.hooks[index] = slot;
        }
        return slot.value;
      },
      useCallback: (cb: unknown, deps?: unknown[]) => {
        const index = this.hookIndex++;
        let slot = this.hooks[index];
        if (!slot || deps === undefined || !sameDeps(slot.deps ?? undefined, deps)) {
          slot = { kind: "memo", value: cb, deps: deps ? deps.slice() : null };
          this.hooks[index] = slot;
        }
        return slot.value;
      },
      useEffect: (create: () => void | (() => void), deps?: unknown[]) => {
        const index = this.hookIndex++;
        let slot = this.hooks[index];
        const first = !slot;
        if (first) {
          slot = { kind: "effect", deps: null };
          this.hooks[index] = slot;
        }
        const changed = first || deps === undefined || slot.deps === null || !sameDeps(slot.deps, deps);
        if (!changed) return;
        slot.deps = deps ? deps.slice() : null;
        this.scheduled.push({ index, create });
      },
      useLayoutEffect: () => {},
      useInsertionEffect: () => {},
      useSyncExternalStore: (_sub: unknown, getSnapshot: () => unknown) => getSnapshot(),
      useDebugValue: () => {},
      useContext: (ctx: { _currentValue: unknown }) => ctx._currentValue,
      useId: () => `:answer-${this.hookIndex++}:`,
      useTransition: () => [false, (cb: () => void) => cb()],
      useDeferredValue: (v: unknown) => v,
      useImperativeHandle: () => {},
    };
    try {
      this.current = this.fn(this.props);
    } finally {
      REACT_INTERNALS!.H = previous;
    }
    if (this.flushing) return;
    this.flushing = true;
    try {
      while (this.scheduled.length > 0) {
        const batch = this.scheduled.splice(0);
        for (const item of batch) {
          const prevCleanup = this.effects.get(item.index);
          if (typeof prevCleanup === "function") prevCleanup();
          const nextCleanup = item.create();
          if (typeof nextCleanup === "function") this.effects.set(item.index, nextCleanup);
          else this.effects.delete(item.index);
        }
      }
    } finally {
      this.flushing = false;
    }
  }
}

type AnswerBarHookModule = typeof import("../src/app/hooks/useAnswerBar.ts");

let harness: ApiStoreHarness;
let hookModule: AnswerBarHookModule;

beforeEach(async () => {
  // Stub window/document timers so useAnswerBar effects run cleanly in Node.
  const g = globalThis as Record<string, unknown>;
  if (!g.window) g.window = globalThis;
  if (!g.document) g.document = { visibilityState: "visible", addEventListener: () => {}, removeEventListener: () => {} };
  harness = await loadApiStore();
  hookModule = await harness.load<AnswerBarHookModule>("/src/app/hooks/useAnswerBar.ts");
  hookModule.resetAnswerBarReferences();
});

test("units resolve independently while FX is still pending: energy conversion answers with zero Ask calls", async () => {
  const onto = deferred<{ data: { units: UnitsReferenceDTO }; meta: Record<string, unknown> }>();
  const fx = deferred<{ data: typeof FX_RESPONSE; meta: Record<string, unknown> }>();
  harness.answer("ontology", () => onto.promise);
  harness.answer("priceConversion", () => fx.promise);
  harness.answer("deskToday", () => ({ data: {}, meta: {} }));

  const probe = new HookProbe(hookModule.useAnswerBar, {
    open: true,
    query: "2 GWh to MWh",
    glossary: [],
    permissions: ["market.read", "analysis.query"],
    language: "en",
  });

  // Cold-loading state while ontology is pending: never routes to Ask.
  assert.equal(probe.current.route.kind, "convert-loading");
  assert.equal(probe.current.askOffered, false);
  assert.equal(probe.current.answer?.kind, "convert");
  assert.equal(probe.current.answer?.value, null);
  assert.deepEqual(probe.current.answer?.sentence, { key: "answer.convert.loading_units" });

  // Resolve ontology while FX remains pending.
  onto.resolve({ data: { units: UNITS }, meta: {} });
  await settle();

  assert.equal(probe.current.route.kind, "convert");
  assert.equal(probe.current.answer?.value, "2,000");
  assert.equal(probe.current.answer?.unit, "MWh");
  assert.equal(probe.current.askOffered, false);
  assert.equal(harness.calls.some((call) => call.method === "ask"), false);

  // Price conversion waits cleanly in convert-loading while FX is pending, then answers once FX arrives.
  probe.update({
    open: true,
    query: "40 EUR/MWh to p/th",
    glossary: [],
    permissions: ["market.read", "analysis.query"],
    language: "en",
  });
  assert.equal(probe.current.route.kind, "convert-loading");
  assert.equal(probe.current.askOffered, false);
  assert.deepEqual(probe.current.answer?.sentence, { key: "answer.convert.loading_fx" });

  fx.resolve({ data: FX_RESPONSE, meta: {} });
  await settle();

  assert.equal(probe.current.route.kind, "convert");
  assert.equal(probe.current.answer?.unit, "p/th");
  assert.ok(probe.current.answer?.value !== null);
  assert.equal(harness.calls.some((call) => call.method === "ask"), false);
  probe.unmount();
});

test("FX failure clears only FX cache: reopening retries FX while energy conversion keeps working", async () => {
  let fxAttempts = 0;
  let ontoAttempts = 0;
  harness.answer("ontology", () => {
    ontoAttempts += 1;
    return { data: { units: UNITS }, meta: {} };
  });
  harness.answer("priceConversion", () => {
    fxAttempts += 1;
    if (fxAttempts === 1) return Promise.reject(new Error("FX unavailable"));
    return { data: FX_RESPONSE, meta: {} };
  });
  harness.answer("deskToday", () => ({ data: {}, meta: {} }));

  const probe = new HookProbe(hookModule.useAnswerBar, {
    open: true,
    query: "2 GWh to MWh",
    glossary: [],
    permissions: ["market.read"],
    language: "en",
  });
  await settle();

  assert.equal(ontoAttempts, 1);
  assert.equal(fxAttempts, 1);
  assert.equal(probe.current.answer?.value, "2,000");
  assert.equal(probe.current.answer?.unit, "MWh");

  // Failed FX falls back to no_fx when querying price conversion, without breaking energy conversions.
  probe.update({
    open: true,
    query: "40 EUR/MWh to p/th",
    glossary: [],
    permissions: ["market.read"],
    language: "en",
  });
  assert.equal(probe.current.route.kind, "convert");
  assert.equal(probe.current.answer?.value, null);
  assert.equal((probe.current.answer?.sentence as { key?: string })?.key, "answer.convert.no_fx");

  // Close and reopen: ontology stays cached (still 1 call), FX retries and succeeds (2 calls).
  probe.update({
    open: false,
    query: "40 EUR/MWh to p/th",
    glossary: [],
    permissions: ["market.read"],
    language: "en",
  });
  probe.update({
    open: true,
    query: "40 EUR/MWh to p/th",
    glossary: [],
    permissions: ["market.read"],
    language: "en",
  });
  await settle();

  assert.equal(ontoAttempts, 1);
  assert.equal(fxAttempts, 2);
  assert.equal(probe.current.route.kind, "convert");
  assert.ok(probe.current.answer?.value !== null);
  assert.equal(probe.current.answer?.unit, "p/th");

  // Energy conversion continues working without re-fetching ontology.
  probe.update({
    open: true,
    query: "2 GWh to MWh",
    glossary: [],
    permissions: ["market.read"],
    language: "en",
  });
  assert.equal(probe.current.answer?.value, "2,000");
  assert.equal(ontoAttempts, 1);
  probe.unmount();
});

test("units failure clears only units cache: reopening retries units while unrelated FX stays cached", async () => {
  let ontoAttempts = 0;
  let fxAttempts = 0;
  harness.answer("ontology", () => {
    ontoAttempts += 1;
    if (ontoAttempts === 1) return Promise.reject(new Error("Ontology unavailable"));
    return { data: { units: UNITS }, meta: {} };
  });
  harness.answer("priceConversion", () => {
    fxAttempts += 1;
    return { data: FX_RESPONSE, meta: {} };
  });
  harness.answer("deskToday", () => ({ data: {}, meta: {} }));

  const probe = new HookProbe(hookModule.useAnswerBar, {
    open: true,
    query: "2 GWh to MWh",
    glossary: [],
    permissions: ["market.read"],
    language: "en",
  });
  await settle();

  assert.equal(ontoAttempts, 1);
  assert.equal(fxAttempts, 1);
  assert.deepEqual(hookModule.peekAnswerBarReferences().units, null);
  assert.ok(hookModule.peekAnswerBarReferences().fx !== null);

  // Reopen retries ontology without re-fetching FX.
  probe.update({
    open: false,
    query: "2 GWh to MWh",
    glossary: [],
    permissions: ["market.read"],
    language: "en",
  });
  probe.update({
    open: true,
    query: "2 GWh to MWh",
    glossary: [],
    permissions: ["market.read"],
    language: "en",
  });
  await settle();

  assert.equal(ontoAttempts, 2);
  assert.equal(fxAttempts, 1);
  assert.equal(probe.current.answer?.value, "2,000");
  probe.unmount();
});

test("cold loading: recognized conversions do not route to Ask, while questions still route to Ask", async () => {
  const onto = deferred<{ data: { units: UnitsReferenceDTO }; meta: Record<string, unknown> }>();
  const fx = deferred<{ data: typeof FX_RESPONSE; meta: Record<string, unknown> }>();
  harness.answer("ontology", () => onto.promise);
  harness.answer("priceConversion", () => fx.promise);
  harness.answer("deskToday", () => ({ data: {}, meta: {} }));

  const probe = new HookProbe(hookModule.useAnswerBar, {
    open: true,
    query: "2 GWh to MWh",
    glossary: [],
    permissions: ["market.read", "analysis.query"],
    language: "zh-CN",
  });

  for (const convQuery of [
    "2 GWh to MWh",
    "2 G瓦十等于多少 MWh？",
    "? 请把 2 吉瓦时换算成多少兆瓦时？",
    "请把 2 吉瓦时换算一下",
    "40 EUR/MWh to p/th",
  ]) {
    probe.update({
      open: true,
      query: convQuery,
      glossary: [],
      permissions: ["market.read", "analysis.query"],
      language: "zh-CN",
    });
    assert.equal(probe.current.route.kind, "convert-loading", convQuery);
    assert.equal(probe.current.askOffered, false, convQuery);
  }

  for (const question of ["? 为什么价格上涨？", "why did TTF rise?"]) {
    probe.update({
      open: true,
      query: question,
      glossary: [],
      permissions: ["market.read", "analysis.query"],
      language: "zh-CN",
    });
    assert.equal(probe.current.route.kind, "ask", question);
    assert.equal(probe.current.askOffered, true, question);
  }

  // Without market.read permission, references are not fetched and routeQuery does not stick in convert-loading.
  const noPermRoute = routeQuery("2 GWh to MWh", {
    units: null,
    fx: null,
    unitsLoading: false,
    fxLoading: false,
    glossary: [],
    bookAllowed: false,
    zh: false,
  });
  assert.equal(noPermRoute.kind, "none");
  assert.equal(instantAnswer(noPermRoute), null);

  onto.resolve({ data: { units: UNITS }, meta: {} });
  fx.resolve({ data: FX_RESPONSE, meta: {} });
  await settle();
  probe.unmount();
});

test("cold-loading renders AnswerRow with data-answer-loading and CommandPalette busy bar without Ask row", async () => {
  const { renderToStaticMarkup } = await import("react-dom/server");
  const { AnswerRow } = await harness.load<typeof import("../src/components/AnswerBar.tsx")>("/src/components/AnswerBar.tsx");
  const { CommandPalette } = await harness.load<typeof import("../src/components/CommandPalette.tsx")>("/src/components/CommandPalette.tsx");

  const loadingRoute = routeQuery("2 GWh to MWh", {
    units: null,
    fx: null,
    unitsLoading: true,
    fxLoading: true,
    glossary: [],
    bookAllowed: true,
    zh: false,
  });
  const loadingAnswer = instantAnswer(loadingRoute);
  assert.ok(loadingAnswer);

  const rowHtml = renderToStaticMarkup(
    React.createElement("ul", { role: "listbox" },
      React.createElement(AnswerRow, { answer: loadingAnswer, active: true, onHover: () => {}, onChoose: () => {} }),
    ),
  );
  assert.match(rowHtml, /data-answer-kind="convert"/);
  assert.match(rowHtml, /data-answer-loading="true"/);
  assert.match(rowHtml, /answer\.convert\.loading_units/);

  const paletteHtml = renderToStaticMarkup(
    React.createElement(CommandPalette, {
      open: true,
      query: "2 GWh to MWh",
      results: [],
      activeIndex: 0,
      unavailable: new Set<string>(),
      labelFor: (c) => c.id,
      reasonFor: () => null,
      t: (key) => key,
      onQueryChange: () => {},
      onMove: () => {},
      onRunActive: () => {},
      onRun: () => {},
      onClose: () => {},
      answerBar: {
        route: loadingRoute,
        answer: loadingAnswer,
        lookup: { status: "idle" },
        askOffered: false,
        askQuestion: "2 GWh to MWh",
        aiAllowed: true,
        ask: { status: "idle" },
        runAsk: () => {},
        cancelAsk: () => {},
      },
    }),
  );
  assert.match(paletteHtml, /class="answer-busy" aria-hidden="true" data-busy="true"/);
  assert.match(paletteHtml, /id="palette-answer"/);
  assert.doesNotMatch(paletteHtml, /id="palette-ask"/);
});
