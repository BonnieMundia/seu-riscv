const pptxgen = require("pptxgenjs");
const React = require("react");
const RDS = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
// Run: NODE_PATH=<folder>/node_modules APPLY_THEME=<path to apply_theme.js> node docs/project/deck-src/build.js [out.pptx]
// Needs pptxgenjs, react, react-dom, react-icons, sharp. apply_theme.js comes with Claude's pptx skill.
const { applyTheme } = require(process.env.APPLY_THEME);
const fs = require("fs"), path = require("path");
const REPO = path.resolve(__dirname, "../../..");

// Results are read from the generated tables, never typed in.
const TABLES = fs.readFileSync(path.join(REPO, "studies/seu/paper/tables.md"), "utf8");
const table = (n) => TABLES.split("### Table " + n + ".")[1].split("\n### ")[0].split("\n")
  .filter((l) => l.startsWith("|")).slice(2).map((l) => l.split("|").slice(1, -1).map((c) => c.trim()));
const num = (c) => parseFloat(c.replace(/,/g, ""));
const E2 = table(2), E3 = table(4), E5 = table(5);
if (E2.length !== 6 || E3.length !== 2 || E5.length !== 3) throw new Error("tables.md has changed shape");
const removed = E5.map((x) => Math.round(100 * (1 - num(x[4]))));       // W1, W4, W2
const lo = Math.min(...removed), hi = Math.max(...removed);
const times = (c) => parseFloat(c.match(/\(([\d.]+)×\)/)[1]);             // "124,574 (1.28×)" -> 1.28
const extra = (c) => Math.round((times(c) - 1) * 100) + "%";
const AREA = 8, POWER = 9;

const HEX = {
  ink: "0F172A", navy: "13233F", white: "FFFFFF", light: "EEF2F7",
  amber: "F59E0B", teal: "0D9488", slate: "64748B", red: "DC2626", blue: "2563EB", lime: "65A30D",
};
const THEME = {
  name: "SEU Radiation",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: HEX.ink, lt1: HEX.white, dk2: HEX.navy, lt2: HEX.light,
    accent1: HEX.amber, accent2: HEX.teal, accent3: HEX.slate, accent4: HEX.red,
    accent5: HEX.blue, accent6: HEX.lime, hlink: HEX.blue, folHlink: HEX.slate,
  },
};

