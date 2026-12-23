// The chip in the explorer must behave like the verified simulator.
//   node test_engine.js            golden: 6 variants x 5 programs, outputs and cycle counts
const fs = require("fs"), zlib = require("zlib"), path = require("path");
const { Engine } = require("./engine.js");
const D = path.join(__dirname, "data");
const programs = JSON.parse(fs.readFileSync(path.join(D, "programs.json")));
const which = process.argv.slice(2).length ? process.argv.slice(2) : ["h0", "h1", "h2", "h3", "h4", "h5"];
let bad = 0;
for (const v of which) {
  const e = new Engine(JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(D, v + ".json.gz")))));
  for (const [w, p] of Object.entries(programs)) {
    const t = Date.now();
    e.load(p.image, 1);
    while (e.running()) e.step(2 * p.cycles);
    const r = e.result[0], ok = r.status === "done" && r.cycles === p.cycles && r.outputs.join() === p.outputs.join();
    if (!ok) bad++;
    console.log(`${v} ${w.padEnd(14)} ${ok ? "PASS" : "FAIL"} ${r.status} cycles=${r.cycles} (want ${p.cycles}) ${r.outputs} ${Date.now() - t} ms`);
  }
}
process.exit(bad ? 1 : 0);
