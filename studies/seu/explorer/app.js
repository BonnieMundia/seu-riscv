// app.js - the explorer: board parts, the live chip, particle strikes, guided session, controls.
const $ = (id) => document.getElementById(id);
const UM = 1e-3, SITE = [.46 * UM, 2.72 * UM];                             // placement site in mm
const DIE_Y = 1.5, CELL_H = .9 * UM;                                       // top of the silicon in mm
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const CHIPS = {
  h0: ["H0", "No protection"], h1: ["H1", "Parity on the registers"], h2: ["H2", "Error correction on the registers"],
  h3: ["H3", "Three copies of PC + control"], h4: ["H4", "H2 and H3 together"], h5: ["H5", "Three whole CPUs that vote"],
};
const PROGRAMS = {
  w1_matmul: ["W1", "Matrix multiply"], w2_qsort: ["W2", "Sort 64 numbers"], w3_crc32: ["W3", "CRC-32 check"],
  w4_attitude: ["W4", "Aircraft attitude filter"], w5_adsb_crc24: ["W5", "Aircraft message check"],
};
const UNITS = {
  regfile: ["Register file", [.22, .48, .98], "The CPU's 31 working registers, 32 bits each."],
  pc: ["Program counter", [.98, .74, .20], "Holds the address of the current and the next instruction."],
  control: ["Control state", [.72, .50, .98], "The state machine that decides what happens in the next cycle."],
  decoder: ["Decoder", [.16, .78, .70], "Remembers which instruction this is and which registers it uses."],
  alu: ["ALU registers", [.52, .82, .32], "The two numbers being worked on, and the result."],
  memif: ["Memory interface", [.93, .90, .74], "Address, data and handshake towards the memory."],
  counters: ["Counters", [.62, .56, .46], "Count cycles and instructions. No program here reads them."],
};
const OTHER = { logic: [.33, .36, .43], buffer: [.25, .28, .34], clock: [.70, .73, .80], tie: [.20, .22, .27], other: [.52, .58, .66] };
const STATES = ["Loading from memory", "Storing to memory", "Shifting", "Executing", "Reading register 2", "Reading register 1", "Fetching the next instruction"];
const ABI = "zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6".split(" ");
const SECDED = Array.from({ length: 38 }, (_, i) => i + 1).filter((i) => i & (i - 1));   // data bit n -> bit of the 39-bit word
const OUTCOME = {
  masked: ["good", "No effect", "The program still gave the right answer."],
  sdc: ["bad", "Wrong answer", "The program finished normally with a wrong answer. Nothing warned about it."],
  crash: ["bad", "Crash", "The CPU hit something illegal and stopped."],
  hang: ["bad", "Hang", "The program was still running after twice its normal time."],
  detected: ["warn", "Caught", "The error signal went up and the run stopped before the bad value was used."],
};
const hex = (v) => "0x" + (v >>> 0).toString(16).padStart(8, "0");
const fmt = (n) => Math.round(n).toLocaleString("en-US");
const esc = (t) => String(t).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));

let scene, chip, engine, cellOf, rows, live, place, prev, glow, fan;
const S = { variant: "h0", program: "w2_qsort", playing: false, speed: 2000, credit: 0, hits: [], target: null, onTarget: null, finished: null,
  strike: null, selected: -1, filter: null, pulses: [], lid: 0, lidGoal: 0, flash: null, wrongFF: 0, wrongRAM: 0, history: [], step: -1, core: "cpu_a." };
const cache = {};

// ---------- data ----------
async function chipData(v) {
  if (cache[v]) return cache[v];
  const raw = unpack(DATA.chips[v], Uint8Array);
  const text = await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
  const c = JSON.parse(text);
  for (const [k, T] of [["type", Uint8Array], ["x", Uint16Array], ["y", Uint16Array], ["net", Uint16Array], ["kind", Uint8Array], ["turn", Uint8Array]]) c[k] = unpack(c[k], T);
  return cache[v] = c;
}

async function putChip(v) {
  chip = await chipData(v);
  S.variant = v; S.selected = -1;
  engine = chip.engine || (chip.engine = new Engine(chip));
  const n = chip.cells, W = chip.die_nm[0] * 1e-6, H = chip.die_nm[1] * 1e-6;
  place = new Float32Array(n * 4); live = new Uint8Array(n * 4); glow = new Float32Array(n); prev = new Int32Array(n);
  rows = new Map(); cellOf = new Int32Array(engine.ffs.length / 4); fan = null;
  for (let i = 0; i < n; i++) {
    place[4 * i] = chip.x[i] * SITE[0] - W / 2; place[4 * i + 1] = H / 2 - chip.y[i] * SITE[1];
    place[4 * i + 2] = chip.types[chip.type[i]][1] * SITE[0]; place[4 * i + 3] = chip.kind[i];
    if (!rows.has(chip.y[i])) rows.set(chip.y[i], []);
    rows.get(chip.y[i]).push(i);
  }
  chip.ffOfCell = new Map();
  for (let f = 0; f < cellOf.length; f++) { cellOf[f] = engine.ffs[4 * f + 3]; chip.ffOfCell.set(cellOf[f], f); }
  scene.die = { y: DIE_Y + .02 * UM, cellHeight: CELL_H, row: SITE[1] * .985, W, H,
    colors: new Float32Array(chip.kinds.flatMap((k) => (UNITS[k] ? UNITS[k][1] : OTHER[k]).map((c) => c ** 2.2))) };
  scene.setCells(place, live);
  buildBoard();
  $("chip").value = v;
  restart(); showCell();
}

function restart(keep) {
  engine.planned = null;
  engine.load(DATA.programs[S.program].image, 2);
  if (!keep) S.hits = [];
  S.finished = null; S.strike = null; S.flash = null; S.history = []; S.target = null; S.onTarget = null; S.credit = 0; S.wrongFF = S.wrongRAM = 0;
  S.lastBus = null; S.pulses = []; S.core = "cpu_a.";
  for (let i = 0; i < prev.length; i++) prev[i] = engine.v[chip.net[i]];
  glow.fill(0);
  $("banner").hidden = true;
  panel(true); buttons();
}
const program = () => DATA.programs[S.program];

// ---------- names ----------
function bus(sig, width) {                                                 // nets of an RTL register, whatever this chip calls it
  const key = S.core + sig; chip.bus = chip.bus || {};
  if (chip.bus[key]) return chip.bus[key];
  const nets = [];
  for (let b = 0; b < width; b++) {
    const f = [sig, sig + "_tmr_a", S.core + sig].map((s) => engine.ff[`${s}:${b}`]).find((x) => x !== undefined);
    nets.push(f === undefined ? 0 : engine.ffs[4 * f + 2]);
  }
  return chip.bus[key] = nets;
}
function regName(r, b, v = S.variant) {
  if (v === "h0" || v === "h3") return `cpuregs[${r}]:${b}`;
  if (v === "h1") return `cpuregs.regs[${r}]:${b}`;
  if (v === "h2" || v === "h4") return `cpuregs.regs[${r}]:${SECDED[b]}`;
  return `cpu_b.cpuregs[${r}]:${b}`;
}
function regBus(r) {
  chip.regs = chip.regs || {};
  const key = S.core + r;
  return chip.regs[key] = chip.regs[key] || Array.from({ length: 32 }, (_, b) => {
    const n = S.variant === "h5" ? `${S.core}cpuregs[${r}]:${b}` : regName(r, b);
    return engine.ffs[4 * engine.ff[n] + 2];
  });
}
function asReg(name) {                                                     // flip-flop name -> {r, b} if it holds a register's data bit
  const m = name.match(/^(cpu_[abc]\.)?cpuregs(?:\.regs)?\[(\d+)\]:(\d+)$/); if (!m) return null;
  let b = +m[3];
  if (S.variant === "h2" || S.variant === "h4") b = SECDED.indexOf(b);
  return { r: +m[2], b: b < 32 ? b : -1, copy: m[1] };
}
function describe(f) {
  const name = chip.ff_names[f], unit = chip.kinds[chip.kind[cellOf[f]]];
  const copy = (name.match(/^cpu_([abc])\./) || name.match(/_tmr_([abc]):/) || [])[1];
  const which = copy ? `, copy ${copy.toUpperCase()} of three` : "";
  const g = asReg(name);
  if (g) return { title: g.b >= 0 ? `Register x${g.r} (${ABI[g.r]}), bit ${g.b}${which}` : `Register x${g.r}, check bit${which}`, unit };
  if (name[0] === "?") return { title: "Helper flip-flop, not a fault site of the study", unit };
  const [s, b] = name.replace(/^cpu_[abc]\./, "").replace(/_tmr_[abc]/, "").split(":");
  return { title: `${s}${bus(s, 2)[1] ? `, bit ${b}` : ""}${which}`, unit };
}
function sameHit(name, from, to) {                                         // the matching flip-flop in another chip
  const v = S.variant; S.variant = from; const g = asReg(name); S.variant = to;
  let out;
  if (g && g.b >= 0) out = regName(g.r, g.b, to);
  S.variant = v;
  if (out) return out;
  const names = cache[to] ? cache[to].engine.ff : {}, plain = name.replace(/^cpu_[abc]\./, "").replace(/_tmr_[abc]/, ""), [s, b] = plain.split(":");
  return [plain, `${s}_tmr_b:${b}`, `cpu_b.${plain}`].find((n) => n in names);
}
function functionAt(pc) { let f = ""; for (const [a, n] of program().functions) if (a <= pc) f = n; return f.replace(/\..*/, ""); }

