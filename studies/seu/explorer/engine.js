// engine.js - runs the finished SKY130 chip (its gate-level netlist) in the browser or in Node.
//
// Every net is one 32-bit word: bit k is the value of that net in "lane" k. Bitwise AND, OR and
// XOR therefore simulate 32 copies of the chip at once. Lane 0 is always the healthy chip; the
// other lanes are the same chip with a bit flipped, so "corrupted right now" is simply the bits
// that differ from lane 0. The logic is compiled to WebAssembly when a chip is loaded.
//
// The memory and the output/done ports around the core copy platform/rtl/soc/soc.v, and the order
// of the checks copies platform/fi/inject.cpp, so cycle counts and outcomes match the study.

const NOTHING = 0xffffffff;
const RAM_WORDS = 16384;

function unpack(text, Type) {
  const raw = atob(text), bytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
  return new Type(bytes.buffer);
}

// ---- a very small WebAssembly writer: only the few instructions we need ----
const u = (n) => { const o = []; do { let b = n & 127; n >>>= 7; o.push(n ? b | 128 : b); } while (n); return o; };
const s32 = (n) => { const o = []; for (;;) { const b = n & 127; n >>= 7; if ((n === 0 && !(b & 64)) || (n === -1 && b & 64)) { o.push(b); return o; } o.push(b | 128); } };
const OP = { "&": 0x71, "|": 0x72, "^": 0x73 };

function compile(chip, logic, ffs) {
  const bodies = [];
  let code = [];
  const push = (list) => { for (const b of list) code.push(b); };
  const load = (net) => push([0x41, 0, 0x28, 2, ...u(net * 4)]);          // i32.const 0, i32.load
  const endBody = () => { if (code.length) { bodies.push([0, ...code, 0x0b]); code = []; } };

  for (let p = 0; p < logic.length;) {                                    // eval: all gates, in order
    const f = logic[p], out = logic[p + 1], first = p + 2;
    push([0x41, 0]);
    for (const c of chip.funcs[f][0]) {
      if (c === "!") push([0x41, 0x7f, 0x73]);                            // xor with all ones
      else if (OP[c]) code.push(OP[c]);
      else if (c === "0" || c === "1") push([0x41, ...s32(c === "1" ? -1 : 0)]);
      else load(logic[first + c.charCodeAt(0) - 97]);
    }
    push([0x36, 2, ...u(out * 4)]);                                       // i32.store
    p = first + chip.func_inputs[f];
    if (code.length > 30000) endBody();
  }
  endBody();
  const evalParts = bodies.length;

  const temp = chip.nets * 4, n = ffs.length / 4;                         // clock: sample all, then update all
  for (let i = 0; i < n; i++) {
    const [d, en, q] = [ffs[4 * i], ffs[4 * i + 1], ffs[4 * i + 2]];
    push([0x41, 0]);
    if (en === NOTHING) load(d);
    else { load(q); load(q); load(d); push([0x73]); load(en); push([0x71, 0x73]); }  // q ^ ((q^d) & en)
    push([0x36, 2, ...u(temp + i * 4)]);
    if (code.length > 30000) endBody();
  }
  for (let i = 0; i < n; i++) {
    push([0x41, 0, 0x41, 0, 0x28, 2, ...u(temp + i * 4), 0x36, 2, ...u(ffs[4 * i + 2] * 4)]);
    if (code.length > 30000) endBody();
  }
  endBody();
  const total = bodies.length;
  const caller = (from, to) => { const o = [0]; for (let i = from; i < to; i++) o.push(0x10, ...u(i)); o.push(0x0b); return o; };
  bodies.push(caller(0, evalParts), caller(evalParts, total));

  const out = [0, 0x61, 0x73, 0x6d, 1, 0, 0, 0];
  const section = (id, list) => { out.push(id, ...u(list.length)); for (const b of list) out.push(b); };
  const pages = Math.ceil((temp + n * 4) / 65536);
  section(1, [1, 0x60, 0, 0]);
  section(3, [...u(bodies.length), ...bodies.map(() => 0)]);
  section(5, [1, 0, ...u(pages)]);
  const name = (t) => [t.length, ...[...t].map((c) => c.charCodeAt(0))];
  section(7, [3, ...name("mem"), 2, 0, ...name("eval"), 0, ...u(total), ...name("clock"), 0, ...u(total + 1)]);
  const all = [...u(bodies.length)];
  for (const b of bodies) { for (const x of u(b.length)) all.push(x); for (const x of b) all.push(x); }
  section(10, all);
  return new Uint8Array(out);
}

// Swap rows and columns of a 32 x 32 bit block: 32 nets of a bus -> the bus value of each lane.
function transpose(a) {
  let m = 0x0000ffff;
  for (let j = 16; j; j >>= 1, m ^= m << j)
    for (let k = 0; k < 32; k = (k + j + 1) & ~j) {
      const t = ((a[k] >>> j) ^ a[k + j]) & m;
      a[k] ^= t << j;
      a[k + j] ^= t;
    }
}

class Engine {
  constructor(chip) {
    this.chip = chip;
    this.logic = unpack(chip.logic, Uint16Array);
    this.ffs = unpack(chip.ffs, Uint32Array);
    const module = new WebAssembly.Module(compile(chip, this.logic, this.ffs));
    const x = new WebAssembly.Instance(module).exports;
    this.evalLogic = x.eval;
    this.clockEdge = x.clock;
    this.v = new Int32Array(x.mem.buffer, 0, chip.nets);
    this.ff = {};                                                         // "cpuregs[5]:3" -> index
    chip.ff_names.forEach((n, i) => { if (n[0] !== "?") this.ff[n] = i; });
    this.o = chip.outputs;
    this.i = chip.inputs;
  }

