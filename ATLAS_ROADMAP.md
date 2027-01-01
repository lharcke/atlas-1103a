# Atlas 1103A Emulator (`atlas.c` / `atlas.1`) — Interface & Debugging Roadmap

Prioritized monitor, CLI, and debugging improvements motivated by staged multi-pass runs and debugging across Phases A–D of the 1961 UNICODE compiler (`PX 1790`), and aimed at making **Phase E** (monolithic single-reel Uniservo 1 System Tape) and regression scripting simpler and more deterministic.

---

## Group 1: Idempotent Scripted Control (Highest Priority, Small Diff)

Eliminates hidden toggle state in stdin-driven scripts while keeping existing bare commands backwards-compatible for interactive use.

1. **Clear / set breakpoint commands (`cb`, `sb`)**
   * **Current limitation:** `bp <addr>` (`b`) toggles the breakpoint at `<addr>`, forcing external drivers to track toggle state across multi-pass runs (e.g., `04400` in Pass I, `77010` in Passes I–V).
   * **Planned change:**
     * `cb <addr>` — clear breakpoint at octal `<addr>` (no-op if unset).
     * `cb all` (or bare `cb`) — clear all active breakpoints.
     * `sb <addr>` — idempotently set breakpoint at octal `<addr>` (no-op if already set).
     * Keep `bp <addr>` as-is (or optionally document `sb`/`cb` as preferred for scripts).
2. **Explicit `0|1` arguments for panel switches (`mj`, `ms`, `f1`, `neff`)**
   * **Current limitation:** `mj <n>`, `ms <n>`, `f1`, and `neff` all toggle.
   * **Planned change:** Accept optional `0|1` (e.g., `ms 1 1`, `ms 1 0`, `mj 2 0`, `f1 1`, `f1 0`, `neff 1`, `neff 0`), keeping the bare form as a toggle for backwards compatibility.
3. **Read-only / no-drum-save flag (`--no-save-drum` / `-n`)**
   * **Current limitation:** `./atlas` always writes `md` on `quit`, so staged tests must copy `pass1_md` → `md` before each run.
   * **Planned change:** Optional flag to skip writing `md` on exit.

---

## Group 2: Runaway Protection & Batch Exit Semantics

Turns ad-hoc `subprocess.run(..., timeout=...)` kills into clean, deterministic failures.

4. **Instruction step limit (`run <n>` / `maxsteps <n>`)**
   * **Current limitation:** `./atlas` runs at native C speed until halt, breakpoint, or `SIGINT`.
   * **Planned change:** Stop cleanly after `n` executed instructions, report the limit hit, and print `state`.
5. **Strict batch / error-exit mode (`-e`)**
   * **Current limitation:** Faults (`MT-Fault`, `MCT-Fault`, `Print-Fault`, `Characteristic overflow fault`) print to stdout, then `./atlas` continues reading stdin and exits `0`.
   * **Planned change:** With `-e`, return a non-zero exit code on hardware/tape fault (and optionally abort remaining scripted input).

---

## Group 3: Memory & Floating-Point Inspection

Reduces repetitive `show` commands and external Python decoding during debugging.

6. **Memory range dump (`show <start> <end>` / `dump <start> <end>`)**
   * **Current limitation:** `show <addr>` only disassembles a small fixed window around a single address.
   * **Planned change:** Accept an optional end address to dump a contiguous octal range of instructions/data (useful for arrays, constant pools, and Data Index tables).
7. **Floating-point display (`fshow <addr>` or float decode in `show`)**
   * **Current limitation:** Verifying 1103AF packed floats (1's complement, 8-bit biased characteristic + 27-bit mantissa) requires external scripts.
   * **Planned change:** Add `fshow <addr> [<end>]` (or an optional decoded float column) showing octal alongside the decimal 1103AF value.

---

## Group 4: Tape & Post-Mortem Diagnostics

Targets the hardest class of bugs encountered in Phases C–D (stray tape writes, wild jumps, and buffer collisions).

8. **Tape status & I/O tracing (`tapes`, `trace io`)**
   * **Current limitation:** Tape position appears only inside `state` (`[1:obj.tap (blk 1,BOT)]`) with no read/write history.
   * **Planned change:** Add `tapes` (unit, filename, block, direction/mode, read/write counts) and `trace io` (log `EF`, read, write, rewind, and flush operations with unit and block number).
9. **Ring-buffer instruction trace (`last <n>`)**
   * **Current limitation:** When a program jumps wildly (e.g., to `00000` or `30000`), only the final `pak`/`sar` is visible.
   * **Planned change:** Maintain a small fixed ring buffer (e.g., last 32–64 executed instructions with `pak`, word, opcode, `al`, `ar`, `q`) and display it via `last [<n>]` or automatically on fault.
10. **Memory write watchpoint (`wp <addr>` / `cwp`)**
    * **Current limitation:** No way to catch which instruction overwrites a specific cell.
    * **Planned change:** Optional write watchpoint to halt on store to `<addr>` — useful for self-modifying 1103A code and buffer-overlap bugs (e.g., `obj_loader` vs. compiled segments or shared `WI`/`RI` globals).

---

## Suggested Implementation Order

1. **Batch 1 (before or alongside Phase E):** Group 1 (`cb`/`sb`, explicit `0|1` on switches, `-n`) + Group 2 (`run <n>`, `-e`).
2. **Batch 2 (quality-of-life):** Group 3 (`show <start> <end>`, `fshow`).
3. **Batch 3 (deep diagnostics as needed):** Group 4 (`tapes`, `trace io`, `last <n>`, `wp`).

*(Whenever commands or flags are added to `atlas.c`, update `atlas.1` and add focused regression checks in `Makefile`.)*
