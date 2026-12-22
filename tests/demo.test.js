// Run with: node --test tests/demo.test.js
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");

const root = path.join(__dirname, "..");
globalThis.window = globalThis;
for (const file of ["data.js", "grounding.js", "edits.js"]) require(path.join(root, "demo", file));
const { matches, roster } = globalThis.DEMO;
const players = new Set(roster);
const byId = new Map(matches.map((m) => [m.id, m]));
const check = (text, m) => globalThis.checkGrounding(text, m.facts, players, [m.home.name, m.away.name]);

test("the browser check gives the same answer as the Python check", () => {
  const cases = JSON.parse(fs.readFileSync(path.join(__dirname, "demo_cases.json"), "utf8"));
  assert.ok(cases.length > 200);
  for (const c of cases) assert.deepEqual(check(c.text, byId.get(c.match)), c.problems, c.text);
});

test("every stored report passes and each button plants a mistake that is caught", () => {
  assert.equal(matches.length, 51);
  const missed = [];
  for (const m of matches) {
    assert.deepEqual(check(m.report, m), []);
    for (const kind of ["number", "swap", "player", "possession"]) {
      if (!check(globalThis.plantMistake(kind, m.report, m), m).length) missed.push(`${kind} ${m.home.name}-${m.away.name}`);
    }
    assert.equal(globalThis.plantMistake("reset", "x", m), m.report);
  }
  // Both write the pair without brackets ("more passes, 467 compared to 252"). The page names the first as a known miss.
  assert.deepEqual(missed, ["swap Poland-Northern Ireland", "swap Belgium-Republic of Ireland"]);
});