// ---------- the board ----------
const part = Scene.part, bar = Scene.bar;
const LEAD = [.78, .78, .76], GOLD = [.95, .76, .38], SMD = [1, .32, 0];
function layoutTraces() {                                                  // [address lines, data lines, control], each a list of points
  const addr = [], data = [], ctl = [];
  for (let i = 0; i < 14; i++) {                                           // word address bits 2..15: over the top of the memory
    const x = 8.75 - i * .5, up = -14.2 - i * .62, far = 47 + i * .62, z = -9.5 + i * .5;
    addr.push([[x, -11.2], [x, up], [far, up], [far, z], [44.3, z]]);
  }
  for (let i = 0; i < 32; i++) { const z = (i - 15.5) * .5, j = 1.5; data.push([[11.2, z], [17 + (31 - i) * .12, z], [17 + (31 - i) * .12 + j, z + j], [31.7, z + j]]); }
  for (let i = 0; i < 3; i++) { const z = 8.25 + i * .5 - .01; ctl.push([[11.2, z], [16.6 - i * .12, z], [18.1 - i * .12, z + 1.5], [31.7, z + 1.5]]); }
  return { addr, data, ctl };
}
const TRACES = layoutTraces();
const DISPLAY = { x: 8, z: 33 };

function boardImage() {
  const k = 38, w = 100, h = 80, c = document.createElement("canvas"); c.width = w * k; c.height = h * k;
  const g = c.getContext("2d"); g.scale(k, k); g.translate(36, 34);
  g.fillStyle = "#0b3b2e"; g.fillRect(-36, -34, w, h);
  g.globalAlpha = .5; g.fillStyle = "#0e4736"; for (let x = -35; x < 64; x += 1.6) for (let z = -33; z < 46; z += 1.6) g.fillRect(x, z, 1.2, 1.2); g.globalAlpha = 1;
  const line = (pts, lw, col) => { g.lineWidth = lw; g.strokeStyle = col; g.lineJoin = g.lineCap = "round"; g.beginPath(); pts.forEach((p, i) => i ? g.lineTo(...p) : g.moveTo(...p)); g.stroke(); };
  const all = [...TRACES.addr, ...TRACES.data, ...TRACES.ctl];
  for (let i = 0; i < 8; i++) all.push([[(i - 3.5) * .5, 11.2], [(i - 3.5) * .5, 15 + Math.abs(i - 3.5) * .5], [DISPLAY.x - 21 + i * 6, 21 + Math.abs(i - 3.5) * .5], [DISPLAY.x - 21 + i * 6, 25.5]]);
  all.push([[-11.2, -8.2], [-15, -8.2], [-17.4, -14]], [[-11.2, -7.7], [-14, -7.7], [-19.6, -14]]);
  for (let i = 0; i < 3; i++) all.push([[-11.2, 5 + i * .5], [-15 - i, 5 + i * .5], [-22 - i * .5, 14 + i * 4], [-27, 14 + i * 4 + 9 - i * 2 - 2]]);
  for (const t of all) { line(t, .34, "#072a20"); line(t, .2, "#2c8a66"); }
  for (const t of [[[-30, -12], [-24, -12], [-24, -4], [-11.2, -4]], [[-30, -2], [-16, 0], [-11.2, 0]]]) line(t, 1.1, "#1d6a4e");
  g.fillStyle = "#d9b25a";                                                 // bare pads
  for (let i = 0; i < 36; i++) { const p = (i - 17.5) * .5; for (const s of [-1, 1]) { g.fillRect(s * 11.3 - .7, p - .14, 1.4, .28); g.fillRect(p - .14, s * 11.3 - .7, .28, 1.4); } }
  for (let i = 0; i < 43; i++) for (const s of [-1, 1]) g.fillRect(38 + s * 5.9 - .55, (i - 21) * .5 - .14, 1.1, .28);
  for (const [x, z] of [[-33, -31], [61, -31], [-33, 43], [61, 43]]) { g.beginPath(); g.arc(x, z, 2.5, 0, 7); g.fill(); g.fillStyle = "#0a0c0f"; g.beginPath(); g.arc(x, z, 1.5, 0, 7); g.fill(); g.fillStyle = "#d9b25a"; }
  for (let i = 0; i < 90; i++) { const x = -34 + (i * 37.7) % 96, z = -32 + (i * 23.3) % 76; if (Math.abs(x) < 13 && Math.abs(z) < 13 || x > 30 && x < 58 && Math.abs(z) < 24) continue; g.beginPath(); g.arc(x, z, .28, 0, 7); g.fill(); g.fillStyle = "#06231b"; g.beginPath(); g.arc(x, z, .13, 0, 7); g.fill(); g.fillStyle = "#d9b25a"; }
  g.fillStyle = g.strokeStyle = "#e9efe9"; g.lineWidth = .18;
  const text = (t, x, z, s, a) => { g.font = `600 ${s}px Helvetica, Arial, sans-serif`; g.textAlign = a || "center"; g.fillText(t, x, z); };
  g.strokeRect(-11.9 - .5, -12.4, 24.8, 24.8); text("U1  CPU", -12.2, -13.2, 1.5, "left");
  g.strokeRect(31, -12, 14, 24); text("U2  RAM", 31.2, 14.2, 1.5, "left"); text("OUTPUT PORT", DISPLAY.x, 43, 1.5);
  text("DONE", -31.5, 21.6, 1.2); text("TRAP", -31.5, 27.6, 1.2); text("ERROR", -31.5, 33.6, 1.2); text("Y1", -23.5, -14, 1.3); text("USB", -29, -5, 1.2);
  text("seu-riscv", 53, 38.6, 2.4); text("simulation study", 53, 41, 1.3);
  return c;
}
function label(w, h, k, draw) { const c = document.createElement("canvas"); c.width = w * k; c.height = h * k; const g = c.getContext("2d"); g.scale(k, k); draw(g); return c; }

