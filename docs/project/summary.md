# When a single bit goes wrong: protecting a small computer chip from radiation

*Project summary for a general audience · Version 3 · 22 December 2026*

## The problem

Computer chips store information as billions of tiny on/off switches called bits. Particles from space, and the showers they create in the atmosphere, can hit a chip and flip one of those switches. Nothing breaks, but the stored value is now wrong. This is called a *soft error*.

On the ground this is rare. At aircraft cruising height it happens far more often, and in space more often still. A flipped bit can crash a flight computer, or worse, make it give a wrong answer that looks perfectly normal.

The usual fix is to build everything three times and take a vote. That works, but it makes the chip roughly three times bigger and more power-hungry. This project asks a cheaper question: **which parts of a processor actually matter when a bit flips, and what is the smallest protection that covers them?**

## What the project does

The project uses a small, free, open-source processor design called PicoRV32. Instead of real radiation, it uses computer simulation: run a program, flip one bit at a random moment, and see what happens. The program might still give the right answer, give a wrong answer, crash, or freeze.

Repeating this thousands of times shows which parts of the processor are most fragile. The project then adds a few cheaper kinds of protection and compares them with the "build it three times" approach, counting both the reliability gained and the extra chip size.

Everything uses free tools, so anyone can repeat it.

## The answer

**Protecting a few well-chosen parts removes most of the failures for a fraction of the cost.**

| Protection | Failures removed | Extra chip area |
|---|---|---|
| Build everything three times | none seen in 38,416 experiments | about 195% |
| **Protect the scratch storage, the program counter and the control logic** | **84% to 93%, depending on the program** | **28%** |
| Protect only the program counter and control logic | no measurable gain | 10% |

Everything here is simulation. No chip was made and nothing was put under real radiation.

## How we got there

**Step 1: make sure the processor works.** Five test programs (multiplying tables of numbers, sorting a list, checking data for corruption, keeping an aircraft steady, and checking aircraft position messages) all give exactly the right answers. A separate reference model agreed with the processor on every single instruction.

**Step 2: find the weak spots.** The first 37,380 experiments showed that:

- **The control logic is the most fragile part, bit for bit.** A flip there causes a failure about 64% of the time. It is also tiny, only 20 bits.
- **The program counter, which tracks the next instruction, is second**, at about 47%.
- **The register file, the processor's scratch storage, fails about 30% of the time, but it is by far the biggest part (992 bits).** Counting its size, it causes roughly three-quarters of all failures, if every bit is equally likely to be hit.
- **How fragile the scratch storage is depends a lot on the program**, from about 15% for sorting to about 43% for the flight-control program.

**Step 3: add protection and measure again.** Five protected versions were built and tested the same way, in 230,496 more experiments. Each version was also turned into a complete chip layout with free design tools, to measure how much space it takes.

**The surprise:** protecting only the most fragile parts did not measurably help. They break easily, but they are so small that they are rarely hit. Size matters as much as fragility.

**Step 4: check that it holds elsewhere.** The best mix removed 91% and 93% of failures on the first two programs. Those two suit it well, so it was also tried on sorting, where it removed 84%. The benefit is real, but how big it is depends on the program.

## How far to trust it

- **Predictions were written down before each round of experiments.** Four of the 22 turned out wrong, or partly wrong, and all four are reported.
- **The protections were compared on two or three programs, not all five.**
- **The computer's main memory was assumed to be protected already**, and only one flipped bit at a time was tested.
- **The power figures are rough estimates**, so they are not used as a headline.
- The research paper is a draft. It has not been submitted or reviewed by other scientists.

## What comes next

All four planned milestones are finished. What remains is to submit the paper. An interactive 3D explorer, a 46-second film of one bit flip and a short live demo that runs on a laptop have also been made. The explorer and the film can be seen on the [project page](https://eee-portfolio-rho.vercel.app/projects/seu-riscv).

## Why it matters

Designers of small processors for drones, aircraft and satellites could get most of the safety for a fraction of the cost, if they first measure which parts matter for the program they will actually run. Protecting parts without measuring can waste effort, and in this project it would have. Everything is free and open, so others can check the work or reuse it.
