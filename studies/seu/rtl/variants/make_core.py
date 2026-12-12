#!/usr/bin/env python3
"""Make a hardened copy of PicoRV32 for one SEU variant, without touching the upstream file.

    make_core.py h3 build/seu/rtl/picorv32_h3.v

The upstream file (platform/rtl/picorv32/picorv32.v) is read, changed by a few exact text
edits, and written to the output. Every edit must match exactly where expected, or the
script stops: if PicoRV32 is ever updated, a silent half-applied edit is impossible.
`make variant-diff VARIANT=h3` shows the full difference from upstream.

Variants (CLAUDE.md, "Variants"):
  h1  register file with one parity bit per word (studies/seu/rtl/variants/regs_parity.v)
  h2  register file with SEC-DED (39,32) per word (studies/seu/rtl/variants/regs_secded.v)
  h3  triple modular redundancy (TMR) on the PC and control-state flip-flops
  h4  h2 + h3
  h5  not made here: three unmodified cores and a voter (studies/seu/rtl/variants/tmr_core.v)

How each edit works, in plain words: docs/learning/phase6.md.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
UPSTREAM = ROOT / "platform/rtl/picorv32/picorv32.v"

# The flip-flops of E1's `pc` and `control` units (studies/seu/targets/soc_h0.yaml).
# name -> width as written in the declaration
TMR_REGS = {
    "reg_pc": "[31:0]", "reg_next_pc": "[31:0]",
    "cpu_state": "[7:0]", "trap": "",
    "latched_store": "", "latched_stalu": "", "latched_branch": "", "latched_compr": "",
    "latched_trace": "", "latched_is_lu": "", "latched_is_lh": "", "latched_is_lb": "",
    "latched_rd": "[regindex_bits-1:0]",
}
REGS_MODULE = {"h1": "seu_regs_parity", "h2": "seu_regs_secded", "h4": "seu_regs_secded"}


def replace_once(text, old, new, what):
    n = text.count(old)
    if n != 1:
        sys.exit(f"make_core: {what}: expected 1 match, found {n}")
    return text.replace(old, new)


def vote(name):
    a, b, c = (f"{name}_tmr_{x}" for x in "abc")
    return f"({a} & {b}) | ({a} & {c}) | ({b} & {c})"


def tmr_decl(name, width):
    w = f"{width} " if width else ""
    return (f"\t(* keep *) reg {w}{name}_tmr_a, {name}_tmr_b, {name}_tmr_c;  // SEU H3: three copies\n"
            f"\twire {w}{name} = {vote(name)};  // SEU H3: majority vote\n")


def add_tmr(text):
    """Triplicate the PC and control-state flip-flops; everything else reads the voted value."""
    # 1. Declarations: the original `reg` becomes three regs + a voted wire of the same name.
    text = replace_once(text, "\toutput reg trap,", "\toutput trap,", "trap port")
    text = replace_once(text, "\treg [31:0] reg_pc, reg_next_pc, reg_op1, reg_op2, reg_out;\n",
                        "\treg [31:0] reg_op1, reg_op2, reg_out;\n"
                        + tmr_decl("reg_pc", "[31:0]") + tmr_decl("reg_next_pc", "[31:0]")
                        + "\t(* keep *) reg trap_tmr_a, trap_tmr_b, trap_tmr_c;  // SEU H3: three copies\n"
                        + f"\tassign trap = {vote('trap')};  // SEU H3: majority vote\n",
                        "reg_pc declaration")
    for name, width in TMR_REGS.items():
        if name in ("reg_pc", "reg_next_pc", "trap"):
            continue
        w = f"{width} " if width else ""
        text = replace_once(text, f"\treg {w}{name};\n", tmr_decl(name, width), f"{name} declaration")

    # 2. Assignments: `x <= e;` (alone on its line) becomes one assignment per copy. Each copy
    # gets the same expression, so in a fault-free run all three always hold the same value.
    names = "|".join(TMR_REGS)
    stmt = re.compile(rf"^(\s*)({names})(\[[^\]]*\])?\s*<=\s*(.*);\s*$", re.M)
    count = 0

    def triple(m):
        nonlocal count
        count += 1
        ind, name, sel, expr = m.groups()
        sel = sel or ""
        copies = " ".join(f"{name}_tmr_{x}{sel} <= {expr};" for x in "abc")
        return f"{ind}begin {copies} end  // SEU H3"
    text = stmt.sub(triple, text)
    # Anything left that still assigns an original name was missed: stop.
    left = re.findall(rf"^.*\b({names})\b(\[[^\]]*\])?\s*<=(?!=).*$", text, re.M)
    left = [l for l in left if "SEU H3" not in l]
    if left:
        sys.exit(f"make_core: assignments not converted: {left}")
    return text, count


def add_regs(text, module):
    """Use an external register file (upstream hook `PICORV32_REGS`, picorv32.v line 51) and
    tell it when the core really uses a value it reads, so the check does not fire on reads
    the core throws away (PicoRV32 reads two registers every cycle, whatever the instruction)."""
    text = f"`define PICORV32_REGS {module}  // SEU: hardened register file\n" + text
    # The error flag leaves the core as an output port. A real system wires it to a trap or
    # reset controller; here soc.v leaves it open and the fault harness watches it (+detect).
    # Without a port, synthesis removes the whole checker, as nothing uses its result
    # (found 12 Dec 2026: H1 had no more flip-flops than H0, even with (* keep *)).
    first = "\tinput clk, resetn,\n\toutput reg trap,\n\n\toutput reg        mem_valid,\n"
    text = replace_once(text, first,
                        first + "\toutput            seu_err,  // SEU: uncorrectable register-file error\n",
                        "port list of module picorv32")
    gate = (
        "\t\t.rdata2(cpuregs_rdata2),\n"
        "\t\t.ren1(seu_rs1_used),  // SEU: the value read on port 1 is used now\n"
        "\t\t.ren2(seu_rs2_used),\n"
        "\t\t.err(seu_err)         // SEU: uncorrectable error seen on a used value\n"
        "\t);\n"
        "`ifndef SYNTHESIS\n"
        "`ifndef SEU_NO_GATE_CHECK\n"
        "\t// Self-check (simulation only): a use predicted here must match the core's own\n"
        "\t// dbg_rs*val_valid flags one cycle later, and the other way round.\n"
        "\treg seu_rs1_any_q = 0, seu_rs2_any_q = 0, seu_v1_q = 0, seu_v2_q = 0;\n"
        "\talways @(posedge clk) begin\n"
        "\t\tseu_rs1_any_q <= resetn && seu_rs1_any; seu_rs2_any_q <= resetn && seu_rs2_any;\n"
        "\t\tseu_v1_q <= dbg_rs1val_valid; seu_v2_q <= dbg_rs2val_valid;  // value before this edge\n"
        "\tend\n"
        "\talways @(negedge clk) if (resetn) begin  // after the edge: did each flag just rise?\n"
        "\t\tif (seu_rs1_any_q != (dbg_rs1val_valid && !seu_v1_q) || seu_rs2_any_q != (dbg_rs2val_valid && !seu_v2_q)) begin\n"
        "\t\t\t$display(\"SEU_GATE_MISMATCH rs1 %b/%b rs2 %b/%b\", seu_rs1_any_q, dbg_rs1val_valid, seu_rs2_any_q, dbg_rs2val_valid);\n"
        "\t\t\t$fatal(1);\n"
        "\t\tend\n"
        "\tend\n"
        "`endif\n"
        "`endif\n"
    )
    # Declared before the instance that uses them (clearer, and no implicit wires).
    decl = (
        "\t// When does PicoRV32 use a register value? Only in state ld_rs1 (dual-port register\n"
        "\t// file), in the branches of the `cpu_state_ld_rs1` case that copy cpuregs_rs1/rs2 into\n"
        "\t// reg_op1/reg_op2/reg_sh (the same places that set dbg_rs1val_valid/dbg_rs2val_valid).\n"
        "\t// Valid for this study's configuration only: ENABLE_REGS_DUALPORT=1, no IRQ, no PCPI,\n"
        "\t// no barrel shifter. The simulation check below stops the run if that is ever wrong.\n"
        "\twire seu_rs1_any = cpu_state == cpu_state_ld_rs1 && !instr_trap && !is_lui_auipc_jal;\n"
        "\twire seu_rs2_any = seu_rs1_any && !is_lb_lh_lw_lbu_lhu && !is_slli_srli_srai\n"
        "\t                   && !is_jalr_addi_slti_sltiu_xori_ori_andi;\n"
        "\twire seu_rs1_used = seu_rs1_any && decoded_rs1 != 0;  // x0 is never read from the file\n"
        "\twire seu_rs2_used = seu_rs2_any && decoded_rs2 != 0;\n"
    )
    text = replace_once(text, "\t`PICORV32_REGS cpuregs (\n", decl + "\t`PICORV32_REGS cpuregs (\n",
                        "register file instance start")
    return replace_once(text, "\t\t.rdata2(cpuregs_rdata2)\n\t);\n", gate, "register file instance")


def make(variant):
    text = UPSTREAM.read_text()
    notes = []
    if variant in REGS_MODULE:
        text = add_regs(text, REGS_MODULE[variant])
        notes.append(f"register file {REGS_MODULE[variant]}")
    if variant in ("h3", "h4"):
        text, n = add_tmr(text)
        notes.append(f"TMR on {len(TMR_REGS)} registers, {n} assignments triplicated")
    if not notes:
        sys.exit(f"make_core: no core changes for variant {variant!r} (h1-h4 only)")
    head = (f"// GENERATED by studies/seu/rtl/variants/make_core.py {variant} from\n"
            f"// platform/rtl/picorv32/picorv32.v (ISC licence: platform/rtl/picorv32/COPYING).\n"
            f"// Do not edit: change make_core.py instead. Changes: {'; '.join(notes)}.\n")
    return head + text, notes


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    variant, out = sys.argv[1], Path(sys.argv[2])
    text, notes = make(variant)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print(f"{out}: {'; '.join(notes)}")


if __name__ == "__main__":
    main()