function buildBoard() {
  const b = [], t = [], die = scene.die, side = Math.max(1.3, die.W + .52), h = side / 2;
  b.push(part([14, -.8, 6], [100, 1.58, 80], [.05, .24, .18], [0, .5, 0]));
  // CPU: open ceramic package, 144 leads
  const cer = [.40, .37, .39], M0 = [0, .7, 0];
  const ring = (o, i, y, hh, col, mat) => { const w = (o - i) / 2, m = (o + i) / 4; b.push(part([m, y, 0], [w, hh, o], col, mat), part([-m, y, 0], [w, hh, o], col, mat), part([0, y, m], [i, hh, w], col, mat), part([0, y, -m], [i, hh, w], col, mat)); };
  b.push(part([0, .75, 0], [20, .9, 20], cer, M0), part([0, 1.205, 0], [5, .01, 5], GOLD, [1, .35, 0]));
  ring(20, 5, 1.4, .4, cer, M0); ring(20, 7.4, 1.95, .7, cer, M0); ring(9, 7.4, 2.31, .04, GOLD, [1, .3, 0]);
  for (let i = 0; i < 36; i++) { const p = (i - 17.5) * .5;
    for (const s of [-1, 1]) {
      b.push(part([s * 10.25, 1.1, p], [.6, .13, .2], LEAD, [1, .3, 0]), part([s * 10.6, .6, p], [.13, 1.1, .2], LEAD, [1, .3, 0]), part([s * 11.05, .1, p], [.95, .13, .2], LEAD, [1, .3, 0]));
      b.push(part([p, 1.1, s * 10.25], [.2, .13, .6], LEAD, [1, .3, 0]), part([p, .6, s * 10.6], [.2, 1.1, .13], LEAD, [1, .3, 0]), part([p, .1, s * 11.05], [.2, .13, .95], LEAD, [1, .3, 0]));
    } }
  // die, pads and bond wires
  b.push(part([0, (1.21 + DIE_Y) / 2, 0], [side, DIE_Y - 1.21, side], [.16, .17, .22], [.55, .22, 0]));
  b.push(part([0, DIE_Y + .00001, 0], [die.W + .004, .00002, die.H + .004], [.07, .08, .11], [.2, .5, 0]));
  const n = Math.floor((side - .16) / .085);
  for (let i = 0; i < n; i++) { const p = (i - (n - 1) / 2) * .085, q = (i - (n - 1) / 2) * 4.2 / n;
    for (const [ax, s] of [[0, 1], [0, -1], [1, 1], [1, -1]]) {
      const at = (u, y, w) => ax ? [w, y, u] : [u, y, w];
      b.push(part(at(s * (h - .06), DIE_Y + .0006, p), ax ? [.065, .0012, .065] : [.065, .0012, .065], [.86, .86, .9], [1, .35, 0]));
      b.push(part(at(s * 3.05, 1.606, q), ax ? [.13, .012, .9] : [.9, .012, .13], GOLD, [1, .3, 0]));
      let last = null;
      for (let k = 0; k <= 10; k++) { const e = k / 10, u = (h - .06) * (1 - e) + 2.8 * e, y = DIE_Y * (1 - e) + 1.61 * e + .34 * Math.sin(Math.PI * Math.min(1, e * 1.05)) * (1 - e * .35), pt = at(s * u, y, p * (1 - e) + q * e); if (last) t.push(bar(last, pt, .024, GOLD, [1, .25, 0])); last = pt; }
    } }
  // memory chip
  b.push(part([38, .75, 0], [10.2, 1.1, 22.2], [.075, .078, .085], [0, .55, 0]));
  for (let i = 0; i < 43; i++) for (const s of [-1, 1]) { const z = (i - 21) * .5; b.push(part([38 + s * 5.3, .7, z], [.4, .13, .2], LEAD, [1, .3, 0]), part([38 + s * 5.5, .4, z], [.13, .7, .2], LEAD, [1, .3, 0]), part([38 + s * 5.85, .1, z], [.7, .13, .2], LEAD, [1, .3, 0])); }
  // display, connector, regulator, crystal, capacitors
  b.push(part([DISPLAY.x, 3, DISPLAY.z], [54, 6, 15], [.055, .058, .065], [0, .35, 0]));
  b.push(part([-32.5, 1.7, -7], [7.5, 3.2, 9], [.72, .73, .75], [1, .28, 0]), part([-36.3, 1.7, -7], [.1, 2.2, 7.6], [.05, .05, .06], [0, .8, 0]));
  b.push(part([-23, .95, -5], [3.4, 1.6, 6.4], [.07, .07, .08], [0, .5, 0]), part([-20.9, .3, -5], [1, .35, 3], LEAD, [1, .3, 0])); for (const z of [-7.3, -5, -2.7]) b.push(part([-25.1, .3, z], [1, .35, .8], LEAD, [1, .3, 0]));
  b.push(part([-18.5, 1.1, -15.8], [8, 1.9, 3.3], [.80, .81, .82], [1, .2, 0]), part([-18.5, .15, -15.8], [8.6, .2, 3.9], [.7, .7, .7], [1, .4, 0]));
  t.push(part([-28, 3.2, -22], [6.6, 6, 6.6], [.76, .77, .79], [1, .3, 0]), part([-28, 6.21, -22], [5.6, .04, 5.6], [.55, .56, .58], [1, .45, 0])); b.push(part([-28, .3, -22], [7.2, .6, 7.2], [.06, .06, .07], [0, .6, 0]));
  const cap = (x, z, r) => { const [w, d] = r ? [.9, 1.8] : [1.8, .9]; b.push(part([x, .45, z], [w, .8, d], [.62, .47, .33], SMD.map((v, i) => i ? v : 0))); for (const s of [-1, 1]) b.push(part(r ? [x, .45, z + s * .85] : [x + s * .85, .45, z], r ? [.94, .84, .35] : [.35, .84, .94], [.85, .85, .84], [1, .3, 0])); };
  for (const [x, z, r] of [[-14, -11, 1], [-14.5, 2, 1], [-14.5, 11, 1], [-5, 14.3], [4, 14.6], [9, 14.2], [-6, -14.4], [27, -9.5, 1], [27, 14, 0], [50, 16, 0], [36, 16.5, 0], [41, 16.5, 0]]) cap(x, z, r);
  for (const [x, z] of [[-26, 18], [-26, 24], [-26, 30]]) { b.push(part([x, .35, z], [2, .6, 1.1], [.08, .08, .09], [0, .5, 0])); }
  scene.setParts(b, t);
  for (const im of scene.images) scene.gl.deleteTexture(im.t); scene.images = [];
  scene.addImage(boardImage(), [-36, -34, 100, 80], .005, .42);
  scene.addImage(label(10, 22, 40, (g) => { g.translate(5, 11); g.rotate(-Math.PI / 2); g.fillStyle = "#b9bdc4"; g.textAlign = "center"; g.font = "600 1.7px Helvetica, Arial"; g.fillText("RAM 64 KB", 0, -.6); g.font = "1.1px Helvetica, Arial"; g.fillText("16K x 32, ECC", 0, 1.3); g.beginPath(); g.arc(-9.3, 3.6, .5, 0, 7); g.fill(); }), [33, -11, 10, 22], 1.302, .6);
  S.lidImage = scene.addImage(label(9, 9, 60, (g) => { g.fillStyle = "#3a3d42"; g.textAlign = "center"; g.font = "700 1.25px Helvetica, Arial"; g.fillText("PicoRV32", 4.5, 3.6); g.font = ".85px Helvetica, Arial"; g.fillText(CHIPS[S.variant][0] + "  RV32I  SKY130", 4.5, 5.1); g.fillText("simulation only", 4.5, 6.4); }), [0, 0, 9, 9], 0, .5);
}

