// Replay real runs of the study (data/fault_sample.csv: 620 per variant, drawn at random from
// campaigns E2 and E5) on the finished chips and compare the outcome with the RTL injector's.
//   node test_faults.js [h0 ...]
const fs = require("fs"), zlib = require("zlib"), path = require("path");
const { Engine, classify } = require("./engine.js");
const D = path.join(__dirname, "data");
const programs = JSON.parse(fs.readFileSync(path.join(D, "programs.json")));
const rows = fs.readFileSync(path.join(D, "fault_sample.csv"), "utf8").trim().split("\n").slice(1).map((l) => {
  const [id, variant, workload, signal, bit, cycle, outcome, cycles] = l.split(",");
  return { id, variant, workload, name: signal.slice(4) + ":" + bit, cycle: +cycle, outcome, cycles: +cycles };
});
const which = process.argv.slice(2).length ? process.argv.slice(2) : ["h0", "h1", "h2", "h3", "h4", "h5"];
let worst = 1;
for (const v of which) {
  const e = new Engine(JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(D, v + ".json.gz")))));
  const mine = rows.filter((r) => r.variant === v), here = mine.filter((r) => r.name in e.ff);
  let same = 0, sameCycles = 0; const diff = [], pairs = {};             // pairs: "RTL outcome > chip outcome" -> how often
  for (let i = 0; i < here.length; i += 31) {
    const batch = here.slice(i, i + 31), p = programs[batch[0].workload];
    e.planned = batch.map((r, k) => ({ ff: e.ff[r.name], lane: k + 1, cycle: r.cycle }));
    e.load(p.image, batch.length + 1);
    e.planned.filter((h) => h.cycle === 0).forEach((h) => e.flip(h.ff, h.lane));
    while (e.running()) e.step(2 * p.cycles);
    batch.forEach((r, k) => {
      const got = classify(e.result[k + 1], p.outputs);
      const pair = r.outcome + ">" + got; pairs[pair] = (pairs[pair] || 0) + 1;
      if (got === r.outcome) { same++; if (e.result[k + 1].cycles === r.cycles) sameCycles++; }
      else diff.push(`${r.name}@${r.cycle} rtl=${r.outcome} chip=${got}`);
    });
  }
  worst = Math.min(worst, same / here.length);
  console.log(`${v}: ${same}/${here.length} same outcome (${sameCycles} also same cycle count); ${mine.length - here.length} sites not on the finished chip`);
  console.log("PAIRS " + JSON.stringify({ variant: v, workload: mine[0].workload, drawn: mine.length, same_cycles: sameCycles, pairs, differ: diff.map((d) => d.split("@")[0]) }));
  if (diff.length) console.log("   " + diff.slice(0, 12).join("\n   "));
}
process.exit(worst < 0.98 ? 1 : 0);
