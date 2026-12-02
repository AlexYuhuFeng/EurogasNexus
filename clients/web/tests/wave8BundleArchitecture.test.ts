import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

test("WorkspaceRenderer code-splits secondary workspaces via React.lazy and Suspense", () => {
  const src = readFileSync(new URL("../src/app/workspaces/WorkspaceRenderer.tsx", import.meta.url), "utf8");
  assert.match(src, /import \{ lazy, Suspense \} from "react"/);
  for (const name of [
    "PortfolioWorkspace",
    "DecisionWorkspace",
    "SourceCenter",
    "ReportsWorkspace",
    "FundamentalsWorkbench",
    "SpreadsWorkbench",
    "AccessCenter",
    "RuntimeWorkspace",
    "SettingsCenter",
  ]) {
    assert.match(src, new RegExp(`const ${name} = lazy\\(`), `${name} should be lazy-loaded`);
    assert.doesNotMatch(src, new RegExp(`import \\{[^}]*${name}[^}]*\\} from`), `${name} must not be statically imported`);
  }
  assert.match(src, /<Suspense fallback=/);
});

test("DeskNetworkTask lazy-loads NetworkWorkspace and mapAssetWarmup preloads it during idle", () => {
  const task = readFileSync(new URL("../src/components/DeskNetworkTask.tsx", import.meta.url), "utf8");
  assert.match(task, /const NetworkWorkspace = lazy\(/);
  assert.match(task, /<Suspense fallback=/);
  const warmup = readFileSync(new URL("../src/app/mapAssetWarmup.ts", import.meta.url), "utf8");
  assert.match(warmup, /import\("@\/components\/NetworkWorkspace"\)/);
});

test("warmUpSteps reads pure defaults from masterData/warmUpDefaults instead of importing React components", () => {
  const src = readFileSync(new URL("../src/app/data/warmUpSteps.ts", import.meta.url), "utf8");
  assert.match(src, /from "@\/app\/masterData\/warmUpDefaults"/);
  assert.doesNotMatch(src, /from "@\/components\//, "warmUpSteps must not statically import React components");
});

test("TraderScreen stays concise and re-exports extracted traderBoard panels", () => {
  const src = readFileSync(new URL("../src/components/TraderScreen.tsx", import.meta.url), "utf8");
  const lines = src.split("\n").length;
  assert.ok(lines < 450, `TraderScreen.tsx should remain concise (<450 lines), got ${lines}`);
  for (const symbol of ["PriceBoard", "Spreads", "Book", "Fundamentals", "Events", "fundamentalSections"]) {
    assert.match(src, new RegExp(`\\b${symbol}\\b`), `TraderScreen.tsx must re-export ${symbol}`);
  }
});
