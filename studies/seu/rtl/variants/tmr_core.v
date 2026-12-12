// tmr_core.v - SEU variant H5: full TMR. Three unmodified PicoRV32 cores run the same
// program in lockstep; a majority voter picks every output that leaves the core.
//
// All three cores get the same clock, reset and memory answers. If one bit of one core is
// upset, that core may go wrong for the rest of the run, but the other two still agree and
// out-vote it, so the memory and the output port see correct values. The voters are pure
// logic (no flip-flops), so under this study's fault model (flip-flop upsets only) they are
// never hit themselves. There is no resynchronisation: a second upset in another core could
// break the vote, but single flips only are studied (CLAUDE.md, assumptions).
//
// soc.v instantiates `SEU_CORE`; the define below makes it this module instead of picorv32.
// List this file BEFORE soc.v so the define is seen first.
`define SEU_CORE seu_tmr_core

module seu_tmr_core #(
    parameter [0:0] ENABLE_COUNTERS = 1, ENABLE_COUNTERS64 = 1, ENABLE_REGS_16_31 = 1,
    parameter [0:0] ENABLE_REGS_DUALPORT = 1, LATCHED_MEM_RDATA = 0, TWO_STAGE_SHIFT = 1,
    parameter [0:0] BARREL_SHIFTER = 0, TWO_CYCLE_COMPARE = 0, TWO_CYCLE_ALU = 0,
    parameter [0:0] COMPRESSED_ISA = 0, CATCH_MISALIGN = 1, CATCH_ILLINSN = 1,
    parameter [0:0] ENABLE_PCPI = 0, ENABLE_MUL = 0, ENABLE_FAST_MUL = 0, ENABLE_DIV = 0,
    parameter [0:0] ENABLE_IRQ = 0, ENABLE_TRACE = 0, REGS_INIT_ZERO = 0,
    parameter [31:0] PROGADDR_RESET = 32'h0000_0000, STACKADDR = 32'hffff_ffff
) (
    input             clk, resetn,
    output            trap,
    output            mem_valid, mem_instr,
    input             mem_ready,
    output     [31:0] mem_addr, mem_wdata,
    output     [ 3:0] mem_wstrb,
    input      [31:0] mem_rdata,
    // unused in this SoC (outputs left open by soc.v, inputs tied to 0)
    output            mem_la_read, mem_la_write,
    output     [31:0] mem_la_addr, mem_la_wdata,
    output     [ 3:0] mem_la_wstrb,
    output            pcpi_valid,
    output     [31:0] pcpi_insn, pcpi_rs1, pcpi_rs2,
    input             pcpi_wr,
    input      [31:0] pcpi_rd,
    input             pcpi_wait, pcpi_ready,
    input      [31:0] irq,
    output     [31:0] eoi,
    output            trace_valid,
    output     [35:0] trace_data
);
    // Outputs of each copy, packed: {trap, mem_valid, mem_instr, mem_addr, mem_wdata, mem_wstrb}
    wire [70:0] o_a, o_b, o_c;

`define SEU_TMR_COPY(name, o) \
    picorv32 #( \
        .ENABLE_COUNTERS(ENABLE_COUNTERS), .ENABLE_COUNTERS64(ENABLE_COUNTERS64), \
        .ENABLE_REGS_16_31(ENABLE_REGS_16_31), .ENABLE_REGS_DUALPORT(ENABLE_REGS_DUALPORT), \
        .LATCHED_MEM_RDATA(LATCHED_MEM_RDATA), .TWO_STAGE_SHIFT(TWO_STAGE_SHIFT), \
        .BARREL_SHIFTER(BARREL_SHIFTER), .TWO_CYCLE_COMPARE(TWO_CYCLE_COMPARE), \
        .TWO_CYCLE_ALU(TWO_CYCLE_ALU), .COMPRESSED_ISA(COMPRESSED_ISA), \
        .CATCH_MISALIGN(CATCH_MISALIGN), .CATCH_ILLINSN(CATCH_ILLINSN), \
        .ENABLE_PCPI(ENABLE_PCPI), .ENABLE_MUL(ENABLE_MUL), .ENABLE_FAST_MUL(ENABLE_FAST_MUL), \
        .ENABLE_DIV(ENABLE_DIV), .ENABLE_IRQ(ENABLE_IRQ), .ENABLE_TRACE(ENABLE_TRACE), \
        .REGS_INIT_ZERO(REGS_INIT_ZERO), .PROGADDR_RESET(PROGADDR_RESET), .STACKADDR(STACKADDR) \
    ) name ( \
        .clk(clk), .resetn(resetn), .trap(o[70]), \
        .mem_valid(o[69]), .mem_instr(o[68]), .mem_ready(mem_ready), \
        .mem_addr(o[67:36]), .mem_wdata(o[35:4]), .mem_wstrb(o[3:0]), .mem_rdata(mem_rdata), \
        .pcpi_wr(pcpi_wr), .pcpi_rd(pcpi_rd), .pcpi_wait(pcpi_wait), .pcpi_ready(pcpi_ready), \
        .irq(irq), \
        .mem_la_read(), .mem_la_write(), .mem_la_addr(), .mem_la_wdata(), .mem_la_wstrb(), \
        .pcpi_valid(), .pcpi_insn(), .pcpi_rs1(), .pcpi_rs2(), .eoi(), \
        .trace_valid(), .trace_data() \
    );

    (* keep_hierarchy *) `SEU_TMR_COPY(cpu_a, o_a)
    (* keep_hierarchy *) `SEU_TMR_COPY(cpu_b, o_b)
    (* keep_hierarchy *) `SEU_TMR_COPY(cpu_c, o_c)

    // Bitwise majority: each output bit is what at least two of the three copies say.
    wire [70:0] o = (o_a & o_b) | (o_a & o_c) | (o_b & o_c);
    assign {trap, mem_valid, mem_instr, mem_addr, mem_wdata, mem_wstrb} = o;

    assign {mem_la_read, mem_la_write, mem_la_addr, mem_la_wdata, mem_la_wstrb} = 0;
    assign {pcpi_valid, pcpi_insn, pcpi_rs1, pcpi_rs2, eoi, trace_valid, trace_data} = 0;
endmodule