const SEG = [[0, -4, 3.4, .75], [2, -2, .75, 3.3], [2, 2, .75, 3.3], [0, 4, 3.4, .75], [-2, 2, .75, 3.3], [-2, -2, .75, 3.3], [0, 0, 3.4, .75]];
const DIGIT = { "-": 64 }; "3f 06 5b 4f 66 6d 7d 07 7f 6f 77 7c 39 5e 79 71".split(" ").forEach((h, i) => { DIGIT[i.toString(16)] = parseInt(h, 16); });
function liveParts() {
  const o = [], r = engine.result[1], shown = r.outputs.length ? r.outputs[r.outputs.length - 1] : "--------";
  const wrong = r.outputs.length && r.outputs.some((v, i) => v !== program().outputs[i]);
  [...shown].forEach((ch, i) => SEG.forEach(([x, z, w, d], k) => {
    const on = DIGIT[ch] >> k & 1, col = wrong ? [1, .14, .12] : [.35, 1, .45];
    o.push(part([DISPLAY.x - 21 + i * 6 + x, 6.02, DISPLAY.z + z], [w, .06, d], on ? col : [.11, .12, .125], [0, .5, on ? (ch === "-" ? .5 : 2.2) : 0]));
  }));
  const led = (x, z, on, col) => o.push(part([x, .8, z], [1.3, .5, 1.05], on ? col : col.map((c) => c * .25 + .1), [0, .3, on ? 5 : 0]));
  led(-26, 18, r.status === "done", [.3, 1, .4]); led(-26, 24, r.status === "trap", [1, .2, .15]); led(-26, 30, r.status === "detected", [1, .7, .15]);
  const L = S.lid, e = L * L * (3 - 2 * L), x = -23 * e, z = 9.5 * e, y = 2.45 * (1 - e) + .15 * e + 9 * Math.sin(Math.PI * e);
  o.push(part([x, y, z], [9, .25, 9], [.80, .79, .76], [1, .33, 0]));
  Object.assign(S.lidImage, { rect: [x - 4.5, z - 4.5, 9, 9], y: y + .127 });
  scene.setLive(o);
}

// ---------- signals travelling along the board ----------
function sendPulses(b, slow) {
  const life = slow ? .5 : .28, add = (pts, back, col) => { if (S.pulses.length < 260) S.pulses.push({ pts: back ? [...pts].reverse() : pts, t: 0, life, col }); };
  TRACES.addr.forEach((p, i) => { if (b.addr >> (i + 2) & 1) add(p, false, [1, .62, .16]); });
  add(TRACES.ctl[0], false, [1, .62, .16]);
  if (b.addr < 0x10000) TRACES.data.forEach((p, i) => { if (b.data >>> i & 1) add(p, !b.write, b.write ? [1, .3, .55] : [.25, .8, 1]); });
}
function along(pts, e) {
  let total = 0; const seg = pts.slice(1).map((p, i) => { const l = Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1]); total += l; return l; });
  let d = e * total;
  for (let i = 0; i < seg.length; i++) { if (d <= seg[i] || i === seg.length - 1) { const k = seg[i] ? Math.min(1, d / seg[i]) : 0; return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, .16, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k]; } d -= seg[i]; }
}

// ---------- running the chip ----------
function advance(dt) {
  if (!S.playing || S.strike || S.finished) return;
  const seek = S.target !== null, want = seek ? 1e9 : Math.min(S.credit + S.speed * dt, S.speed * .1 + 1), limit = 2 * program().cycles, end = performance.now() + (seek ? 24 : 10);
  let n = 0;
  while (n + 1 <= want) {
    engine.step(limit); n++;
    if (engine.bus && engine.bus[1]) S.lastBus = { ...engine.bus[1], cycle: engine.cycle };
    if (engine.result[1].status !== "running") return finish();
    if (seek && engine.cycle >= S.target) { const f = S.onTarget; S.target = S.onTarget = null; S.credit = 0; if (f) f(); else play(false); return; }
    if ((n & 63) === 0 && performance.now() > end) { S.credit = 0; return; }
  }
  S.credit = seek ? 0 : want - n;
}
function finish() {
  S.finished = engine.result[1]; S.playing = false; S.target = S.onTarget = null;
  const r = S.finished, struck = S.hits.length > 0, o = struck ? classify(r, program().outputs) : "masked";
  let [tone, title, text] = OUTCOME[o];
  if (!struck) { title = "Finished"; text = "Right answer. Nothing hit the chip in this run."; }
  else if (o === "masked") {
    const u = chip.kinds[chip.kind[cellOf[S.hits[0].ff]]];
    text += S.variant === "h5" ? " The other two CPUs outvote a bad copy." : ["h2", "h4"].includes(S.variant) && u === "regfile" ? " On this chip a bad register bit is corrected whenever it is read." : ["h3", "h4"].includes(S.variant) && ["pc", "control"].includes(u) ? " The other two copies outvoted the bad one." : "";
  }
  $("banner").className = "card " + tone; $("banner").hidden = false;
  const got = r.outputs.join(" ") || "nothing";
  $("banner").innerHTML = `<b>${title}</b><p>${text}</p><dl><dt>Chip's answer</dt><dd class="mono">${got}</dd><dt>Right answer</dt><dd class="mono">${program().outputs.join(" ")}</dd><dt>Stopped at cycle</dt><dd>${fmt(r.cycles)} <span class="dim">(normal: ${fmt(program().cycles)})</span></dd></dl>`;
  S.outcome = o;
  if (S.afterRun) { const f = S.afterRun; S.afterRun = null; f(o, r); }
  buttons(); panel(true);
}
function play(on) { if (S.finished && on) restart(); S.playing = on; buttons(); }
function runTo(cycle, then) { S.target = cycle; S.onTarget = then || null; S.playing = true; buttons(); }

function strike(f) {                                                       // fire a particle at flip-flop number f
  if (S.strike) return;
  if (S.finished) restart();
  S.lidGoal = 1;
  const c = cellOf[f], p = [place[4 * c] + place[4 * c + 2] / 2, DIE_Y + CELL_H, place[4 * c + 1] - SITE[1] / 2];
  S.selected = c; S.strike = { f, p, t: 0, resume: S.playing }; showCell(); buttons();
}
function hitNow() {
  const { f, p, resume } = S.strike, name = chip.ff_names[f];
  S.strike = null; S.flash = { p, t: 0 };
  S.hits.push({ ff: f, name, cycle: engine.cycle, variant: S.variant });
  const m = name.match(/^cpu_[abc]\./); if (m) { S.core = m[0]; }
  engine.flip(f, 1); engine.check(2 * program().cycles);
  S.playing = resume || S.runAfterHit; S.runAfterHit = false;
  if (engine.result[1].status !== "running") finish();
  buttons(); showCell(); panel(true);
}
function randomFF(unit) {
  const list = chip.ff_names.map((n, i) => i).filter((i) => chip.ff_names[i][0] !== "?" && (!unit || chip.kinds[chip.kind[cellOf[i]]] === unit));
  return list[Math.floor(Math.random() * list.length)];
}

