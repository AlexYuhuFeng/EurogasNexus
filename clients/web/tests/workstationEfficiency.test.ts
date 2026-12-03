import assert from "node:assert/strict";
import test from "node:test";
import { bareShortcutCommand, workspaceShortcutCommand, isPaletteShortcut } from "../src/app/experience/commandPalette.ts";

test("physical primary shortcuts navigate on Ctrl or Command without relying on shifted glyph", () => {
  assert.equal(workspaceShortcutCommand({key: "!", code: "Digit1", ctrlKey: true, shiftKey: true}, false), "navigate.mode.opportunities");
  assert.equal(workspaceShortcutCommand({key: "#", code: "Digit3", metaKey: true, shiftKey: true}, false), "navigate.mode.book");
  assert.equal(workspaceShortcutCommand({key: "6", code: "Digit6", ctrlKey: true, shiftKey: true}, false), "navigate.page.settings");
});
test("navigation never steals editing, IME, repeating keys or unrelated modifier chords", () => {
  const event = {key: "1", code: "Digit1", ctrlKey: true, shiftKey: true};
  assert.equal(workspaceShortcutCommand(event, true), null);
  for (const override of [{isComposing:true}, {repeat:true}, {altKey:true}, {shiftKey:false}, {ctrlKey:false}, {code:"Digit9"}]) {
    assert.equal(workspaceShortcutCommand({...event,...override}, false), null);
  }
  assert.equal(isPaletteShortcut({key:"k",ctrlKey:true,isComposing:true}),false);
  assert.equal(isPaletteShortcut({key:"k",ctrlKey:true,repeat:true}),false);
});

test("bare 1, 2, 3 open the three areas; G then C, A, S, H the secondary pages (pinned clock)", () => {
  const now = Date.parse("2026-12-03T11:22:00Z");
  assert.deepEqual(bareShortcutCommand({ key: "1", code: "Digit1" }, false, null, now), { commandId: "navigate.mode.opportunities", pendingG: null });
  assert.deepEqual(bareShortcutCommand({ key: "2", code: "Digit2" }, false, null, now).commandId, "navigate.mode.operations");
  assert.deepEqual(bareShortcutCommand({ key: "3", code: "Digit3" }, false, null, now).commandId, "navigate.mode.book");
  assert.equal(bareShortcutCommand({ key: "4", code: "Digit4" }, false, null, now).commandId, null);
  const g = bareShortcutCommand({ key: "g", code: "KeyG" }, false, null, now);
  assert.deepEqual(g, { commandId: null, pendingG: now });
  assert.equal(bareShortcutCommand({ key: "c", code: "KeyC" }, false, g.pendingG, now + 500).commandId, "navigate.mode.contracts");
  assert.equal(bareShortcutCommand({ key: "a", code: "KeyA" }, false, g.pendingG, now + 500).commandId, "navigate.mode.analysis");
  assert.equal(bareShortcutCommand({ key: "s", code: "KeyS" }, false, g.pendingG, now + 500).commandId, "navigate.page.settings");
  assert.equal(bareShortcutCommand({ key: "h", code: "KeyH" }, false, g.pendingG, now + 500).commandId, "navigate.page.manual");
  // Too late, while editing, or with a modifier: nothing.
  assert.equal(bareShortcutCommand({ key: "c", code: "KeyC" }, false, g.pendingG, now + 2000).commandId, null);
  assert.equal(bareShortcutCommand({ key: "1", code: "Digit1" }, true, null, now).commandId, null);
  assert.equal(bareShortcutCommand({ key: "1", code: "Digit1", ctrlKey: true }, false, null, now).commandId, null);
  assert.equal(bareShortcutCommand({ key: "1", code: "Digit1", repeat: true }, false, null, now).commandId, null);
});
