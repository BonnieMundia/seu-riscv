// regs_parity.v - SEU variant H1: register file with one even-parity bit per word.
//
// Plugs into PicoRV32's external register-file hook (`PICORV32_REGS`, picorv32.v line 51;
// the instance is at line ~1376). The generated core (make_core.py h1) adds three ports:
// ren1/ren2 say "the core uses the value on this port now", err reports a parity error on
// a used value. Parity DETECTS a single flipped bit but cannot say which one, so it cannot
// correct it: the run counts as `detected` (a real system would then trap or restart).
//
// Each word stores {parity, data}: 33 flip-flops, all of them fault targets (a flip of the
// parity bit itself also gives a detection, although the data is still correct).

module seu_regs_parity (
    input             clk, wen,
    input      [5:0]  waddr, raddr1, raddr2,
    input      [31:0] wdata,
    output     [31:0] rdata1, rdata2,
    input             ren1, ren2,
    output            err
);
    reg [32:0] regs [0:31];          // word 0 (x0) is never written; the core never reads it

    always @(posedge clk)
        if (wen) regs[waddr[4:0]] <= {^wdata, wdata};   // parity bit = XOR of the 32 data bits

    wire [32:0] w1 = regs[raddr1[4:0]];
    wire [32:0] w2 = regs[raddr2[4:0]];
    assign rdata1 = w1[31:0];
    assign rdata2 = w2[31:0];
    // XOR of all 33 bits is 0 for a good word, 1 if an odd number of bits flipped.
    assign err = (ren1 && ^w1) || (ren2 && ^w2);
endmodule