// ---------- drawing the live state ----------
function updateCells(dt) {
  const v = engine.v, n = chip.cells, fade = Math.exp(-dt * 5), want = S.filter, calm = S.hits.length && scene.cam.dist > .2 ? 130 : 0;   // after a hit the healthy cells step back
  for (let i = 0; i < n; i++) {
    const w = v[chip.net[i]], k = 4 * i;
    if (((w ^ prev[i]) & 2) !== 0) glow[i] = 1; else glow[i] *= fade;
    prev[i] = w;
    live[k] = w & 2 ? 255 : 0; live[k + 1] = glow[i] * 255; live[k + 2] = ((w >> 1) ^ w) & 1 ? 255 : 0;
    live[k + 3] = want && chip.kinds[chip.kind[i]] !== want && !live[k + 2] ? 255 : live[k + 2] ? 0 : calm;
  }
  scene.updateCells(live);
}
let metalKey = "";
function updateMetal() {                                                   // real wiring inside the cells near the camera
  const c = scene.cam; if (c.dist > .16) { metalKey = ""; return; }
  const key = [S.variant, (c.at[0] / c.dist * 6) | 0, (c.at[2] / c.dist * 6) | 0, (Math.log(c.dist) * 4) | 0].join();
  if (key === metalKey) return; metalKey = key;
  const out = [], R = Math.min(.05, c.dist * .75), LI = [.50, .45, .55], M1 = [.60, .66, .78];
  for (const [y, list] of rows) {
    if (Math.abs(scene.die.H / 2 - y * SITE[1] - c.at[2]) > R + SITE[1]) continue;
    for (const i of list) {
      const x0 = place[4 * i], z0 = place[4 * i + 1], w = place[4 * i + 2]; if (Math.abs(x0 + w / 2 - c.at[0]) > R * 1.5 + w) continue;
      const turn = chip.turn[i], fx = turn === 1 || turn === 2, fy = turn === 1 || turn === 3;
      for (const [layer, a, b, d, e] of chip.types[chip.type[i]][2]) {
        const xa = (fx ? w - d * 1e-6 : a * 1e-6), xb = (fx ? w - a * 1e-6 : d * 1e-6), ya = fy ? SITE[1] - e * 1e-6 : b * 1e-6, yb = fy ? SITE[1] - b * 1e-6 : e * 1e-6;
        const [yy, hh] = layer ? [1.38, .36] : [.94, .10];
        for (const q of part([x0 + (xa + xb) / 2, DIE_Y + (yy + hh / 2) * UM, z0 - (ya + yb) / 2], [xb - xa, hh * UM, yb - ya], layer ? M1 : LI, [.8, .38, 0])) out.push(q);
      }
    }
  }
  scene.setMetal(out);
}
function updateGlow(dt) {
  const g = [], d = scene.cam.dist, streak = (a, b, w, col, k) => g.push(...a, w, ...b, 2 + k, ...col, 1), dot = (a, w, col, k) => g.push(...a, w, a[0] + 1e-9, a[1], a[2], k, ...col, 1);
  S.pulses = S.pulses.filter((p) => (p.t += dt) < p.life);
  if (d > 6) for (const p of S.pulses) { const e = p.t / p.life; streak(along(p.pts, Math.max(0, e - .05)), along(p.pts, e), .28, p.col, 1.5); }
  if (S.strike) {
    const s = S.strike; if (!scene.goal) s.t += dt / (REDUCED ? .15 : 1);          // wait until the camera has arrived
    const m = scene.view, from = V.add(s.p, V.add(V.mul([m[0], m[4], m[8]], d * .5), V.add(V.mul([m[1], m[5], m[9]], d * .42), V.mul([m[2], m[6], m[10]], d * .2)))), e = Math.min(1, s.t) ** 1.4, at = V.add(from, V.mul(V.sub(s.p, from), e)), tail = V.add(from, V.mul(V.sub(s.p, from), Math.max(0, e - .22)));
    streak(tail, at, d * .007, [.45, .8, 1], 1.6); streak(tail, at, d * .002, [1, 1, 1], 3); dot(at, d * .02, [.7, .9, 1], 1.6);
    if (s.t >= 1) hitNow();
  }
  if (S.flash) {
    const f = S.flash; f.t += dt / 1.1; if (f.t >= 1) S.flash = null;
    else { const k = (1 - f.t) ** 2; dot(V.add(f.p, [0, UM, 0]), d * (.03 + .11 * f.t), [1, .45, .25], k * 1.6); dot(V.add(f.p, [0, UM, 0]), d * .03, [1, 1, .9], k * 2.4); }
  }
  if (S.selected >= 0 && d < 3) {                                          // real connections of the chosen cell, drawn straight
    const i = S.selected, mid = (c) => [place[4 * c] + place[4 * c + 2] / 2, DIE_Y + 1.8 * UM, place[4 * c + 1] - SITE[1] / 2], a = mid(i), bad = live[4 * i + 2] > 0;
    for (const c of fanout(chip.net[i])) streak(a, mid(c), d * .0011, live[4 * c + 2] ? [1, .15, .2] : bad ? [1, .5, .3] : [.5, .75, 1], .55);
    const w = place[4 * i + 2] / 2 + d * .004, e = SITE[1] / 2 + d * .004, C = [1, .95, .7]; const q = [[-w, -e], [w, -e], [w, e], [-w, e]].map(([x, z]) => [a[0] + x, a[1], a[2] + z]);
    for (let k = 0; k < 4; k++) streak(q[k], q[(k + 1) % 4], d * .002, C, 1.3);
  }
  scene.setGlow(g);
}
function fanout(net) {
  if (!fan) {                                                              // net -> cells that read it
    fan = new Map(); const at = new Map(); for (let i = 0; i < chip.cells; i++) if (chip.kinds[chip.kind[i]] === "logic") at.set(chip.net[i], i);
    const add = (n, c) => { if (c === undefined) return; if (!fan.has(n)) fan.set(n, []); fan.get(n).push(c); }, L = engine.logic;
    for (let p = 0; p < L.length;) { const k = chip.func_inputs[L[p]], c = at.get(L[p + 1]); for (let j = 0; j < k; j++) add(L[p + 2 + j], c); p += 2 + k; }
    for (let f = 0; f < cellOf.length; f++) { add(engine.ffs[4 * f], cellOf[f]); if (engine.ffs[4 * f + 1] !== NOTHING) add(engine.ffs[4 * f + 1], cellOf[f]); }
  }
  return (fan.get(net) || []).slice(0, 60);
}

// ---------- panels ----------
let lastPanel = 0;
function panel(force) {
  const now = performance.now(); if (!force && now - lastPanel < 110) return; lastPanel = now;
  const e = engine, r = e.result[1], pc = e.readLane(bus("reg_pc", 32), 1) >>> 0, pc0 = e.readLane(bus("reg_pc", 32), 0) >>> 0;
  const st = e.readLane(bus("cpu_state", 8), 1) & 255, i = Math.log2(st);
  const state = r.status === "trap" || st === 128 ? "Stopped (trap)" : Number.isInteger(i) ? STATES[i] : st ? "Illegal state" : "No valid state";
  const asm = program().asm[pc];
  $("asm").textContent = asm || "not a program address"; $("asm").className = "mono big" + (pc !== pc0 ? " bad" : "");
  $("func").textContent = asm ? functionAt(pc) + "()" : "outside the program"; $("pc").textContent = hex(pc); $("pc").className = "mono" + (pc !== pc0 ? " bad" : "");
  $("state").textContent = state;
  const b = S.lastBus;
  $("bus").innerHTML = b ? (b.addr >= 0x10000000 ? `<span class="tag wr">OUTPUT</span> <span class="mono">${hex(b.data)}</span>` : b.write ? `<span class="tag wr">WRITE</span> <span class="mono">${hex(b.data)} → ${hex(b.addr)}</span>` : `<span class="tag rd">${b.instr ? "FETCH" : "READ"}</span> <span class="mono">${hex(b.addr)} → ${hex(b.data)}</span>`) : "–";
  let html = "";
  for (let k = 1; k < 32; k++) { const n = regBus(k), v = e.readLane(n, 1), g = e.readLane(n, 0); html += `<div class="${v !== g ? "bad" : v ? "" : "zero"}" data-r="${k}" title="x${k}${v !== g ? ": should be " + hex(g) : ""}"><i>${ABI[k]}</i>${(v >>> 0).toString(16).padStart(8, "0")}</div>`; }
  $("regs").innerHTML = html;
  let bad = 0; for (let f = 0; f < cellOf.length; f++) { const w = e.v[e.ffs[4 * f + 2]]; bad += (w ^ (w >> 1)) & 1; }
  let ram = 0; const A = e.ram[0], B = e.ram[1]; if (S.hits.length) for (let k = 0; k < A.length; k++) if (A[k] !== B[k]) ram++;
  S.wrongFF = bad; S.wrongRAM = ram;
  if (S.hits.length && S.playing) { S.history.push(bad); if (S.history.length > 160) S.history.shift(); }
  $("spread").hidden = !S.hits.length;
  if (S.hits.length) {
    $("wrong").innerHTML = `<b class="${bad ? "bad" : "ok"}">${fmt(bad)}</b> of ${fmt(cellOf.length)} flip-flops and <b class="${ram ? "bad" : "ok"}">${fmt(ram)}</b> memory words differ from the healthy chip`;
    const c = $("spark"), g = c.getContext("2d"), W = c.width = c.clientWidth * 2, H = c.height = c.clientHeight * 2, top = Math.max(4, ...S.history); g.strokeStyle = "#ff5a64"; g.lineWidth = 3; g.beginPath();
    S.history.forEach((v, k) => { const x = k / 159 * W, y = H - 4 - v / top * (H - 8); k ? g.lineTo(x, y) : g.moveTo(x, y); }); g.stroke();
    $("hits").innerHTML = S.hits.map((h) => `<li>${esc(describe(h.ff).title)} <span class="dim">at cycle ${fmt(h.cycle)}</span></li>`).join("");
  }
  const total = program().cycles; $("cycle").textContent = fmt(e.cycle); $("total").textContent = fmt(total);
  $("bar").style.width = Math.min(100, e.cycle / total * 100) + "%"; $("bar").className = e.cycle > total ? "over" : "";
  $("marks").innerHTML = S.hits.map((h) => `<i style="left:${Math.min(100, h.cycle / total * 100)}%"></i>`).join("");
}
function showCell() {
  const i = S.selected, box = $("cell"); box.hidden = i < 0; if (i < 0) return;
  const f = chip.ffOfCell.get(i), kind = chip.kinds[chip.kind[i]], type = chip.types[chip.type[i]], net = engine.v[chip.net[i]], v = net >> 1 & 1, wrong = (net ^ net >> 1) & 1;
  const what = f !== undefined ? describe(f).title : { logic: "Logic gate", buffer: "Buffer: only repeats a signal", clock: "Clock tree: carries the clock", tie: "Constant 0 or 1" }[kind] || "Flip-flop";
  const siteHere = f !== undefined && chip.ff_names[f][0] !== "?";
  box.innerHTML = `<button class="x" aria-label="Close">×</button><b>${esc(what)}</b><p>${UNITS[kind] ? UNITS[kind][0] + ". " + UNITS[kind][2] : f === undefined ? "Not a storage cell, so this study's faults never start here." : "Copy of a value kept elsewhere."}</p>
  <dl><dt>Library cell</dt><dd class="mono">${type[0]}</dd><dt>Size</dt><dd>${(type[1] * .46).toFixed(2)} × 2.72 µm</dd><dt>Value now</dt><dd class="mono ${wrong ? "bad" : ""}">${v}${wrong ? " (wrong)" : ""}</dd></dl>${siteHere ? `<button class="hit" ${S.strike ? "disabled" : ""}>Hit this flip-flop</button>` : ""}`;
  box.querySelector(".x").onclick = () => { S.selected = -1; showCell(); };
  if (siteHere) box.querySelector(".hit").onclick = () => { S.runAfterHit = true; strike(f); };
}
function buttons() { $("play").textContent = S.playing ? "Pause" : S.finished ? "Run again" : "Run"; $("strike").disabled = !!S.strike; }

