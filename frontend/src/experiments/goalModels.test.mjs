// Run: node frontend/src/experiments/goalModels.test.mjs
// Compares the browser models with every stored Python result (exact, simple rule, AI plan, change nothing).
import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { buildModel, EDITS } from "./goalModels.js";

const root = fileURLToPath(new URL("../../../results/quantum_benchmarks/", import.meta.url));
const read = (path) => JSON.parse(readFileSync(root + path, "utf8"));
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: browser ${a}, Python ${b}`);
let problems = 0, plans = 0;
for (const goal of readdirSync(`${root}references`)) for (const sheet of readdirSync(`${root}references/${goal}`)) for (const size of ["q09", "q12"]) {
  const file = `${goal}/${sheet}/${size}.json`, ref = read(`references/${file}`), model = buildModel(read(`scenes/${file}`));
  near(model.bestScore, ref.exact.objective, 2e-5, `${file} best score`);
  assert.equal(model.gap(model.best) < 1e-9, true);
  for (const name of ["nothing", "exact", "greedy", "ai"]) {
    const plan = ref[name], bits = [...plan.bits].map(Number), outcome = model.outcome(bits);
    near(model.score(bits), plan.objective, 2e-5, `${file} ${name} score`);
    near(model.gap(bits), plan.gap_pct, 0.0051, `${file} ${name} gap`);
    assert.equal(model.problems(bits).length === 0, plan.feasible, `${file} ${name} rules`);
    for (const [key, value] of Object.entries(outcome)) {
      if (!(key in plan.outcome)) continue;
      if (typeof value === "number") near(value, plan.outcome[key], key === "total_capacity_mbps" ? 0.51 : key === "fairness_score" ? 6e-5 : 0.0501, `${file} ${name} ${key}`);
      else if (typeof value === "boolean") assert.equal(value, plan.outcome[key], `${file} ${name} ${key}`);
    }
    plans += 1;
  }
  // Every edit must stay usable.
  const { min, max } = EDITS[goal];
  for (const edit of [min, max]) assert.ok(Number.isFinite(buildModel(read(`scenes/${file}`), edit).bestScore), `${file} edit ${edit}`);
  problems += 1;
}
console.log(`OK: ${problems} problems and ${plans} plans match Python`);
