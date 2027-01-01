# Atlas 1103A Emulator (`atlas.c` / `atlas.1`) — Interface & Debugging Roadmap

Prioritized monitor, CLI, and debugging improvements motivated by staged multi-pass runs and debugging across Phases A–D of the 1961 UNICODE compiler (`PX 1790`), and aimed at making **Phase E** (monolithic single-reel Uniservo 1 System Tape) and regression scripting simpler and more deterministic.

**Status:** All 4 groups (items 1–10) implemented, documented in `atlas.1` / `docs/atlas.pdf`, and verified via `make test` (`test-atlas-cli` + all CPU, FPU, Uniservo, SLAP, `stpaulasm`, and UNICODE regression suites).

---

## Group 1: Idempotent Scripted Control (Done)

Eliminates hidden toggle state in stdin-driven scripts while keeping existing bare commands backwards-compatible for interactive use.

1. **[x] Clear / set breakpoint commands (`cb`, `sb`)**
   * `cb <addr>` — clear breakpoint at octal `<addr>` (no-op if unset).
   * `cb all` (or bare `cb`) — clear all active breakpoints.
   * `sb <addr>` — idempotently set breakpoint at octal `<addr>` (no-op if already set).
   * `bp [<addr>]` / `b [<addr>]` preserved as toggle/list.
2. **[x] Explicit `0|1` arguments for panel switches (`mj`, `ms`, `f1`, `neff`)**
   * Optional `0|1` supported (`ms 1 1`, `ms 1 0`, `mj 2 0`, `f1 1`, `f1 0`, `neff 1`, `neff 0`); bare forms remain toggles.
3. **[x] Read-only / no-drum-save flag (`--no-save-drum` / `-n`)**
   * Skips writing `md` on exit (also added `-h` / `--help`).

---

## Group 2: Runaway Protection & Batch Exit Semantics (Done)

Turns ad-hoc `subprocess.run(..., timeout=...)` kills into clean, deterministic failures.

4. **[x] Instruction step limit (`run [<n>]` / `maxsteps [<n>]`)**
   * `run [<n>]` runs up to decimal `n` instructions, prints a limit message and `state` if hit, and defaults to `maxsteps` (`0` = unlimited, preserving original `run()` / `start` semantics).
   * `maxsteps [<n>]` shows or sets the persistent decimal limit for `start` and bare `run`.
5. **[x] Strict batch / error-exit mode (`-e` / `--strict`)**
   * Tracks `fault_flag` across all 12 fault sites in `atlas.c` and 3 fault sites in `fpu.c`; with `-e`, aborts remaining scripted input and exits `1` via `io_close(1)`.

---

## Group 3: Memory & Floating-Point Inspection (Done)

Reduces repetitive `show` commands and external Python decoding during debugging.

6. **[x] Memory range dump (`show <start> [<end>]` / `dump <start> [<end>]`)**
   * Single-argument `show <start>` keeps the 8-word window; `show <start> <end>` and `dump <start> [<end>]` disassemble contiguous octal ranges.
7. **[x] Floating-point display (`fshow <start> [<end>]`)**
   * Displays 1103AF packed floats (1's complement, 8-bit biased characteristic + 27-bit mantissa) in octal alongside `%.9g` decimal, flagging `(unnorm)` and `(zero-mant)` in a trailing note column (linked with `-lm` for `ldexp()`).

---

## Group 4: Tape & Post-Mortem Diagnostics (Done)

Targets the hardest class of bugs encountered in Phases C–D (stray tape writes, wild jumps, and buffer collisions).

8. **[x] Tape status & I/O tracing (`tapes`, `trace io [0|1]`)**
   * `tapes` lists mounted units with filename, block number, flags, and read/write counts (keeping the packed 20-byte `Uniservo` struct layout unchanged).
   * `trace io [0|1]` logs `EF`, forward/backward read, write, rewind, and flush operations with unit and block number.
9. **[x] Ring-buffer instruction trace (`last [<n>]`)**
   * 64-entry ring buffer recording `addr`, word, `op`, `al`, `ar`, and `q` in `cycle()`; displayed via `last [<n>]` (default 16) and automatically printed on fault during `start` / `run`.
10. **[x] Memory write watchpoint (`wp [<addr>]` / `cwp [<addr>|all]`)**
    * Halts execution during `start` / `run` on store to `<addr>` (manual console writes do not trigger it); guarded by `wp_any && run_flag` for negligible overhead when unset.

---

## Group 5: Hardware Extensions (Planned)

11. **[ ] Drum Zone Selection (Zone A / Zone B)**
    * Reference: Guenther F. Paprotny, *1103A and 1105 Programming: Special Discussion of Commands and Input-Output Equipment* (1958), Section `dd) Drum Zone Selection`, p. 50 (PDF p. 57; slice `1103A_1105_IOpgmg_1958 pp1-7,57.pdf`).
    * Hardware semantics:
      * Master Clear selects **Drum Zone A** (`0`).
      * `EF -v` with `v₂₆ = 1, v₁₅ = 1` (`(v) = 00 04001 02000` octal) selects **Drum Zone B** (`1`).
      * `EF -v` with `v₂₆ = 1` only (`(v) = 00 04000 00000` octal) selects **Drum Zone A** (`0`).
      * Once selected, all references to `40000–77777` octal automatically address the active drum zone until the next selection.
    * Implementation scope:
      * Double drum backing store (`2 * MAX_DRUM`, 32,768 words total) or optional Zone B file/buffer while keeping default single-drum `md` compatibility.
      * Handle `EF` zone-select decoding in `atlas.c` / `tape.c`, reset zone to A on Master Clear, route `40000–77777` reads/writes through the active zone, and expose zone state in `state` (plus optional regression test in `make test`).
    * *(Note: 1961 UNICODE `PX 1790` does not appear to reference or issue Drum Zone Selection.)*
12. **[ ] "Bull" 80-Column On-Line Card Unit (Reader / Punch)**
    * Reference: Guenther F. Paprotny, *1103A and 1105 Programming: Special Discussion of Commands and Input-Output Equipment* (1958), Section `V.e` (pp. 51–56) and Section `VII.C.1` (*Program Controlled Interrupt — The "Bull" Card Unit*, p. 88).
    * Optional 1103A on-line card reader/punch hardware (read/write channels, `EF` operation selection bit assignments, card read/write commands, fault handling, and program-controlled interrupt).
    * Implementation scope: not currently wired in `atlas.c` or `tape.c` (`ef_select()`). Requires extracting the `V.e` / `VII.C.1` pages from Paprotny before specifying exact bit assignments, file format, and console mount commands.

---

## Completion Summary

1. **Batch 1 — Done:** Group 1 (`sb`/`cb`, explicit `0|1` on switches, `-n`) + Group 2 (`run [<n>]`, `maxsteps [<n>]`, `-e`).
2. **Batch 2 — Done:** Group 3 (`show <start> <end>`, `dump`, `fshow` with note column).
3. **Batch 3 — Done:** Group 4 (`tapes`, `trace io`, `last [<n>]`, `wp`/`cwp`).

*(All commands and flags are documented in `atlas.1`, rebuilt into `docs/atlas.pdf`, and covered by `make test-atlas-cli`.)*