async function icon(Comp, color, px = 256) {
  const svg = RDS.renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size: px }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_16x9"; // 10 x 5.625
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.title = "seu-riscv project deck v3";
  pres.author = "Boniface";
  const C = pres.SchemeColor;
  const FOOT = "seu-riscv · deck v3 · 22 Dec 2026 · simulation study";

  pres.defineSlideMaster({
    title: "DARK_TITLE",
    background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.55, w: 8.8, h: 1.3, fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 3.0, w: 8.8, h: 0.9, fontSize: 16, color: C.background2, valign: "top", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: C.background1 },
    margin: [0.5, 0.5, 0.5, 0.5],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9.0, h: 0.75, fontSize: 30, bold: true, color: C.text1, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: FOOT, options: { x: 0.5, y: 5.2, w: 7.5, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 } } },
    ],
    slideNumber: { x: 9.0, y: 5.2, w: 0.5, h: 0.3, fontSize: 10, color: C.accent3, align: "right" },
  });

  const card = (s, x, y, w, h, fill, name) =>
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: fill }, objectName: name });
  const txt = (s, t, o) => s.addText(t, Object.assign({ isTextBox: true, margin: 0, fontSize: 14, color: C.text1 }, o));
  const circleIcon = async (s, Comp, x, y, d, bg, fg, name) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: bg }, line: { color: bg }, objectName: name + " circle" });
    const pad = d * 0.25;
    s.addImage({ data: await icon(Comp, fg), x: x + pad, y: y + pad, w: d - 2 * pad, h: d - 2 * pad, altText: name, objectName: name + " icon" });
  };
  const bitRow = (s, x, y, size, bits, flipIdx, dark) => {
    bits.forEach((b, i) => {
      const flipped = i === flipIdx;
      const fill = flipped ? HEX.amber : dark ? "1E3A5F" : HEX.light;
      s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + i * (size + 0.12), y, w: size, h: size, rectRadius: 0.06, fill: { color: fill }, line: { color: fill }, objectName: "bit " + i });
      s.addText(String(flipped ? 1 - b : b), { isTextBox: true, x: x + i * (size + 0.12), y, w: size, h: size, align: "center", valign: "middle", margin: 0, fontSize: size * 34, bold: true, color: flipped ? HEX.ink : dark ? HEX.white : HEX.ink, fontFace: "Courier New" });
    });
  };

  // ---------- 1 Title ----------
  pres.addSection({ title: "Introduction" });
  let s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: "Introduction" });
  s.addText("When one bit goes wrong", { placeholder: "title" });
  s.addText("Selective hardening of an open-source RISC-V core against radiation soft errors. Final results, December 2026", { placeholder: "body" });
  bitRow(s, 0.6, 0.55, 0.55, [0, 1, 1, 0, 1, 0, 0, 1], 5, true);
  txt(s, "Boniface · github.com/BonnieMundia/seu-riscv", { x: 0.6, y: 4.75, w: 8.8, h: 0.35, fontSize: 12, color: C.background2 });
  s.addNotes("Title. The bit row shows the fault model: one stored bit flipped (amber). Covers the repo up to Gate 4 sign-off (commit 2dd42c7, 22 Dec 2026).");

  // ---------- Answer ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
  s.addText("Protect a few parts, remove most failures", { placeholder: "title" });
  const ans = [
    [lo + "–" + hi + "%", "of expected failures removed, depending on the program, by protecting the register file, PC and control state (H4)", C.accent2],
    ["+" + extra(E2[4][AREA]), "cell area for that protection", C.accent1],
    ["+" + extra(E2[5][AREA]), "cell area to triple the whole core instead (H5), with no failures seen", C.text2],
  ];
  ans.forEach(([n, d, col], i) => {
    const x = 0.5 + i * 3.1;
    card(s, x, 1.35, 2.8, 2.6, HEX.light, "answer " + i);
    txt(s, n, { x: x + 0.25, y: 1.55, w: 2.45, h: 0.95, fontSize: 38, bold: true, color: col });
    txt(s, d, { x: x + 0.25, y: 2.55, w: 2.3, h: 1.3, fontSize: 14, valign: "top" });
  });
  card(s, 0.5, 4.2, 9.0, 0.75, HEX.navy, "surprise strip");
  txt(s, "The surprise: protecting only the most fragile parts gave no measurable gain", { x: 0.8, y: 4.2, w: 8.5, h: 0.75, fontSize: 16, bold: true, color: C.background1, valign: "middle" });
  s.addNotes("Failure weight = failure rate x fault sites, relative to the unprotected core, on W1, W4 and W2. Intervals are on the later slides. Simulation only.");

  // ---------- 2 Problem ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
  s.addText("A particle can flip one stored bit", { placeholder: "title" });
  card(s, 0.5, 1.3, 4.4, 3.6, HEX.light, "bit panel");
  bitRow(s, 0.8, 1.7, 0.4, [0, 1, 1, 0, 1, 0, 0, 1], 5, false);
  txt(s, "Single-event upset (SEU)", { x: 0.8, y: 2.45, w: 3.9, h: 0.4, fontSize: 18, bold: true });
  txt(s, "Cosmic-ray neutrons at flight altitude, and protons and heavy ions in space, can flip a bit in a flip-flop. Nothing is damaged: the value is simply wrong until it is overwritten.", { x: 0.8, y: 2.9, w: 3.9, h: 1.3, fontSize: 14, color: C.text1 });
  txt(s, "Fault model here: single bit flips in core flip-flops and the register file. RAM assumed ECC-protected.", { x: 0.8, y: 4.15, w: 3.9, h: 0.6, fontSize: 11, italic: true, color: C.accent3 });
  const outcomes = [
    ["Masked", "Program still gives the right answer", HEX.teal],
    ["Silent data corruption", "Wrong answer that looks normal", HEX.red],
    ["Crash / trap", "CPU stops on an illegal action", HEX.amber],
    ["Hang", "Runs past 2x the fault-free time", HEX.slate],
  ];
  txt(s, "What the program can do after a flip", { x: 5.2, y: 1.3, w: 4.3, h: 0.35, fontSize: 14, bold: true, color: C.accent3 });
  outcomes.forEach(([h, d, col], i) => {
    const y = 1.75 + i * 0.8;
    s.addShape(pres.shapes.OVAL, { x: 5.2, y: y + 0.12, w: 0.36, h: 0.36, fill: { color: col }, line: { color: col }, objectName: "outcome dot " + i });
    txt(s, h, { x: 5.75, y, w: 3.75, h: 0.32, fontSize: 16, bold: true });
    txt(s, d, { x: 5.75, y: y + 0.32, w: 3.75, h: 0.3, fontSize: 13, color: C.accent3 });
  });
  s.addNotes("Outcome classes as defined in CLAUDE.md: masked, SDC, crash/trap, hang (> 2x golden cycles), detected (for protected variants).");

  // ---------- 3 RQs ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
  s.addText("Three research questions", { placeholder: "title" });
  const rqs = [
    [fa.FaMapMarkedAlt, "RQ1 · Where it breaks", "Which units fail most per bit (register file, PC, control state, decoder, ALU registers, memory interface, counters), and does it change with the workload?", HEX.amber],
    [fa.FaShieldAlt, "RQ2 · What fixes it cheaply", "Parity, SEC-DED and partial TMR against full TMR: failures removed versus chip area and estimated power on SkyWater 130 nm.", HEX.teal],
    [fa.FaDice, "RQ3 · How many runs", "Is a 1,068-run campaign close enough to a 20,000-run one on the same unit?", HEX.slate],
  ];
  for (let i = 0; i < 3; i++) {
    const [ic, h, d, col] = rqs[i];
    const x = 0.5 + i * 3.1;
    card(s, x, 1.3, 2.8, 3.6, HEX.light, "rq card " + i);
    await circleIcon(s, ic, x + 0.3, 1.55, 0.8, col, HEX.white, "rq" + (i + 1));
    txt(s, h, { x: x + 0.3, y: 2.5, w: 2.3, h: 0.6, fontSize: 16, bold: true });
    txt(s, d, { x: x + 0.3, y: 3.15, w: 2.3, h: 1.6, fontSize: 13, valign: "top" });
  }
  s.addNotes("RQs as listed in README.md and CLAUDE.md.");

  // ---------- 4 Timeline ----------
  pres.addSection({ title: "Timeline" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Timeline" });
  s.addText("Twelve weeks, four gates", { placeholder: "title" });
  s.addShape(pres.shapes.LINE, { x: 1.25, y: 2.6, w: 7.5, h: 0, line: { color: HEX.slate, width: 2 }, objectName: "timeline" });
  const gates = [
    ["Start", "12 Oct", "Toolchain, hello-world SoC", "done"],
    ["Gate 1", "Fri 6 Nov", "RTL matches golden model on W1–W5. Met 2 Nov", "done"],
    ["Gate 2", "Fri 27 Nov", "Fault injector + vulnerability map (E1). Met 6 Nov", "done"],
    ["Gate 3", "Fri 18 Dec", "Protected variants, E2, E3, chip layouts. Signed off 22 Dec, 4 days late", "done"],
    ["Gate 4", "Fri 1 Jan", "Paper draft, figures, E5, live demo. Signed off 22 Dec", "done"],
  ];
  for (let i = 0; i < gates.length; i++) {
    const [g, d, desc, st] = gates[i];
    const cx = 1.25 + i * 1.875;
    const done = st === "done";
    const col = done ? HEX.teal : HEX.white;
    s.addShape(pres.shapes.OVAL, { x: cx - 0.25, y: 2.35, w: 0.5, h: 0.5, fill: { color: col }, line: { color: done ? HEX.teal : HEX.slate, width: 2 }, objectName: g + " node" });
    if (done) s.addImage({ data: await icon(fa.FaCheck, HEX.white), x: cx - 0.13, y: 2.47, w: 0.26, h: 0.26, altText: "done", objectName: g + " check" });
    txt(s, g, { x: cx - 0.8, y: 1.45, w: 1.6, h: 0.4, fontSize: 16, bold: true, align: "center" });
    txt(s, d, { x: cx - 0.8, y: 1.85, w: 1.6, h: 0.35, fontSize: 13, align: "center", color: C.accent3 });
    txt(s, desc, { x: cx - 0.75, y: 3.05, w: 1.5, h: 1.25, fontSize: 12, align: "center", valign: "top", color: done ? C.text1 : C.accent3 });
  }
  card(s, 3.35, 4.35, 3.3, 0.55, HEX.amber, "here badge");
  txt(s, "All four gates signed off", { x: 3.35, y: 4.35, w: 3.3, h: 0.55, fontSize: 13, bold: true, align: "center", valign: "middle", color: C.text1 });
  s.addNotes("Gate dates from the project guide and CLAUDE.md. Gate 1 criterion met Mon 2 Nov and signed off by Boniface the same day. Gates 3 and 4 were both signed off on 22 Dec. A demo app and video were in the first plan and were not built.");

  // ---------- 5 Test bench ----------
  pres.addSection({ title: "How it works" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "How it works" });
  s.addText("The test bench: two independent machines", { placeholder: "title" });
  const box = async (x, y, w, h, fill, ic, head, sub, dark, name) => {
    card(s, x, y, w, h, fill, name);
    s.addImage({ data: await icon(ic, dark ? HEX.white : HEX.navy), x: x + 0.2, y: y + 0.2, w: 0.4, h: 0.4, altText: head, objectName: name + " icon" });
    txt(s, head, { x: x + 0.7, y: y + 0.15, w: w - 0.85, h: 0.5, fontSize: 15, bold: true, color: dark ? C.background1 : C.text1, valign: "middle" });
    txt(s, sub, { x: x + 0.2, y: y + 0.7, w: w - 0.4, h: h - 0.8, fontSize: 12, color: dark ? C.background2 : C.text1, valign: "top" });
  };
  await box(0.5, 1.3, 2.4, 3.6, HEX.light, fa.FaCode, "Workloads", "Five C programs (W1–W5) compiled with GCC for plain RV32I. Each writes a checksum to an output port.", false, "workloads box");
  await box(3.5, 1.3, 2.9, 1.65, HEX.navy, fa.FaMicrochip, "Real design", "PicoRV32 + 64 KB RAM, simulated in Verilator (Icarus as a cross-check).", true, "rtl box");
  await box(3.5, 3.25, 2.9, 1.65, HEX.navy, fa.FaPython, "Golden model", "Python RV32I instruction-set simulator, written separately.", true, "iss box");
  await box(7.0, 1.3, 2.5, 3.6, HEX.light, fa.FaBalanceScale, "Lockstep", "Every executed PC, every register write and every store must match, instruction by instruction. Outputs must also match a Python reference.", false, "compare box");
  const arrow = (x, y, w) => s.addShape(pres.shapes.LINE, { x, y, w, h: 0, line: { color: HEX.amber, width: 2.5, endArrowType: "triangle" }, objectName: "arrow" });
  txt(s, "Result: PASS on W1–W5 and the instruction test", { x: 7.2, y: 4.1, w: 2.1, h: 0.65, fontSize: 13, bold: true, color: C.accent2 });
  txt(s, "Plus a test program covering all 37 RV32I instructions", { x: 0.7, y: 4.1, w: 2.0, h: 0.65, fontSize: 12, italic: true, color: C.accent3 });
  arrow(2.95, 2.12, 0.5); arrow(2.95, 4.07, 0.5); arrow(6.45, 2.12, 0.5); arrow(6.45, 4.07, 0.5);
  s.addNotes("platform/rtl/soc/soc.v, platform/model/rv32i_iss.py, platform/tests/cocotb/test_lockstep.py. Internal signals are probed (launch_next_insn, cpuregs_write) instead of RVFI so the verified RTL is byte-identical to the one that will be injected.");

  // ---------- 6 Workloads ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "How it works" });
  s.addText("Five workloads, frozen at Gate 1", { placeholder: "title" });
  const wl = [
    [fa.FaTh, "W1", "Matrix multiply", "8×8, 512 software multiplies", "Compute-heavy"],
    [fa.FaSortAmountDown, "W2", "Quicksort", "64 signed integers", "Branch-heavy"],
    [fa.FaFileArchive, "W3", "CRC-32", "1 KB, same check as zip and Ethernet", "Data integrity"],
    [fa.FaPlane, "W4", "Attitude filter", "3-axis filter + hold, 200 steps", "Avionics control"],
    [fa.FaBroadcastTower, "W5", "ADS-B CRC-24", "32 aircraft messages checked", "Avionics comms"],
  ];
  for (let i = 0; i < 5; i++) {
    const [ic, id, h, d, tag] = wl[i];
    const x = 0.5 + i * 1.84;
    card(s, x, 1.35, 1.66, 3.5, HEX.light, id + " card");
    await circleIcon(s, ic, x + 0.43, 1.6, 0.8, HEX.navy, HEX.amber, id);
    txt(s, id, { x: x + 0.1, y: 2.55, w: 1.46, h: 0.35, fontSize: 14, bold: true, align: "center", color: C.accent3 });
    txt(s, h, { x: x + 0.1, y: 2.9, w: 1.46, h: 0.6, fontSize: 15, bold: true, align: "center", valign: "top" });
    txt(s, d, { x: x + 0.12, y: 3.5, w: 1.42, h: 0.75, fontSize: 12, align: "center", valign: "top" });
    card(s, x + 0.15, 4.3, 1.36, 0.38, HEX.white, id + " tag");
    txt(s, tag, { x: x + 0.15, y: 4.3, w: 1.36, h: 0.38, fontSize: 11, bold: true, align: "center", valign: "middle", color: C.text2 });
  }
  s.addNotes("Workload details from studies/seu/docs/decisions.md and docs/learning/phase2.md. W4 and W5 are the avionics-style workloads.");

  // ---------- 7 Cycles chart ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "How it works" });
  s.addText("Every workload fits the cycle budget", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{ name: "Cycles (fault-free)", labels: ["W1 matmul", "W2 qsort", "W3 CRC-32", "W4 attitude", "W5 ADS-B"], values: [147409, 33800, 119032, 192392, 150997] }], {
    x: 0.5, y: 1.2, w: 6.2, h: 3.8, barDir: "bar", chartColors: [HEX.navy],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0", dataLabelFontSize: 11, dataLabelColor: HEX.ink, dataLabelFontFace: "+mn-lt",
    catAxisLabelColor: HEX.ink, valAxisLabelColor: HEX.slate, catAxisLabelFontSize: 12, valAxisLabelFontSize: 10, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    valAxisMaxVal: 250000, valAxisMinVal: 0, valAxisLabelFormatCode: "#,##0", catAxisOrientation: "maxMin",
    valGridLine: { color: "E2E8F0", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Clock cycles per fault-free run", titleFontSize: 13, titleColor: HEX.ink, titleFontFace: "+mn-lt",
  });
  card(s, 7.0, 1.3, 2.5, 3.6, HEX.light, "budget card");
  txt(s, "10k–200k", { x: 7.2, y: 1.55, w: 2.1, h: 0.7, fontSize: 30, bold: true, color: C.accent1 });
  txt(s, "cycles allowed per run, checked automatically by make check", { x: 7.2, y: 2.25, w: 2.1, h: 0.8, fontSize: 13 });
  txt(s, "Why it matters", { x: 7.2, y: 3.2, w: 2.1, h: 0.35, fontSize: 14, bold: true });
  txt(s, "Thousands of runs per experiment. Short runs keep campaigns feasible on a laptop.", { x: 7.2, y: 3.55, w: 2.1, h: 1.2, fontSize: 12, valign: "top" });
  s.addNotes("Values from studies/seu/results/golden_runs.json. Verilator and Icarus agree on all five.");

  // ---------- 8 Decisions ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "How it works" });
  s.addText("Design choices that kept runs short", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [
    { name: "First correct version", labels: ["W1 matmul", "W3 CRC-32", "W4 attitude"], values: [344337, 483740, 242986] },
    { name: "Final version", labels: ["W1 matmul", "W3 CRC-32", "W4 attitude"], values: [147409, 119032, 192392] },
  ], {
    x: 0.5, y: 1.2, w: 5.6, h: 3.8, barDir: "col", barGrouping: "clustered", chartColors: [HEX.slate, HEX.amber],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "#,##0", dataLabelFontSize: 10, dataLabelColor: HEX.ink, dataLabelFontFace: "+mn-lt",
    catAxisLabelColor: HEX.ink, valAxisLabelColor: HEX.slate, catAxisLabelFontSize: 12, valAxisLabelFontSize: 10, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    valAxisLabelFormatCode: "#,##0", valAxisMaxVal: 550000, valAxisMinVal: 0, valAxisMajorUnit: 100000,
    valGridLine: { color: "E2E8F0", size: 0.5 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "b", legendFontSize: 11, legendColor: HEX.ink, legendFontFace: "+mn-lt",
    showTitle: true, title: "Clock cycles per run", titleFontSize: 13, titleColor: HEX.ink, titleFontFace: "+mn-lt",
  });
  const dec = [
    ["W1", "Unsigned inputs 0–255: negative numbers make software multiply loop 32 times."],
    ["W3", "16-entry nibble table instead of bit-by-bit CRC."],
    ["W4", "Gains as shifts and adds, fewer random draws and checksum steps."],
  ];
  dec.forEach(([id, d], i) => {
    const y = 1.35 + i * 1.2;
    s.addShape(pres.shapes.OVAL, { x: 6.4, y, w: 0.55, h: 0.55, fill: { color: HEX.amber }, line: { color: HEX.amber }, objectName: id + " badge" });
    txt(s, id, { x: 6.4, y, w: 0.55, h: 0.55, fontSize: 12, bold: true, align: "center", valign: "middle" });
    txt(s, d, { x: 7.1, y: y - 0.05, w: 2.4, h: 1.05, fontSize: 12, valign: "top" });
  });
  s.addNotes("All values from studies/seu/docs/decisions.md. W4 also had intermediate versions at 207,768 and 199,992 cycles; 199,992 was rejected for having only an 8-cycle margin.");

  // ---------- 9 Proof stats ----------
  pres.addSection({ title: "Gate 1 results" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Gate 1 results" });
  s.addText("Proof the hardware is right", { placeholder: "title" });
  const stats = [
    ["5 / 5", "workloads match an independent Python answer and the golden model, step by step", HEX.teal],
    ["37 / 37", "RV32I instructions verified (10 rare ones by a dedicated test with 16 hand-worked values)", HEX.navy],
    ["1 / 1", "deliberately planted bug caught (W4, instruction 173)", HEX.amber],
  ];
  stats.forEach(([n, d, col], i) => {
    const x = 0.5 + i * 3.1;
    card(s, x, 1.35, 2.8, 2.6, HEX.light, "stat " + i);
    txt(s, n, { x: x + 0.25, y: 1.55, w: 2.3, h: 0.95, fontSize: 48, bold: true, color: col === HEX.teal ? C.accent2 : col === HEX.amber ? C.accent1 : C.text2 });
    txt(s, d, { x: x + 0.25, y: 2.55, w: 2.3, h: 1.3, fontSize: 13, valign: "top" });
  });
  card(s, 0.5, 4.2, 9.0, 0.75, HEX.navy, "signoff strip");
  await (async () => { s.addImage({ data: await icon(fa.FaUserCheck, HEX.amber), x: 0.75, y: 4.35, w: 0.45, h: 0.45, altText: "signed off", objectName: "signoff icon" }); })();
  txt(s, "Signed off by Boniface on 2 Nov after rerunning the full check from scratch: all PASS", { x: 1.4, y: 4.2, w: 7.9, h: 0.75, fontSize: 14, bold: true, color: C.background1, valign: "middle" });
  s.addNotes("Sources: docs/learning/phase3.md sections 4-6, decisions.md 2026-11-02 entries.");

  // ---------- 10 Results table ----------
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Gate 1 results" });
  s.addText("Gate 1 results by workload", { placeholder: "title" });
  const hd = (t) => ({ text: t, options: { bold: true, color: HEX.white, fill: { color: HEX.navy } } });
  const ok = { text: "PASS", options: { bold: true, color: HEX.teal } };
  const rows = [
    [hd("Workload"), hd("Cycles"), hd("Instructions"), hd("Register writes"), hd("Stores"), hd("Lockstep")],
    ["W1 matmul", "147,409", "28,903", "19,417", "397", ok],
    ["W2 qsort", "33,800", "5,913", "3,856", "836", ok],
    ["W3 CRC-32", "119,032", "22,073", "18,841", "1,316", ok],
    ["W4 attitude", "192,392", "36,077", "29,656", "2,820", ok],
    ["W5 ADS-B CRC-24", "150,997", "29,760", "19,958", "549", ok],
    ["isa_test", "—", "96", "—", "—", ok],
  ];
  s.addTable(rows, { x: 0.5, y: 1.3, w: 9.0, colW: [2.1, 1.4, 1.5, 1.6, 1.1, 1.3], fontSize: 13, color: HEX.ink, fontFace: "Calibri", border: { type: "solid", pt: 0.5, color: "CBD5E1" }, rowH: 0.42, align: "left", valign: "middle", fill: { color: HEX.white } });
  txt(s, "Every executed instruction, register write and store matched the golden model. Register writes include the reset write of the stack pointer.", { x: 0.5, y: 4.45, w: 9.0, h: 0.55, fontSize: 12, color: C.accent3 });
  s.addNotes("Table copied from docs/learning/phase3.md section 6.");

  // ================= Gate 2 section =================
  pres.addSection({ title: "Gate 2 results" });
  // ---- G2-a: how a fault experiment works ----
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Gate 2 results" });
  s.addText("How one fault experiment works", { placeholder: "title" });
  const steps = [
    [fa.FaListUl, "1,567", "fault sites", "Yosys lists every flip-flop bit; each is assigned to one of 7 units"],
    [fa.FaBolt, "1 flip", "per run", "One random bit flipped at one random clock cycle, while the program runs"],
    [fa.FaTags, "4", "outcomes", "Masked, SDC, crash, or hang (over 2× the fault-free time)"],
    [fa.FaChartBar, "95%", "Wilson intervals", "Every rate comes with its uncertainty range"],
  ];
  for (let i = 0; i < 4; i++) {
    const [ic, big, lab, d] = steps[i];
    const x = 0.5 + i * 2.3;
    card(s, x, 1.3, 2.05, 3.6, HEX.light, "step " + i);
    await circleIcon(s, ic, x + 0.25, 1.5, 0.7, HEX.navy, HEX.amber, "step" + (i + 1));
    txt(s, big, { x: x + 0.25, y: 2.35, w: 1.7, h: 0.6, fontSize: 30, bold: true, color: C.accent1 });
    txt(s, lab, { x: x + 0.25, y: 2.95, w: 1.7, h: 0.35, fontSize: 14, bold: true });
    txt(s, d, { x: x + 0.25, y: 3.4, w: 1.65, h: 1.4, fontSize: 12, valign: "top" });
    if (i < 3) s.addShape(pres.shapes.LINE, { x: x + 2.07, y: 1.85, w: 0.21, h: 0, line: { color: HEX.amber, width: 2.5, endArrowType: "triangle" }, objectName: "step arrow " + i });
  }
  s.addNotes("platform/synth/list_ffs.py, studies/seu/targets/soc_h0.yaml, platform/fi/inject.cpp (Verilator + VPI), platform/fi/classify.py, platform/stats/rates.py. Each run takes about 0.01 s. Tests at commit 2dd42c7: make fi-test 71 passed, make stats-test 16 passed.");

  // ---- G2-b: per-flip rates chart ----
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Gate 2 results" });
  s.addText("Control and PC fail most often per flip", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{ name: "Failure rate per flip (%)", labels: ["control", "pc", "regfile", "memif", "decoder", "alu", "counters"], values: [64.2, 46.8, 29.9, 13.9, 13.5, 12.3, 0.0] }], {
    x: 0.5, y: 1.2, w: 6.2, h: 3.8, barDir: "bar", chartColors: [HEX.amber, HEX.amber, HEX.navy, HEX.navy, HEX.navy, HEX.navy, HEX.navy],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0\"%\"", dataLabelFontSize: 11, dataLabelColor: HEX.ink, dataLabelFontFace: "+mn-lt",
    catAxisLabelColor: HEX.ink, valAxisLabelColor: HEX.slate, catAxisLabelFontSize: 12, valAxisLabelFontSize: 10, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    valAxisMaxVal: 80, valAxisMinVal: 0, valAxisMajorUnit: 20, valAxisLabelFormatCode: "0\"%\"", catAxisOrientation: "maxMin",
    valGridLine: { color: "E2E8F0", size: 0.5 }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title: "Failure rate per flip, all workloads pooled (E1)", titleFontSize: 13, titleColor: HEX.ink, titleFontFace: "+mn-lt",
  });
  card(s, 7.0, 1.3, 2.5, 3.6, HEX.light, "e1 card");
  txt(s, "37,380", { x: 7.2, y: 1.5, w: 2.1, h: 0.6, fontSize: 30, bold: true, color: C.accent1 });
  txt(s, "runs: 5 workloads × 7 units × 1,068", { x: 7.2, y: 2.1, w: 2.1, h: 0.55, fontSize: 12 });
  txt(s, "119 s", { x: 7.2, y: 2.8, w: 2.1, h: 0.5, fontSize: 24, bold: true, color: C.text2 });
  txt(s, "on 8 laptop cores", { x: 7.2, y: 3.3, w: 2.1, h: 0.3, fontSize: 12 });
  txt(s, "350 / 350", { x: 7.2, y: 3.75, w: 2.1, h: 0.45, fontSize: 20, bold: true, color: C.accent2 });
  txt(s, "random runs replayed identically", { x: 7.2, y: 4.2, w: 2.1, h: 0.5, fontSize: 12 });
  s.addNotes("studies/seu/results/e1_rates.json. 95% Wilson intervals: control 62.9-65.5, pc 45.4-48.1, regfile 28.7-31.2, memif 13.0-14.9, decoder 12.6-14.5, alu 12.3 11.4-13.2, counters 0.0-0.07. 5,340 runs per unit. Failure = SDC + crash + hang.");

  // ---- G2-c: heat map table ----
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Gate 2 results" });
  s.addText("Vulnerability map: unit × workload", { placeholder: "title" });
  const hm = [
    ["control", [58.8, 58.7, 69.7, 67.9, 66.0], true],
    ["pc", [46.3, 47.0, 48.0, 47.7, 44.8], false],
    ["regfile", [41.5, 15.2, 17.0, 43.2, 32.9], true],
    ["memif", [13.4, 12.5, 17.1, 14.7, 11.9], true],
    ["decoder", [13.1, 13.3, 15.7, 14.0, 11.4], false],
    ["alu", [10.0, 12.4, 14.7, 13.2, 11.1], false],
    ["counters", [0, 0, 0, 0, 0], false],
  ];
  const heat = (v) => { // white -> amber -> deep orange, by rate
    const stops = [[0, [255, 255, 255]], [20, [254, 236, 200]], [45, [245, 158, 11]], [70, [194, 65, 12]]];
    let a = stops[0], b = stops[stops.length - 1];
    for (let k = 0; k < stops.length - 1; k++) if (v >= stops[k][0] && v <= stops[k + 1][0]) { a = stops[k]; b = stops[k + 1]; }
    const t = b[0] === a[0] ? 0 : (v - a[0]) / (b[0] - a[0]);
    return a[1].map((c, j) => Math.round(c + t * (b[1][j] - c)).toString(16).padStart(2, "0")).join("").toUpperCase();
  };
  const hh = (t) => ({ text: t, options: { bold: true, color: HEX.white, fill: { color: HEX.navy }, align: "center" } });
  const hrows = [[hh("Unit"), hh("W1 matmul"), hh("W2 qsort"), hh("W3 CRC-32"), hh("W4 attitude"), hh("W5 ADS-B"), hh("Workload effect")]];
  hm.forEach(([u, vals, sig]) => {
    hrows.push([{ text: u, options: { bold: true } }].concat(vals.map((v) => ({ text: v.toFixed(1) + "%", options: { align: "center", fill: { color: heat(v) }, color: v >= 50 ? HEX.white : HEX.ink, bold: v >= 50 } }))).concat([{ text: sig ? "yes" : u === "counters" ? "—" : "no", options: { align: "center", color: sig ? HEX.teal : HEX.slate, bold: sig } }]));
  });
  s.addTable(hrows, { x: 0.5, y: 1.2, w: 9.0, colW: [1.3, 1.25, 1.25, 1.25, 1.25, 1.25, 1.45], fontSize: 13, color: HEX.ink, fontFace: "Calibri", border: { type: "solid", pt: 0.75, color: HEX.white }, rowH: 0.4, valign: "middle", fill: { color: HEX.light } });
  txt(s, "Failure rate per flip, 1,068 runs per cell. \"Workload effect\" = chi-square across workloads passes p < 0.05/7. The register file swings from 15% (sort) to 43% (flight control); no change was detected for the PC.", { x: 0.5, y: 4.45, w: 9.0, h: 0.6, fontSize: 12, color: C.accent3 });
  s.addNotes("studies/seu/results/e1_rates.json and e1_hypotheses.json (workload_tests). p-values: control 5.1e-10, regfile 5.4e-76, memif 0.0036, alu 0.011, decoder 0.063, pc 0.58. A candidate explanation for the regfile swing (not yet measured): a register matters only while it holds a value that will be read later.");

  // ---- G2-d: two rankings ----
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Gate 2 results" });
  s.addText("Two rankings, two different answers", { placeholder: "title" });
  const twoOpts = (title, fmt, max, colors) => ({
    barDir: "bar", chartColors: colors, showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: fmt, dataLabelFontSize: 11, dataLabelColor: HEX.ink, dataLabelFontFace: "+mn-lt",
    catAxisLabelColor: HEX.ink, valAxisLabelColor: HEX.slate, catAxisLabelFontSize: 12, valAxisLabelFontSize: 10, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    valAxisMaxVal: max, valAxisMinVal: 0, valAxisLabelFormatCode: "0\"%\"", catAxisOrientation: "maxMin", valAxisHidden: true,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false,
    showTitle: true, title, titleFontSize: 13, titleColor: HEX.ink, titleFontFace: "+mn-lt",
  });
  s.addChart(pres.charts.BAR, [{ name: "per flip", labels: ["control", "pc", "regfile", "memif", "decoder", "alu"], values: [64.2, 46.8, 29.9, 13.9, 13.5, 12.3] }],
    Object.assign({ x: 0.5, y: 1.2, w: 4.3, h: 3.0 }, twoOpts("Per flip: chance a flip causes a failure", "0.0\"%\"", 85, [HEX.amber, HEX.navy, HEX.teal, HEX.navy, HEX.navy, HEX.navy])));
  s.addChart(pres.charts.BAR, [{ name: "per chip", labels: ["regfile", "pc", "decoder", "alu", "memif", "control"], values: [76.8, 7.5, 4.4, 4.2, 3.8, 3.3] }],
    Object.assign({ x: 5.2, y: 1.2, w: 4.3, h: 3.0 }, twoOpts("Per chip: share of all failures (rate × bits)", "0.0\"%\"", 100, [HEX.teal, HEX.navy, HEX.navy, HEX.navy, HEX.navy, HEX.amber])));
  card(s, 0.5, 4.35, 9.0, 0.65, HEX.navy, "takeaway strip");
  txt(s, "Control is worst per bit (only 20 bits). The register file causes most failures overall (992 bits). Fragile is not the same as important.", { x: 0.75, y: 4.35, w: 8.6, h: 0.65, fontSize: 13, bold: true, color: C.background1, valign: "middle" });
  s.addNotes("Per-chip shares from e1_hypotheses.json exploratory.share_of_failures_per_chip (counters 0%). Exploratory, not predicted. Assumes every bit is equally likely to be hit; a real register file is often built differently, which the paper must state.");

  // ---- G2-e: hypotheses ----
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Gate 2 results" });
  s.addText("Seven E1 predictions, all supported", { placeholder: "title" });
  const hyp = [
    ["H1", "Counters never fail", "0 of 5,340"],
    ["H2", "Control has the highest rate, every workload", "64.2% pooled"],
    ["H3", "Control hangs; regfile and ALU give wrong answers", "control: 2,244 of 3,429 hangs"],
    ["H4", "PC above regfile, ALU, memif, counters", "46.8% vs 29.9%"],
    ["H5", "Low PC bits: wrong answers; high bits: crashes", "high bits SDC 0 of 2,738"],
    ["H6", "Regfile rate depends on the workload", "p = 5.4e-76"],
    ["H7", "Regfile per flip below control", "29.9% vs 64.2%"],
  ];
  const chk = await icon(fa.FaCheckCircle, HEX.teal);
  hyp.forEach(([id, d, ev], i) => {
    const y = 1.2 + i * 0.44;
    s.addImage({ data: chk, x: 0.5, y: y + 0.06, w: 0.28, h: 0.28, altText: "supported", objectName: id + " check" });
    txt(s, id, { x: 0.9, y, w: 0.5, h: 0.4, fontSize: 14, bold: true, valign: "middle", color: C.text2 });
    txt(s, d, { x: 1.45, y, w: 4.6, h: 0.4, fontSize: 13, valign: "middle" });
    txt(s, ev, { x: 6.1, y, w: 2.2, h: 0.4, fontSize: 12, valign: "middle", color: C.accent3 });
  });
  card(s, 8.35, 1.2, 1.15, 3.05, HEX.light, "verdict card");
  txt(s, "7 / 7", { x: 8.35, y: 1.6, w: 1.15, h: 0.7, fontSize: 26, bold: true, align: "center", color: C.accent2 });
  txt(s, "supported", { x: 8.35, y: 2.3, w: 1.15, h: 0.35, fontSize: 12, align: "center" });
  txt(s, "Honest caveat: not fully blind. About a dozen single flips and the 70-run smoke test were seen before the predictions were written. H1–H7 here are predictions, not the protection variants on the next slides.", { x: 0.5, y: 4.35, w: 9.0, h: 0.6, fontSize: 12, italic: true, color: C.accent3 });
  s.addNotes("These H1-H7 are predictions, not the protection variants H1-H5 on the next slides. studies/seu/docs/hypotheses.md (approved by Boniface 6 Nov before E1 ran) and results/e1_hypotheses.json. H5: bits 2-9 SDC 22.4%, crash 12.2%; bits 16-31 SDC 0 of 2,738, crash 47.8%.");

  // ================= Protection section =================
  const SEC = "Protection results";
  pres.addSection({ title: SEC });
  const slide = (title, sec) => { const q = pres.addSlide({ masterName: "CONTENT", sectionTitle: sec }); q.addText(title, { placeholder: "title" }); return q; };
  const cell = (t, o) => ({ text: String(t), options: o || {} });
  const TABLE = { fontSize: 12, color: HEX.ink, border: { type: "solid", pt: 0.5, color: "CBD5E1" }, align: "left", valign: "middle", fill: { color: HEX.white } };
  const AXES = { dataLabelColor: HEX.ink, dataLabelFontFace: "+mn-lt", dataLabelFontSize: 11, catAxisLabelColor: HEX.ink, valAxisLabelColor: HEX.slate, catAxisLabelFontSize: 12, valAxisLabelFontSize: 10,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", titleFontSize: 13, titleColor: HEX.ink, titleFontFace: "+mn-lt", legendFontSize: 11, legendColor: HEX.ink, legendFontFace: "+mn-lt" };
  const axes = (o) => Object.assign({}, AXES, { showValue: true, dataLabelPosition: "outEnd", valGridLine: { color: "E2E8F0", size: 0.5 }, catGridLine: { style: "none" }, showTitle: true, valAxisMinVal: 0 }, o);

  // ---- variants ----
  s = slide("Five ways to protect the processor", SEC);
  const pv = [
    [fa.FaSearch, "H1", "Parity", "One extra bit per register. Notices a bad register and stops."],
    [fa.FaWrench, "H2", "SEC-DED code", "Seven extra bits per register. Corrects a bad bit on every read."],
    [fa.FaVoteYea, "H3", "Partial TMR", "Three copies of the PC and control state, with a vote."],
    [fa.FaPuzzlePiece, "H4", "H2 + H3", "Corrects the registers and votes on PC and control."],
    [fa.FaClone, "H5", "Full TMR", "Three whole processors, with a vote on their outputs."],
  ];
  for (let i = 0; i < 5; i++) {
    const [ic, id, h, d] = pv[i], x = 0.5 + i * 1.84;
    card(s, x, 1.35, 1.66, 3.0, HEX.light, id + " card");
    await circleIcon(s, ic, x + 0.43, 1.5, 0.8, id === "H4" ? HEX.teal : HEX.navy, HEX.white, id);
    txt(s, id, { x: x + 0.1, y: 2.37, w: 1.46, h: 0.3, fontSize: 14, bold: true, align: "center", color: C.accent3 });
    txt(s, h, { x: x + 0.05, y: 2.67, w: 1.56, h: 0.35, fontSize: 14, bold: true, align: "center" });
    txt(s, d, { x: x + 0.12, y: 3.07, w: 1.42, h: 1.2, fontSize: 12, align: "center", valign: "top" });
  }
  txt(s, "Every variant gives the same outputs in the same number of cycles as the unprotected core (H0). Faults were also injected into the added parity bits, code bits and copies.", { x: 0.5, y: 4.5, w: 9.0, h: 0.5, fontSize: 12, color: C.accent3 });
  s.addNotes("docs/learning/phase6.md, studies/seu/rtl/variants/. PicoRV32 itself is never edited. Voters and ECC decoders are pure logic, so this fault model never hits them.");

  // ---- failures left ----
  s = slide("Covering the register file is what counts", SEC);
  const vn = ["H0", "H1", "H2", "H3", "H4", "H5"];
  s.addChart(pres.charts.BAR, [
    { name: "W1 matmul", labels: vn.slice(1), values: E2.slice(1).map((x) => 100 * num(x[3])) },
    { name: "W4 attitude", labels: vn.slice(1), values: E2.slice(1).map((x) => 100 * num(x[5])) },
  ], axes({ x: 0.5, y: 1.2, w: 5.0, h: 3.8, barDir: "col", barGrouping: "clustered", chartColors: [HEX.navy, HEX.amber], dataLabelFormatCode: "0", valAxisLabelFormatCode: "0", valAxisMaxVal: 120, valAxisMajorUnit: 20,
    showLegend: true, legendPos: "b", title: "Expected failures left (% of the unprotected core, H0)" }));
  const shortCI = (c) => { const m = c.match(/([\d.]+) \[([\d.]+), ([\d.]+)\]/); return Math.round(m[1] * 100) + "% [" + Math.round(m[2] * 100) + ", " + Math.round(m[3] * 100) + "]"; };
  s.addTable([[hd("% left"), hd("W1"), hd("W4")]].concat(E2.slice(1).map((x, i) => {
    const o = () => (i === 3 ? { bold: true, color: HEX.teal } : {});
    return [cell(vn[i + 1], o()), cell(shortCI(x[3]), o()), cell(shortCI(x[5]), o())];
  })), Object.assign({}, TABLE, { x: 5.75, y: 1.3, w: 3.75, colW: [1.05, 1.35, 1.35], rowH: 0.36 }));
  txt(s, "H3 protects the most fragile bits, but they are few: its intervals include 100%, so no gain was measured. Brackets: 95% intervals.", { x: 5.75, y: 3.7, w: 3.75, h: 0.65, fontSize: 12, valign: "top" });
  txt(s, "H1 mostly stops the program instead of fixing it.", { x: 5.75, y: 4.5, w: 3.75, h: 0.45, fontSize: 12, valign: "top" });
  s.addNotes("Experiment E2: 230,496 runs. Values from studies/seu/paper/tables.md, Table 2 (chip cell, 2,401 runs per variant and workload). Weight = failure rate x fault sites; ratio intervals are conservative. H1 stops the program on 28% (W1) and 37% (W4) of all upsets.");

  // ---- cost ----
  s = slide("H4 costs 28% more area, full TMR 195%".replace("28%", extra(E2[4][AREA])).replace("195%", extra(E2[5][AREA])), SEC);
  s.addChart(pres.charts.BAR, [{ name: "Cell area", labels: vn, values: E2.map((x) => num(x[AREA]) / 1000) }],
    axes({ x: 0.5, y: 1.2, w: 5.0, h: 3.8, barDir: "col", chartColors: [HEX.navy], dataLabelFormatCode: "0", valAxisLabelFormatCode: "0", valAxisMaxVal: 350, valAxisMajorUnit: 50, showLegend: false, title: "SKY130 cell area (thousand µm²)" }));
  s.addTable([[hd("vs H0"), hd("Area"), hd("Power (estimate)")]].concat(E2.slice(1).map((x, i) => {
    const o = () => (i === 3 ? { bold: true, color: HEX.teal } : {});
    return [cell(vn[i + 1], o()), cell(times(x[AREA]).toFixed(2) + "×", o()), cell(times(x[POWER]).toFixed(2) + "×", o())];
  })), Object.assign({}, TABLE, { x: 5.75, y: 1.3, w: 3.75, colW: [0.95, 1.2, 1.6], rowH: 0.36 }));
  txt(s, "All six layouts were completed with open tools and have 0 signoff errors.", { x: 5.75, y: 3.65, w: 3.75, h: 0.5, fontSize: 12, valign: "top" });
  txt(s, "Power is only indicative: it uses default activity, not a real program. No maximum clock speed is reported.", { x: 5.75, y: 4.25, w: 3.75, h: 0.7, fontSize: 12, valign: "top", color: C.accent3 });
  s.addNotes("studies/seu/results/sky130_h0..h5.json, LibreLane 3.0.17, sky130_fd_sc_hd, 25 ns clock. Why no maximum clock: the worst path of H0-H4 includes an assumed 5 ns pin delay, and the tools stop optimising once 25 ns is met.");

  // ---- third program ----
  s = slide("It holds on a third program, with less gain", SEC);
  s.addChart(pres.charts.BAR, [
    { name: "H0 (no protection)", labels: ["W1 matmul", "W4 attitude", "W2 qsort"], values: E5.map((x) => num(x[2])) },
    { name: "H4", labels: ["W1 matmul", "W4 attitude", "W2 qsort"], values: E5.map((x) => num(x[3])) },
  ], axes({ x: 0.5, y: 1.2, w: 5.6, h: 3.8, barDir: "col", barGrouping: "clustered", chartColors: [HEX.slate, HEX.teal], dataLabelFormatCode: "0", valAxisLabelFormatCode: "0", valAxisMaxVal: 600, valAxisMajorUnit: 100, showLegend: true, legendPos: "b", title: "Failure weight (rate × fault sites)" }));
  ["W1", "W4", "W2"].forEach((w, i) => {
    const y = 1.3 + i * 0.82, m = E5[i][4].match(/\[([\d.]+), ([\d.]+)\]/);
    card(s, 6.4, y, 3.1, 0.7, HEX.light, w + " card");
    txt(s, w, { x: 6.55, y, w: 0.5, h: 0.7, fontSize: 14, bold: true, valign: "middle", color: C.text2 });
    txt(s, removed[i] + "%", { x: 7.05, y, w: 0.85, h: 0.7, fontSize: 24, bold: true, valign: "middle", color: C.accent2 });
    txt(s, "removed [" + Math.round(100 * (1 - m[2])) + ", " + Math.round(100 * (1 - m[1])) + "]", { x: 7.95, y, w: 1.5, h: 0.7, fontSize: 12, valign: "middle" });
  });
  txt(s, "W1 and W4 suit H4 best, so sorting (W2) was added as a harder check. H4 leaves about the same amount each time; sorting simply had less to lose.", { x: 6.4, y: 3.85, w: 3.1, h: 1.1, fontSize: 12, valign: "top" });
  s.addNotes("Experiment E5: H0 and H4 on W2, 9,604 runs each (19,208 in all), predictions approved by Boniface before the run. Table 5 of studies/seu/paper/tables.md. 95% intervals, conservative ends.");

  // ================= Trust section =================
  pres.addSection({ title: "How far to trust it" });
  const TR = "How far to trust it";
  // ---- RQ3 ----
  s = slide("Small campaigns find weak units, not weak bits", TR);
  [["1,068 runs", E3[0], HEX.light, false], ["20,000 runs", E3[1], HEX.navy, true]].forEach(([h, x, fill, dark], i) => {
    const X = 0.5 + i * 4.65, m = x[2].match(/([\d.]+) \[([\d.]+), ([\d.]+)\]/), fg = dark ? C.background1 : C.text1;
    card(s, X, 1.3, 4.35, 2.2, fill, h);
    txt(s, h, { x: X + 0.3, y: 1.45, w: 3.8, h: 0.4, fontSize: 16, bold: true, color: fg });
    txt(s, m[1] + "%", { x: X + 0.3, y: 1.85, w: 3.8, h: 0.8, fontSize: 40, bold: true, color: C.accent1 });
    txt(s, "PC failure rate on sorting, 95% interval " + m[2] + " to " + m[3] + "%. About " + x[4] + " runs per bit.", { x: X + 0.3, y: 2.7, w: 3.8, h: 0.65, fontSize: 13, color: fg, valign: "top" });
  });
  txt(s, "Both agree. The small campaign is enough to separate the most fragile units.", { x: 0.5, y: 3.75, w: 9.0, h: 0.4, fontSize: 15, bold: true });
  txt(s, "Only the large one shows single bits: most bits of the next-instruction address (bits 9 and up) fail about 91% of the time, while bits of the current address fail about 6%, except one.", { x: 0.5, y: 4.2, w: 9.0, h: 0.7, fontSize: 13, valign: "top" });
  s.addNotes("Experiment E3, RQ3. Table 4 of studies/seu/paper/tables.md. reg_next_pc bits 9 and up about 91%; reg_pc about 6%, except bit 1 at 60%.");

  // ---- predictions ----
  s = slide("Four of 22 predictions failed, all reported", TR);
  const miss = [
    ["P1", "Parity alarms outnumber the failures of the unprotected core", "True on W4, not measurable on W1"],
    ["P7", "The variants fall in a fixed order of failures", "H0 and H3 are not separated; on W1 neither are H1 and H4"],
    ["Q3", "Most single-bit intervals of the small campaign are too wide to use", "Only 23 of 62 were wider than ±15 points"],
    ["S4", "The unprotected rate on W2 matches the value calculated from E1", "It did not, but the rule ignored E1's own uncertainty"],
  ];
  const bad = await icon(fa.FaTimesCircle, HEX.red);
  miss.forEach(([id, d, ev], i) => {
    const y = 1.25 + i * 0.72;
    card(s, 0.5, y, 9.0, 0.6, HEX.light, id + " row");
    s.addImage({ data: bad, x: 0.65, y: y + 0.16, w: 0.28, h: 0.28, altText: "not supported", objectName: id + " cross" });
    txt(s, id, { x: 1.05, y, w: 0.45, h: 0.6, fontSize: 14, bold: true, valign: "middle", color: C.text2 });
    txt(s, d, { x: 1.55, y, w: 3.95, h: 0.6, fontSize: 12, valign: "middle" });
    txt(s, ev, { x: 5.7, y, w: 3.65, h: 0.6, fontSize: 12, bold: true, valign: "middle" });
  });
  txt(s, "All 22 were committed before their runs. Boniface approved those for E1 and E5 beforehand, but saw those for E2 and E3 only afterwards.", { x: 0.5, y: 4.3, w: 9.0, h: 0.6, fontSize: 13, italic: true, color: C.accent3 });
  s.addNotes("studies/seu/docs/hypotheses.md. E1: 7 of 7 supported. E2: 6 of 8. E3: 2 of 3. E5: 3 of 4.");

  // ---- limits ----
  s = slide("What this study does not show", TR);
  const lim = [
    [fa.FaDesktop, "Simulation only", "No chip was made and nothing was irradiated."],
    [fa.FaMemory, "Memory assumed safe", "The 64 KB RAM is taken as protected and was never hit."],
    [fa.FaDotCircle, "One bit at a time", "Every bit is assumed equally likely to flip; no double flips."],
    [fa.FaTasks, "Two or three programs", "Variants ran on W1 and W4, and H4 also on W2. Not on W3 or W5."],
    [fa.FaRulerCombined, "One layout each", "One clock target per variant, and rough power estimates."],
    [fa.FaBook, "The idea is not new", "Selective hardening is established. New here is this combined, repeatable measurement."],
  ];
  for (let i = 0; i < 6; i++) {
    const [ic, h, d] = lim[i], x = 0.5 + (i % 3) * 3.1, y = 1.3 + Math.floor(i / 3) * 1.88;
    card(s, x, y, 2.8, 1.7, HEX.light, "limit " + i);
    await circleIcon(s, ic, x + 0.2, y + 0.17, 0.45, HEX.navy, HEX.amber, "limit" + i);
    txt(s, h, { x: x + 0.75, y: y + 0.17, w: 1.95, h: 0.45, fontSize: 14, bold: true, valign: "middle" });
    txt(s, d, { x: x + 0.2, y: y + 0.75, w: 2.4, h: 0.85, fontSize: 12, valign: "top" });
  }
  s.addNotes("Section 5 (threats to validity) and section 2 (related work) of studies/seu/paper/paper.md. Closest earlier work: Maniatakos and Makris 2010, CLEAR (Cheng et al. 2018), Dijks et al. 2026.");

  // ---------- Close ----------
  s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: TR });
  s.addText("Measure first, then protect what matters", { placeholder: "title" });
  s.addText("307,084 fault injections, six chip layouts, one laptop, open tools only. The paper is a draft; the next step is to submit it.", { placeholder: "body" });
  bitRow(s, 0.6, 0.55, 0.55, [0, 1, 1, 0, 1, 0, 0, 1], 5, true);
  txt(s, "See it live: make demo · github.com/BonnieMundia/seu-riscv", { x: 0.6, y: 4.75, w: 8.8, h: 0.35, fontSize: 12, color: C.background2 });
  s.addNotes("make demo runs the same bit flip in H0, H1, H2 and H5: wrong answer, caught, corrected, outvoted. Runs: E1 37,380 + E2 230,496 + E3 20,000 + E5 19,208 = 307,084.");

  const out = process.argv[2] || path.join(REPO, "docs/project/seu-riscv-deck.pptx");
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  console.log("written", out);
})();
