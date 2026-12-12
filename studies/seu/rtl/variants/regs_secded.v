// regs_secded.v - SEU variants H2 and H4: register file with SEC-DED (39,32) per word.
//
// SEC-DED = Single Error Correction, Double Error Detection: an extended Hamming code.
// Each 32-bit word is stored as 39 bits:
//   bit 0                      overall parity of the other 38 bits
//   bits 1, 2, 4, 8, 16, 32    Hamming check bits (positions that are powers of two)
//   the other 32 positions     the data bits, in order (3, 5, 6, 7, 9, ..., 38)
// On every read the decoder recomputes the checks:
//   syndrome = XOR of the positions of all 1 bits in 1..38 (0 for a good word);
//   parity   = XOR of all 39 bits.
//   parity 1, syndrome s != 0  -> one bit flipped, at position s: flip it back (corrected);
//   parity 1, syndrome 0       -> bit 0 itself flipped: the data is fine;
//   parity 0, syndrome != 0    -> two bits flipped: cannot correct, raise err.
// Reference: R. W. Hamming, "Error detecting and error correcting codes", Bell System
// Technical Journal 29(2), 1950. The corrected value is NOT written back (no scrubbing):
// a flipped bit stays in the stored word until the register is next written.
//
// Ports as regs_parity.v (PicoRV32 `PICORV32_REGS` hook + ren1/ren2/err from make_core.py).

module seu_regs_secded (
    input             clk, wen,
    input      [5:0]  waddr, raddr1, raddr2,
    input      [31:0] wdata,
    output     [31:0] rdata1, rdata2,
    input             ren1, ren2,
    output            err
);
    function automatic is_pow2(input integer i);
        is_pow2 = (i & (i - 1)) == 0;
    endfunction

    function automatic [38:0] encode(input [31:0] d);
        integer i, k, n;
        reg [38:0] c;
        begin
            c = 0;
            n = 0;
            for (i = 1; i <= 38; i = i + 1)
                if (!is_pow2(i)) begin c[i] = d[n]; n = n + 1; end
            for (k = 0; k < 6; k = k + 1)
                for (i = 1; i <= 38; i = i + 1)
                    if (((i >> k) & 1) && !is_pow2(i))
                        c[1 << k] = c[1 << k] ^ c[i];
            c[0] = ^c[38:1];
            encode = c;
        end
    endfunction

    // returns {double_error, data}
    function automatic [32:0] decode(input [38:0] c_in);
        integer i, n;
        reg [5:0] s;
        reg [38:0] c;
        reg [31:0] d;
        begin
            c = c_in;
            s = 0;
            for (i = 1; i <= 38; i = i + 1)
                if (c[i]) s = s ^ i[5:0];
            if (^c && s != 0 && s <= 38)
                c[s] = !c[s];                       // single error: correct it
            n = 0;
            d = 0;
            for (i = 1; i <= 38; i = i + 1)
                if (!is_pow2(i)) begin d[n] = c[i]; n = n + 1; end
            decode = {(!(^c_in) && s != 0) || (s > 38), d};
        end
    endfunction

    reg [38:0] regs [0:31];          // word 0 (x0) is never written; the core never reads it

    always @(posedge clk)
        if (wen) regs[waddr[4:0]] <= encode(wdata);

    wire [32:0] r1 = decode(regs[raddr1[4:0]]);
    wire [32:0] r2 = decode(regs[raddr2[4:0]]);
    assign rdata1 = r1[31:0];
    assign rdata2 = r2[31:0];
    assign err = (ren1 && r1[32]) || (ren2 && r2[32]);
endmodule
