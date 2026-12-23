#!/usr/bin/env python3
"""Name the last few flip-flops that the layout tools left without an RTL name.

Runs W4 for 3,000 cycles twice: the RTL in Verilator (a VCD waveform) and the finished chip in
engine.js. A nameless flip-flop gets the name of the missing RTL bit whose value was the same in
every cycle, but only if exactly one bit fits. Result: ff_aliases.json, used by build_data.py.
"""
import gzip
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "platform", "fi"))
import descriptor  # noqa: E402

CYCLES = 3000
DUMP = """
const fs=require('fs'),zlib=require('zlib');const {Engine}=require(process.argv[1]+'/engine.js');
const c=JSON.parse(zlib.gunzipSync(fs.readFileSync(process.argv[1]+'/data/'+process.argv[2]+'.json.gz')));
const p=JSON.parse(fs.readFileSync(process.argv[1]+'/data/programs.json')).w4_attitude;
const e=new Engine(c);e.load(p.image,1);const o={};
const q=c.ff_names.map((n,i)=>[n,e.ffs[4*i+2]]).filter(x=>x[0][0]==='?');for(const [n] of q)o[n]='';
for(let t=0;t<%d;t++){for(const [n,r] of q)o[n]+=e.v[r]&1;e.step(1e9);}
console.log(JSON.stringify(o));""" % CYCLES


def rtl_streams(vcd, wanted):
    """{(signal, bit): '0101...'} sampled once per clock cycle after reset."""
    ids, scope, value, out = {}, [], {}, {w: [] for w in wanted}
    t_edges, clk = 0, None
    lines = iter(open(vcd))
    for line in lines:
        t = line.split()
        if t[:1] == ["$scope"]:
            scope.append(t[2])
        elif t[:1] == ["$upscope"]:
            scope.pop()
        elif t[:1] == ["$var"]:
            name = ".".join(scope + [t[4]]).split("dut.", 1)[-1]
            ids.setdefault(t[3], []).append(name)
            if t[4] == "clk" and clk is None:
                clk = t[3]
        elif t[:1] == ["$enddefinitions"]:
            break
    by_name = {n: i for i, ns in ids.items() for n in ns}
    need = {by_name[s] for s, _ in wanted if s in by_name} | {clk}
    falling = 0
    for line in lines:
        if line[0] == "b":
            v, i = line[1:].split()
        elif line[0] in "01xz":
            v, i = line[0], line[1:].strip()
        else:
            continue
        if i in need:
            if i == clk and v == "0" and value.get(clk) == "1":    # just before the clock falls all is settled
                falling += 1
                for s, b in wanted:
                    w = value.get(by_name.get(s), "0")
                    out[(s, b)].append(w[-1 - b] if b < len(w) else "0")
            value[i] = v
    return {k: "".join(v) for k, v in out.items()}


def main():
    result = {}
    for v in ("h0", "h1", "h2", "h3", "h4", "h5"):
        chip = json.loads(gzip.open(os.path.join(HERE, "data", v + ".json.gz")).read())
        desc, ff = descriptor.load(os.path.join(ROOT, f"studies/seu/targets/soc_{v}.yaml"))
        have = set(chip["ff_names"])
        missing = [(s.signal, s.bit) for s in descriptor.sites(desc, ff) if f"{s.signal[4:]}:{s.bit}" not in have]
        vcd = os.path.join(sys.argv[1], v, "tb_soc.vcd")
        rtl = rtl_streams(vcd, missing)
        chipv = json.loads(subprocess.check_output(["node", "-e", DUMP, HERE, v]))
        aliases = {}
        for name, stream in chipv.items():
            fits = [k for k, r in rtl.items() if stream[:CYCLES - 50] in r and "1" in stream
                    and (name[1:6] == k[0][4:9] or not re.match(r"\?cpu_[abc]", name))]
            if len(fits) == 1:
                aliases[name[1:]] = f"{fits[0][0][4:]}[{fits[0][1]}]"
        # decoded_rs1/rs2 and decoded_imm_j hold the same instruction bits, so their values never
        # differ and cannot tell the two flip-flops apart. A flip can: on H0, 240 paired faults
        # agreed with the RTL 225 times when the flip-flop the netlist calls decoded_imm_j is the
        # register number, and 202 times the other way round. H3 and H5 are built the same way.
        if v in ("h0", "h3", "h5"):
            for k, n in list(aliases.items()):
                m = re.fullmatch(r"(.*)decoded_rs([12])\[(\d)\]", n)
                if m:
                    b = int(m[3])
                    twin = f"{m[1]}decoded_imm_j[{15 + b if m[2] == '1' else b or 11}]"
                    aliases[k], aliases[twin] = twin, n
        # Yosys re-encodes state machines (its "fsm_recode" step), so the netlist's bit numbers are
        # not the RTL's. Found by comparing values with the RTL: the bits of cpu_state are in the
        # opposite order (RTL bit 4 is never used and is gone), and mem_wordsize has one flip-flop
        # per size (chip bit 1 = byte, bit 2 = half word, bit 0 = word, which has no RTL bit).
        for pre in ("cpu_a.", "cpu_b.", "cpu_c.") if v == "h5" else ("",):
            if v not in ("h3", "h4"):                          # there cpu_state is kept, in three copies
                for chip_bit, rtl_bit in enumerate((7, 6, 5, 3, 2, 1, 0)):
                    aliases[f"{pre}cpu_state[{chip_bit}]"] = f"{pre}cpu_state[{rtl_bit}]"
            aliases[f"{pre}mem_wordsize[2]"] = f"{pre}mem_wordsize[0]"
            aliases[f"{pre}mem_wordsize[0]"] = f"{pre}mem_wordsize[2]"
        result[v] = aliases
        print(v, len(missing), "missing,", len(aliases), "matched:", aliases)
    with open(os.path.join(HERE, "ff_aliases.json"), "w") as f:
        json.dump(result, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
