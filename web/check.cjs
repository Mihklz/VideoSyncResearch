const assert = require("assert/strict"),
  ts = require("typescript");
require.extensions[".ts"] = (m, f) =>
  m._compile(
    ts.transpile(require("fs").readFileSync(f, "utf8"), {
      module: ts.ModuleKind.CommonJS,
      esModuleInterop: true,
      target: ts.ScriptTarget.ES2022,
    }),
    f,
  );
const { decide, probe, newer } = require("./model.ts");
for (const [e, v] of [
  [50, 1],
  [80, 1.04],
  [180, 1.05],
  [250, 1.05],
  [251, 0],
])
  for (const sign of [1, -1]) {
    assert.equal(decide("C", sign * e, true), v ? 1 + sign * (v - 1) : 0);
    assert.equal(decide("B", sign * e, true), +(e <= 50));
    assert.equal(decide("C", sign * e, false), +(e <= 50));
  }
assert.equal(probe(100, 145, 147, 122).theta, 35);
assert.equal(probe(100, 145, 147, 122).rtt, 20);
assert.equal(probe(100, 645, 647, 1122).theta, 35);
assert(newer(3, 2) && !newer(2, 2) && !newer(1, 2));
assert.deepEqual(
  Array.from({ length: 5 }, (_, i) => (200 * i) / 4),
  [0, 50, 100, 150, 200],
);
console.log("OK");