// ---------- camera views ----------
const VIEWS = {
  board: { at: [13, 0, 6], dist: 132, yaw: .32, pitch: .82 }, package: { at: [0, 1.4, 0], dist: 21, yaw: .5, pitch: .72 },
  die: () => ({ at: [0, DIE_Y, scene.die.H * .05], dist: 2.05 * scene.die.H, yaw: 0, pitch: 1.32 }),
  cell: () => { let i = S.selected; if (i < 0) i = cellOf[engine.ff[regName(8, 3)]]; return { at: [place[4 * i] + place[4 * i + 2] / 2, DIE_Y, place[4 * i + 1] - SITE[1] / 2], dist: .042, yaw: .25, pitch: .95 }; },
};
function view(name, s) {
  const v = { ...(typeof VIEWS[name] === "function" ? VIEWS[name]() : VIEWS[name]) }, tall = scene.canvas.clientHeight / scene.canvas.clientWidth;
  if (name !== "cell") v.dist = Math.min(210, v.dist * Math.max(1, 1.3 * tall));   // narrow window: step back so that it all fits
  if (tall > 1.1) v.at = V.add(v.at, V.mul([Math.sin(v.yaw), 0, Math.cos(v.yaw)], v.dist * .11));   // the lower part of a phone is covered by text
  if (name !== "board") S.lidGoal = 1; else if (S.step === 0) S.lidGoal = 0; scene.fly(v, REDUCED ? .01 : s || 2.2); }

const TAGS = [["CPU chip", [0, 2.6, -8], 40, 400], ["Memory, 64 KB", [38, 1.4, -8], 40, 400], ["Answer display", [DISPLAY.x, 6.2, DISPLAY.z + 9.5], 40, 400], ["Address wires", [30, .2, -19], 40, 400], ["Data wires", [23, .2, 7], 40, 400], ["Clock crystal", [-18.5, 2.2, -18], 40, 400], ["Power", [-32, 3.4, -3], 40, 400],
  ["Ceramic package", [-6.8, 2.4, -6], 9, 40], ["Bond wires (gold)", [2.2, 1.9, 1.4], 4, 40], ["The die", [0, 1.55, 0], 4, 40]];
function tags() {
  const d = scene.cam.dist;
  TAGS.forEach((t, i) => { const el = $("tags").children[i], p = d > t[2] && d < t[3] ? scene.project(t[1]) : null; el.hidden = !p; if (p) el.style.transform = `translate(${p[0]}px,${p[1]}px) translate(-50%,-50%)`; });
  const px = scene.canvas.clientHeight / (2 * Math.tan(.31) * d); let u = Math.pow(10, Math.floor(Math.log10(150 / px))); for (const k of [5, 2]) if (u * k * px <= 150) { u *= k; break; }
  $("scale").style.width = u * px + "px"; $("scale").textContent = u >= 1 ? `${+u.toPrecision(1)} mm` : `${+(u * 1000).toPrecision(1)} µm`;
}

// ---------- many hits: a real small campaign ----------
const C = { on: false, engine: null, tally: null, n: 0 };
function wilson(k, n) { if (!n) return [0, 1]; const z = 1.959964, p = k / n, d = 1 + z * z / n, m = (p + z * z / (2 * n)) / d, h = z / d * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return [Math.max(0, m - h), Math.min(1, m + h)]; }
function campaign(on) {
  C.on = on; $("many").textContent = on ? "Stop" : C.n ? "Continue" : "Start firing";
  if (on && (C.variant !== S.variant || C.program !== S.program || !C.engine)) { C.variant = S.variant; C.program = S.program; C.engine = new Engine(chip); C.sites = chip.ff_names.map((n, i) => i).filter((i) => chip.ff_names[i][0] !== "?"); C.tally = { masked: 0, sdc: 0, crash: 0, hang: 0, detected: 0 }; C.n = 0; C.busy = false; S.playing = false; buttons(); }
  showCampaign();
}
function resetCampaign() { C.on = C.busy = false; C.engine = null; C.n = 0; C.tally = null; $("many").textContent = "Start firing"; showCampaign(); }
function runCampaign() {
  if (!C.on) return;
  const p = DATA.programs[C.program], e = C.engine, end = performance.now() + 22;
  while (performance.now() < end) {
    if (!C.busy) { e.planned = Array.from({ length: 31 }, (_, k) => ({ lane: k + 1, ff: C.sites[Math.floor(Math.random() * C.sites.length)], cycle: Math.floor(Math.random() * p.cycles) })); e.load(p.image, 32); for (const h of e.planned) if (h.cycle === 0) e.flip(h.ff, h.lane); C.busy = true; }
    for (let k = 0; k < 40 && C.busy; k++) { e.step(2 * p.cycles); if (!e.running()) { for (let l = 1; l < 32; l++) C.tally[classify(e.result[l], p.outputs)]++; C.n += 31; C.busy = false; } }
  }
  showCampaign();
}
function showCampaign() {
  const t = C.tally || { masked: 0, sdc: 0, crash: 0, hang: 0, detected: 0 }, n = C.n, bad = t.sdc + t.crash + t.hang, [lo, hi] = wilson(bad, n), pct = (x) => (100 * x).toFixed(1);
  const names = { masked: ["No effect", "#4fbf7a"], detected: ["Caught", "#f0b03a"], sdc: ["Wrong answer", "#ff5a64"], crash: ["Crash", "#d0408f"], hang: ["Hang", "#9b6bf2"] };
  $("tally").innerHTML = Object.entries(names).map(([k, [l, c]]) => `<div><span>${l}</span><em><i style="width:${n ? 100 * t[k] / n : 0}%;background:${c}"></i></em><b>${fmt(t[k])}</b></div>`).join("");
  $("rate").innerHTML = n ? `<b>${pct(bad / n)}%</b> of ${fmt(n)} hits failed <span class="dim">[95%: ${pct(lo)} to ${pct(hi)}]</span>` : C.on ? "First 31 hits are running…" : "No hits yet.";
  const s = (DATA.published[S.variant] || {})[S.program];
  $("study").innerHTML = s ? `The study measured <b>${pct(s.rate)}%</b> [${pct(s.ci[0])} to ${pct(s.ci[1])}] with ${fmt(s.runs)} hits on this chip and program.` : "The study did not measure this chip with this program using hits anywhere on the chip.";
  $("hours").style.width = C.busy ? Math.min(100, C.engine.cycle / DATA.programs[C.program].cycles * 50) + "%" : "0";
}

