# Uploading the data to Zenodo (Boniface does this)

1. Sign in at <https://zenodo.org> and start a new upload.
2. Drop in `studies/seu/release/seu-riscv-data-v1.zip` (`make data-package` rebuilds it in `build/seu/release/`).
3. Fill in the form with the text below, save the draft and read it once more.
4. Reserve the DOI in the draft, so it can go into the paper. Publish last: a published record is meant to stay.

| Field | Text |
|---|---|
| Resource type | Dataset |
| Title | Fault-injection data: selective hardening of an open-source RISC-V core against single-event upsets |
| Creator | Boniface Mundia (add your ORCID if you have one) |
| Licence | Creative Commons Attribution 4.0 International |
| Version | 1 |
| Keywords | single-event upset, fault injection, RISC-V, PicoRV32, selective hardening, TMR, SEC-DED, SKY130 |
| Related work | https://github.com/BonnieMundia/seu-riscv (is supplement to) |

**Description**

Raw results of 307,084 simulated single-bit upsets in the open-source RISC-V core PicoRV32 (RV32I) and five
protected variants: register-file parity, register-file SEC-DED, triplicated program counter and control state, the
last two combined, and full triplication. Each row gives the flipped flip-flop, the clock cycle, the program and the
outcome (masked, silent data corruption, crash, hang or detected). The package includes the campaign settings and
seeds, the list of fault sites, the predictions written before the campaigns, and a script that checks the files and counts
the failures again. All results are from simulation; no hardware was built or irradiated.
