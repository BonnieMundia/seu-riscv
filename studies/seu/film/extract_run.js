// The story of the film, taken from the finished chips: program W2, register x8 bit 3 flipped at cycle
// 10,000. Writes build/seu/film/run.json: which cells hold a wrong value at chosen moments, and the answers.
const fs = require("fs"), zlib = require("zlib"), path = require("path");
const X = path.join(__dirname, "..", "explorer"), OUT = path.join(__dirname, "..", "..", "..", "build", "seu", "film");
const { Engine, classify, unpack } = require(path.join(X, "engine.js"));
const p = JSON.parse(fs.readFileSync(path.join(X, "data", "programs.json"))).w2_qsort;
const HIT = { name: "cpuregs[8]:3", cycle: 10000 };
const out = { program: "w2_qsort", hit: HIT, golden: p.outputs, golden_cycles: p.cycles, answers: {} };
const load = (v) => new Engine(JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(X, "data", v + ".json.gz")))));
for (const v of ["h0", "h2"]) {
  const e = load(v), hit = e.ff[HIT.name] ?? e.ff[Object.keys(e.ff).find((n) => /regs.*\[8\]:3$/.test(n))];
  if (hit === undefined) throw new Error(v + ": flip-flop not found, e.g. " + Object.keys(e.ff).filter((n) => n.includes("[8]")).slice(0, 9));
  e.planned = [{ ff: hit, lane: 1, cycle: HIT.cycle }];
  e.load(p.image, 2);
  const net = unpack(e.chip.net, Uint16Array).length ? unpack(e.chip.net, Uint16Array) : null, snaps = [];
  let next = 0, before = 0;
  while (e.running()) {
    e.step(2 * p.cycles);
    if (e.cycle === HIT.cycle) before = e.v[e.ffs[4 * hit + 2]] & 1;
    if (v !== "h0" || e.cycle < HIT.cycle || e.cycle - HIT.cycle < next) continue;
    const wrong = []; for (let c = 0; c < net.length; c++) { const w = e.v[net[c]]; if ((w ^ (w >> 1)) & 1) wrong.push(c); }
    let ram = 0; for (let a = 0; a < e.ram[0].length; a++) ram += e.ram[0][a] !== e.ram[1][a];
    snaps.push({ cycle: e.cycle, wrong, ram }); next = snaps.length < 25 ? next + 1 : Math.ceil(next * 1.09);
  }
  out.answers[v] = { outcome: classify(e.result[1], p.outputs), output: e.result[1].outputs, cycles: e.result[1].cycles };
  if (e.result[0].outputs.join() !== p.outputs.join()) throw new Error("healthy copy is wrong");
  if (v === "h0") {
    const c = e.ffs[4 * hit + 3], x = unpack(e.chip.x, Uint16Array), y = unpack(e.chip.y, Uint16Array), t = unpack(e.chip.type, Uint8Array);
    Object.assign(out, { die_nm: e.chip.die_nm, site_nm: e.chip.site_nm, snaps, hit_cell: c, before, name: e.chip.ff_names[hit],
      cells: [...t].map((k, i) => [x[i], y[i], e.chip.types[k][1], k]), type: e.chip.types[t[c]][0] });
  }
}
fs.mkdirSync(OUT, { recursive: true });
fs.writeFileSync(path.join(OUT, "run.json"), JSON.stringify(out));
console.log(`${out.before} -> ${1 - out.before}`, out.name, out.type, out.cells[out.hit_cell], out.answers, out.cells.length, "cells", out.snaps.length, "moments");
console.log(out.snaps.filter((s, i) => i < 30 || i % 6 === 0).map((s) => `${s.cycle - HIT.cycle}:${s.wrong.length}/${s.ram}`).join(" "));