// ---------- the guided session ----------
const HIT = { r: 8, b: 3, cycle: 10000 };
async function scenario(v, then) {                                         // same program, same hit, another chip
  if (S.variant !== v || S.program !== "w2_qsort") { S.program = "w2_qsort"; $("program").value = S.program; await putChip(v); } else restart();
  resetCampaign();
  setSpeed(6000); S.selected = cellOf[engine.ff[regName(HIT.r, HIT.b)]]; showCell(); view("cell", 1.8);
  runTo(HIT.cycle, () => { S.runAfterHit = true; S.afterRun = then || null; strike(engine.ff[regName(HIT.r, HIT.b)]); });
}
const outcomeLine = (o, r) => o === "masked" ? "Right answer." : o === "sdc" ? `It printed ${r.outputs.join(" ")}. The right answer is ${program().outputs.join(" ")}.` : OUTCOME[o][2];
const TOUR = [
  { t: "A small computer", d: "The CPU is under the metal lid in the middle. Beside it is the memory, and at the front the display that shows the program's answer. Drag to look around, scroll to zoom.", go() { S.program = "w2_qsort"; $("program").value = S.program; restart(); S.lidGoal = 0; S.selected = -1; showCell(); setSpeed(30); view("board"); } },
  { t: "It runs a real program", d: "The program sorts 64 numbers. Orange pulses are addresses leaving the CPU, blue pulses are data coming back, pink pulses are data being stored. One wire carries one bit, and a pulse means that bit is 1.", go() { setSpeed(12); view("board"); play(true); } },
  { t: "Under the lid", d: "Gold wires thinner than a hair join the package to the die, the small square of silicon in the centre. The die is where everything happens.", go() { setSpeed(400); view("package"); play(true); } },
  { t: "The chip itself", d: () => `These are the ${fmt(chip.cells)} working cells of our finished layout, each where the design tools placed it. Colours show which unit a storage cell belongs to. Cells flash when their value changes: this is the chip's own logic, running now.`, go() { setSpeed(400); view("die"); play(true); } },
  { t: "One bit of memory", d: "This cell is a flip-flop. It stores a single 0 or 1: bit 3 of register x8. You are looking at the real metal wiring inside it. It is a few thousandths of a millimetre wide.", go() { S.selected = cellOf[engine.ff[regName(8, 3)]]; showCell(); setSpeed(60); view("cell", 3); play(true); } },
  { t: "A particle strikes", d: "At clock cycle 10,000 a particle flips that bit. Nothing is damaged, but the stored value is now wrong. Red marks everything that differs from a healthy chip.", go() { scenario("h0", (o, r) => say(`The run has ended: <b>${OUTCOME[o][1].toLowerCase()}</b>. ${outcomeLine(o, r)}`)); } },
  { t: "Watch the damage spread", d: "The same hit again, seen from above and slowed down. Follow the red: other cells read the bad bit and pass it on.", go() { restart(); S.selected = cellOf[engine.ff[regName(8, 3)]]; showCell(); setSpeed(500); view("die"); runTo(HIT.cycle, () => { S.runAfterHit = true; strike(engine.ff[regName(8, 3)]); }); } },
  { t: "Protection 1: error correction", d: "This is chip H2, a different layout. Each register carries seven extra bits, enough to find and repair one bad bit. Same program, same hit.", go() { scenario("h2", (o, r) => say(`The run has ended: <b>${OUTCOME[o][1].toLowerCase()}</b>. ${outcomeLine(o, r)}`)); } },
  { t: "Protection 2: three CPUs", d: "Chip H5 holds three complete CPUs and takes a majority vote. It is the safest and by far the biggest. The hit lands in one of the three.", go() { scenario("h5", (o, r) => say(`The run has ended: <b>${OUTCOME[o][1].toLowerCase()}</b>. ${outcomeLine(o, r)}`)); } },
  { t: "One hit is luck", d: "Most hits do nothing, so a single one proves little. The study fired __RUNS__. Press Start firing in the panel to run your own campaign and compare it with the measured rate.", async go() { if (S.variant !== "h0") await putChip("h0"); else restart(); S.selected = -1; showCell(); view("die"); tab("campaign"); document.body.classList.add("details"); } },
  { t: "Your turn", d: "Choose any chip and program, click any cell on the die, and hit it. Try the same spot on two different chips.", go() { tab("inside"); view("die"); setSpeed(2000); } },
];
function say(extra) { const s = TOUR[S.step]; $("tourText").innerHTML = (typeof s.d === "function" ? s.d() : s.d) + (extra ? `</p><p class="result">${extra}` : ""); }
async function goStep(n) {
  S.step = Math.max(0, Math.min(TOUR.length - 1, n)); S.afterRun = null; S.runAfterHit = false; if (C.on) campaign(false); if (S.step !== 9) { tab("inside"); document.body.classList.remove("details"); }
  const s = TOUR[S.step]; $("tour").hidden = false; $("openTour").hidden = true; $("tourTitle").textContent = s.t; $("tourNo").textContent = `${S.step + 1} of ${TOUR.length}`; $("back").disabled = S.step === 0; $("next").textContent = S.step === TOUR.length - 1 ? "Explore freely" : "Next"; $("next").disabled = $("back").disabled = true;
  await s.go(); say(); $("next").disabled = false; $("back").disabled = S.step === 0;
}
function closeTour() { $("tour").hidden = true; $("openTour").hidden = false; S.step = -1; }
function tab(name) { for (const n of ["inside", "campaign"]) { $(n).hidden = n !== name; $("tab-" + n).setAttribute("aria-selected", n === name); } if (name === "campaign") showCampaign(); else if (C.on) campaign(false); }