  // image: [[word address, value], ...]. lanes: how many copies of the chip to run (1..32).
  load(image, lanes = 2) {
    this.lanes = lanes;
    this.image = image;
    this.ram = Array.from({ length: lanes }, () => new Int32Array(RAM_WORDS));
    for (const m of this.ram) for (const [a, w] of image) m[a] = w;
    this.v.fill(0);
    this.v[1] = -1;
    for (const [n, value] of this.chip.ties) this.v[n] = value ? -1 : 0;
    this.ready = 0;                                                       // SoC registers, one bit per lane
    this.valid = 0; this.done = 0; this.bad = 0;
    this.rdata = new Int32Array(32);
    this.outData = new Int32Array(32);
    this.result = Array.from({ length: lanes }, () => ({ status: "running", cycles: 0, outputs: [], bad_addr: false }));
    this.hits = [];
    this.cycle = 0;
    this.bus = null;
    this.setInput("resetn", 0);
    this.evalLogic();
    for (let k = 0; k < 5; k++) this.tick();
    this.setInput("resetn", -1);
    this.evalLogic();
    this.check(Infinity);
  }

  setInput(name, value) { for (const n of this.i[name]) if (n > 1) this.v[n] = value; }

  // Read a bus for every lane: returns 32 words.
  read(nets) {
    const a = new Int32Array(32);
    for (let b = 0; b < nets.length; b++) a[b] = this.v[nets[b]];
    transpose(a);
    return a;
  }

  readLane(nets, lane) {
    let w = 0;
    for (let b = 0; b < nets.length; b++) w |= ((this.v[nets[b]] >>> lane) & 1) << b;
    return w;
  }

  tick() {                                                                // one clock cycle
    const o = this.o, v = this.v, resetn = v[this.i.resetn[0]];
    const ask = v[o.mem_valid[0]] & ~this.ready & resetn;
    let ready = 0, valid = 0;
    this.bus = null;
    if (ask) {
      const addr = this.read(o.mem_addr), wdata = this.read(o.mem_wdata), strobe = this.read(o.mem_wstrb);
      const instr = v[o.mem_instr[0]];
      ready = ask;
      this.bus = [];
      for (let k = 0; k < this.lanes; k++) {
        if (!((ask >>> k) & 1)) continue;
        const a = addr[k] >>> 0, w = strobe[k];
        let data = 0;
        if (a < 4 * RAM_WORDS) {
          const m = this.ram[k], old = m[a >>> 2];
          data = old;
          if (w) {
            const mask = (w & 1 ? 0xff : 0) | (w & 2 ? 0xff00 : 0) | (w & 4 ? 0xff0000 : 0) | (w & 8 ? 0xff000000 : 0);
            m[a >>> 2] = (old & ~mask) | (wdata[k] & mask);
          }
        } else if (a === 0x10000000 && w) { this.outData[k] = wdata[k]; valid |= 1 << k; }
        else if (a === 0x10000004 && w) this.done |= 1 << k;
        else this.bad |= 1 << k;
        this.rdata[k] = data;
        this.bus[k] = { addr: a, write: w, data: w ? wdata[k] : data, instr: !!((instr >>> k) & 1) };
      }
    }
    if (!resetn) { this.rdata.fill(0); this.done = 0; this.bad = 0; }
    this.ready = ready;
    this.valid = valid;
    this.clockEdge();
    v[this.i.mem_ready[0]] = ready;
    if (ask || !resetn) {
      const a = this.rdata.slice();
      transpose(a);
      const nets = this.i.mem_rdata;
      for (let b = 0; b < 32; b++) v[nets[b]] = a[b];
    }
    this.evalLogic();
  }

  check(limit) {                                                          // same order as inject.cpp
    const det = this.o.seu_err ? this.v[this.o.seu_err[0]] : 0, trap = this.v[this.o.trap[0]];
    for (let k = 0; k < this.lanes; k++) {
      const r = this.result[k];
      if (r.status !== "running") continue;
      r.cycles = this.cycle;
      r.bad_addr = !!((this.bad >>> k) & 1);
      if ((det >>> k) & 1) { r.status = "detected"; continue; }
      if ((this.valid >>> k) & 1 && r.outputs.length < 64)
        r.outputs.push((this.outData[k] >>> 0).toString(16).padStart(8, "0"));
      if ((this.done >>> k) & 1) r.status = "done";
      else if ((trap >>> k) & 1) r.status = "trap";
      else if (this.cycle >= limit) r.status = "hang";
    }
  }

  // Flip flip-flop number `ff` in one lane, now.
  flip(ff, lane) {
    this.v[this.ffs[4 * ff + 2]] ^= 1 << lane;
    this.hits.push({ ff, lane, cycle: this.cycle });
    this.evalLogic();
  }

  // One full step: flips planned for this cycle, checks, then the clock.
  step(limit) {
    this.tick();
    this.cycle++;
    if (this.planned) for (const h of this.planned) if (h.cycle === this.cycle) this.flip(h.ff, h.lane);
    this.check(limit);
  }

  running() { return this.result.some((r) => r.status === "running"); }
}

// Same rules as platform/fi/classify.py.
function classify(r, golden) {
  if (r.status === "detected") return "detected";
  if (r.status === "trap") return "crash";
  if (r.status === "hang") return "hang";
  return r.outputs.join() === golden.join() ? "masked" : "sdc";
}

if (typeof module !== "undefined") module.exports = { Engine, classify, unpack };
