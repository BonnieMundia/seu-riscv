// Run every check of the explorer's chips, six processes at a time, and record the fault score
// that the page quotes (data/fault_check.json).   node test_all.js
const { spawn } = require("child_process"), fs = require("fs"), path = require("path");
const V = ["h5", "h4", "h2", "h3", "h1", "h0"];
const jobs = [...V.map((v) => ["test_faults.js", v]), ...V.map((v) => ["test_engine.js", v])];
let bad = 0, same = 0, runs = 0, golden = 0; const chips = [];
function next() {
  const j = jobs.shift(); if (!j) return;
  let out = ""; const p = spawn(process.execPath, j, { cwd: __dirname });
  p.stdout.on("data", (d) => (out += d)); p.stderr.on("data", (d) => (out += d));
  p.on("close", (code) => {
    process.stdout.write(out); if (code) { bad++; console.log("FAILED: " + j.join(" ")); }
    const m = out.match(/(\d+)\/(\d+) same outcome/); if (m) { same += +m[1]; runs += +m[2]; }
    golden += (out.match(/ PASS done /g) || []).length;
    const q = out.match(/PAIRS (.*)/); if (q) chips.push(JSON.parse(q[1]));
    done++; if (done === 12) end(); else next();
  });
}
let done = 0;
function end() {
  console.log(`\nfaults: ${same} of ${runs} end as in the RTL study; ${bad ? bad + " check(s) FAILED" : "all checks passed"}`);
  if (!bad) fs.writeFileSync(path.join(__dirname, "data", "fault_check.json"), JSON.stringify({ same, runs, golden, sample: "data/fault_sample.csv", chips: chips.sort((a, b) => (a.variant < b.variant ? -1 : 1)) }) + "\n");
  process.exit(bad ? 1 : 0);
}
for (let i = 0; i < 6; i++) next();