// ---------- controls ----------
const SPEEDS = [2, 200000];
function setSpeed(v) { S.speed = v; $("speed").value = 100 * Math.log(v / SPEEDS[0]) / Math.log(SPEEDS[1] / SPEEDS[0]); $("speedText").textContent = v < 1000 ? `${Math.round(v)} cycles/s` : `up to ${fmt(Math.round(v / 100) * 100)} cycles/s`; }
function wire() {
  for (const [k, [a, b]] of Object.entries(CHIPS)) $("chip").add(new Option(`${a}: ${b}`, k));
  for (const [k, [a, b]] of Object.entries(PROGRAMS)) $("program").add(new Option(`${a}: ${b}`, k));
  $("program").value = S.program;
  $("chip").onchange = async (e) => {
    const from = S.variant, last = S.hits[0], to = e.target.value; S.playing = false; S.afterRun = null; resetCampaign(); await putChip(to); $("again").hidden = true;
    if (last && !C.on) { const n = sameHit(last.name, from, to); if (n) { $("again").hidden = false; $("again").onclick = () => { $("again").hidden = true; restart(); S.selected = cellOf[engine.ff[n]]; showCell(); runTo(last.cycle, () => { S.runAfterHit = true; strike(engine.ff[n]); }); }; } }
  };
  $("program").onchange = (e) => { S.program = e.target.value; S.playing = false; S.afterRun = null; resetCampaign(); $("again").hidden = true; restart(); buttons(); };
  $("play").onclick = () => play(!S.playing);
  $("step").onclick = () => { if (S.finished) restart(); play(false); S.target = null; engine.step(2 * program().cycles); if (engine.bus && engine.bus[1]) { S.lastBus = { ...engine.bus[1], cycle: engine.cycle }; sendPulses(S.lastBus, true); } if (engine.result[1].status !== "running") finish(); panel(true); showCell(); };
  $("restart").onclick = () => { S.afterRun = null; S.playing = false; restart(); buttons(); showCell(); };
  $("speed").oninput = (e) => setSpeed(SPEEDS[0] * (SPEEDS[1] / SPEEDS[0]) ** (e.target.value / 100));
  $("strike").onclick = () => { S.runAfterHit = true; if (S.finished) restart(); const f = randomFF(S.filter); if (engine.cycle < 50) runTo(50 + Math.floor(Math.random() * program().cycles * .9), () => { S.runAfterHit = true; strike(f); }); else strike(f); };
  $("many").onclick = () => campaign(!C.on);
  for (const n of ["inside", "campaign"]) $("tab-" + n).onclick = () => tab(n);
  for (const b of document.querySelectorAll("[data-view]")) b.onclick = () => view(b.dataset.view);
  $("next").onclick = () => S.step === TOUR.length - 1 ? closeTour() : goStep(S.step + 1); $("back").onclick = () => goStep(S.step - 1); $("closeTour").onclick = closeTour; $("openTour").onclick = () => goStep(0);
  $("details").onclick = () => { const on = document.body.classList.toggle("details"); $("details").setAttribute("aria-pressed", on); if (!on && C.on) campaign(false); };
  $("about").onclick = () => $("real").showModal(); $("closeReal").onclick = () => $("real").close();
  $("legend").innerHTML = Object.entries(UNITS).map(([k, [n, c, d]]) => `<button data-unit="${k}" aria-pressed="false" title="${d}"><i style="background:rgb(${c.map((x) => Math.round(x * 255))})"></i>${n}</button>`).join("") + `<span><i style="background:rgb(${OTHER.logic.map((x) => Math.round(x * 255))})"></i>Logic gates</span><span><i style="background:#ff2a3a"></i>Wrong value</span>`;
  for (const b of $("legend").querySelectorAll("button")) b.onclick = () => { S.filter = S.filter === b.dataset.unit ? null : b.dataset.unit; for (const o of $("legend").querySelectorAll("button")) o.setAttribute("aria-pressed", o.dataset.unit === S.filter); };
  $("tags").innerHTML = TAGS.map((t) => `<span hidden>${t[0]}</span>`).join("");
  $("regs").onclick = (e) => { const d = e.target.closest("[data-r]"); if (!d) return; S.selected = cellOf[engine.ff[regName(+d.dataset.r, 0)]]; showCell(); view("cell"); };
  new ResizeObserver(() => document.body.style.setProperty("--foot", document.querySelector("footer").offsetHeight + 18 + "px")).observe(document.querySelector("footer"));
  // mouse, touch and wheel
  const cv = scene.canvas, ptr = new Map(); let moved = 0, pinch = 0;
  const clamp = () => { const c = scene.cam; c.pitch = Math.max(.12, Math.min(1.54, c.pitch)); c.dist = Math.max(.008, Math.min(220, c.dist)); };
  const pan = (dx, dy) => { const c = scene.cam, k = 2 * Math.tan(.31) * c.dist / cv.clientHeight, s = Math.sin(c.yaw), o = Math.cos(c.yaw); c.at[0] += (-dx * o - dy * s) * k; c.at[2] += (dx * s - dy * o) * k; };
  const zoom = (f, x, y) => { const c = scene.cam, before = scene.ground(x, y, DIE_Y), old = c.dist; c.dist *= f; clamp(); const g = c.dist / old; if (before) { c.at[0] = before[0] + (c.at[0] - before[0]) * g; c.at[2] = before[2] + (c.at[2] - before[2]) * g; c.at[1] += (DIE_Y - c.at[1]) * (1 - Math.min(1, g)); } if (c.dist < 30) S.lidGoal = 1; };
  cv.onpointerdown = (e) => { cv.setPointerCapture(e.pointerId); ptr.set(e.pointerId, [e.offsetX, e.offsetY]); moved = 0; scene.goal = null; };
  cv.onpointermove = (e) => { const p = ptr.get(e.pointerId); if (!p) return; const dx = e.offsetX - p[0], dy = e.offsetY - p[1]; ptr.set(e.pointerId, [e.offsetX, e.offsetY]); moved += Math.abs(dx) + Math.abs(dy);
    if (ptr.size === 2) { const [a, b] = [...ptr.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) zoom(pinch / d, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); pinch = d; pan(dx / 2, dy / 2); }
    else if (e.buttons & 2 || e.shiftKey) pan(dx, dy); else { scene.cam.yaw -= dx * .006; scene.cam.pitch += dy * .006; clamp(); } };
  cv.onpointerup = cv.onpointercancel = (e) => { ptr.delete(e.pointerId); pinch = 0; if (moved < 5 && e.type === "pointerup") pick(e.offsetX, e.offsetY); };
  cv.oncontextmenu = (e) => e.preventDefault();
  cv.addEventListener("wheel", (e) => { e.preventDefault(); scene.goal = null; zoom(Math.exp(Math.max(-60, Math.min(60, e.deltaY)) * .0035), e.offsetX, e.offsetY); }, { passive: false });
  addEventListener("keydown", (e) => { if (/INPUT|SELECT|BUTTON/.test(e.target.tagName) || $("real").open) return; if (e.key === " ") { e.preventDefault(); play(!S.playing); } if (e.key === "." || e.key === "ArrowRight") $("step").click(); });
}
function cellAt(px, py) {
  const g = scene.ground(px, py, DIE_Y + CELL_H); if (!g) return -1;
  const y = Math.floor((scene.die.H / 2 - g[2]) / SITE[1]); for (const i of rows.get(y) || []) if (g[0] >= place[4 * i] && g[0] < place[4 * i] + place[4 * i + 2]) return i; return -1;
}
function pick(px, py) {
  const d = scene.cam.dist; if (d > 60) { const g = scene.ground(px, py, 2); if (g && Math.abs(g[0]) < 11 && Math.abs(g[2]) < 11) view("package"); return; }
  if (d > 4) { const g = scene.ground(px, py, DIE_Y); if (g && Math.abs(g[0]) < 1.2 && Math.abs(g[2]) < 1.2) view("die"); return; }
  S.selected = cellAt(px, py); showCell();
}

let last = 0, busAt = 0;
function frame(now) {
  const dt = Math.min(.05, (now - last) / 1000 || .016); last = now;
  try {
    advance(dt); runCampaign();
    if (S.lastBus && S.lastBus.cycle !== busAt && S.target === null && scene.cam.dist > 6 && (S.speed < 60 || S.pulses.length < 90)) { busAt = S.lastBus.cycle; sendPulses(S.lastBus, S.speed < 60); }
    if (S.lid !== S.lidGoal) S.lid += Math.sign(S.lidGoal - S.lid) * Math.min(Math.abs(S.lidGoal - S.lid), dt / 1.3);
    scene.moveCamera(dt); updateCells(dt); updateMetal(); liveParts(); scene.matrices(); updateGlow(dt); scene.draw(); tags(); if (S.playing) { panel(); if (S.selected >= 0 && (now | 0) % 6 === 0) showCell(); }
  } catch (e) { fail(e); return; }
  requestAnimationFrame(frame);
}
function fail(e) { console.error(e); $("loading").hidden = false; $("loading").innerHTML = `<p><b>The explorer could not run in this browser.</b><br>${esc(e.message)}<br>It needs WebGL 2 and WebAssembly: use a current Chrome, Edge, Firefox or Safari.</p>`; }
(async () => {
  try {
    scene = new Scene($("view")); Object.assign(scene.cam, { ...VIEWS.board, at: [...VIEWS.board.at], dist: 210, yaw: .9 });
    wire(); setSpeed(30); await putChip("h0"); $("loading").hidden = true; requestAnimationFrame(frame); await goStep(0);
  } catch (e) { fail(e); }
})();
