# 1961 UNICODE Compiler (`PX 1790`) — Remaining Modules & Roadmap

**Current Baseline (`v0.7.5` / `main`):**
* **Pass I (`run_pass1_test.py`):** Complete (29 modules: `trans_setup`, `trans_subs`, `trans_conv`, `pass1_ln`, `dim1_trans`, `dim2_trans`, `trans_errors`, and all 15 statement translators). Verified on `hello.uni`, `matinv.uni` (46 sentences), and `simplex.uni` (79 sentences) with zero diagnostics.
* **Pass II–IV + Execution (`run_pass34_test.py` / `make test-unicode-pass34`):** End-to-end compilation and execution working for `examples/unicode/hello.uni` (`START .`, `X = 1.5 .`, `Y = X + 2.0 .`, `END .` -> `X = 1.5` at `07774`, `Y = 3.5` at `07775`).
* **Tools (`uni2tap.c`, `stpaulasm.c`):** ASCII `.uni` decks convert cleanly to 120-word Excess-Three `.tap` Problem Tapes (`examples/unicode/hello.uni`, `matinv.uni`, `fixsub.uni`, `simplex.uni`).

---

## 1. Missing Pass II Code Generators (`PX 1790 Vol. II–III`)

Currently `examples/use/` contains the **6 generators** required for `hello.uni` (`start_gen`, `stop_gen`, `eot_gen`, `eq_gen1`, `eq_gen2`, `eq_gen3`). The remaining statement generators are needed to compile the full PX 1790 Vol. I sample programs (`matinv.uni`, `fixsub.uni`, `simplex.uni`):

| Generator Module | UNICODE Statement | Needed By |
| :--- | :--- | :--- |
| `vary_gen_1103a.use` | `VARY` loop control (`VARY I 0(1)M ...`) | `matinv.uni`, `fixsub.uni`, `simplex.uni` |
| `if_gen_1103a.use` | `IF` conditional jump (`IF ... JUMP TO ...`) | `matinv.uni`, `fixsub.uni`, `simplex.uni` |
| `jump_gen_1103a.use` | `JUMP` unconditional transfer | `matinv.uni`, `fixsub.uni`, `simplex.uni` |
| `resume_gen_1103a.use` | `RESUME` loop continuation | `matinv.uni`, `simplex.uni` |
| `type_gen_1103a.use` | `TYPE` online Flexowriter output (`TYPE E .`) | `matinv.uni`, `simplex.uni` |
| `list_gen_1103a.use` | `LIST` magnetic tape output (`LIST ... TAPE 4 .`) | `matinv.uni`, `simplex.uni` |
| `read_gen_1103a.use` | `READ` data tape input (`READ X .`) | `simplex.uni` |
| `compute_gen_1103a.use` | `COMPUTE` sub-program call (`COMPUTE FIX(...)`) | `fixsub.uni` |
| `exit_gen_1103a.use` | `EXIT` sub-program return | `fixsub.uni` |
| `print_gen_1103a.use` | `PRINT` high-speed printer output | General UNICODE programs |

*(Note: Also verify `gen_setup_1103a.use` drum-to-core dispatch table entries and `gen_subs_1103a.use` common subroutines as each generator is added.)*

---

## 2. Missing Permanent Library Routines (`u2.tap` — `PX 1790 Vol. I`, Section II.B, pp. 74–128)

Currently `u2.tap` in `run_pass2_test.py` and `run_pass34_test.py` is a **stub catalog tape** (`LIB` / `TAPE` directory headers only, no executable routine bodies). All 10 Permanent Library routines are documented in `PX1790_unicodCmpTecV1_Apr61.pdf` (PDF pages 79–128):

| Library ID | Routine Name | PDF Pages (Vol. I) | Purpose & Sample Deck Usage |
| :--- | :--- | :--- | :--- |
| `50002` | Flex-Print (`TP`) | pp. 79–80 | On-line typewriter Flex code print-out |
| `50012` | General Power (`PW` / `GENPOW`) | pp. 81–83 | $x^y$ exponentiation (`N^2` in `matinv.uni`) |
| `50022` | Variable Exponent (`VP` / `VAREXP`) | pp. 84–86 | Floating-point variable power |
| `50031` | Natural Logarithm (`LN`) | pp. 88–89 | $\ln(x)$ single-precision floating point |
| `50041` | Exponential (`EX`) | pp. 91–92 | $e^x$ single-precision floating point |
| `50051` | Square Root (`SQ`) | pp. 94–95 | $\sqrt{x}$ single-precision floating point |
| `50062` | Floating-Point Print (`VC`) | pp. 97–100 | Decimal conversion & typewriter print (`TYPE E .` in `matinv.uni`) |
| `50077` | "Inner" List (`WI`) | pp. 101–110 | Tape formatting & output (`LIST ... TAPE 4 .` in `matinv.uni`, `simplex.uni`) |
| `50100` | "Inner" Read (`RI`) | pp. 111–126 | Automatic Data Read-In & `READ` (`matinv.uni`, `simplex.uni`) |
| `50112` | Integer Print (`CI`) | pp. 127–128 | Fixed-point decimal print (`TYPE K .`, `TYPE MR .` in `simplex.uni`) |

*(Note: `PX 1790 Vol. I` pp. 58–73 also contains the **UNICODE Librarian (`WFUA05`)** listing used to build `u2.tap` from assembled library routines.)*

---

## 3. Optional Pass V — High-Speed Printer Listing (`PX 1790 Vol. III`)

* **Pass V (`list_pass5` / High-Speed Printer output):** Formats the compiled Object Program, symbol allocations, and segment map onto an output tape for off-line printing. Not required for Object Program execution (`obj_loader_1103a.use`), but completes the archival PX 1790 compiler suite.

---

## 4. Plan to Move Forward

### Phase A: Build Real Permanent Library Tape (`u2.tap`) from `PX 1790 Vol. I` (pp. 79–128)
1. Transcribe the 10 Permanent Library routines (`50002`–`50112`) from `PX1790_unicodCmpTecV1_Apr61.pdf` into `examples/use/lib_*.use` and assemble cleanly with `stpaulasm`.
2. Build a real `u2.tap` generator script (matching the exact `LIB` / `TAPE` catalog and routine prelude format expected by `dim2_trans_1103a.use` and `proc_1103a.use`).
3. Verify that `proc_1103a.use` (Pass IV) automatically links and embeds referenced library routines (`50012`, `50062`, `50077`, `50100`) into the compiled Object Program.

### Phase B: Transcribe Core Control & I/O Pass II Generators (`PX 1790 Vol. II–III`)
1. Extract and transcribe the **6 generators** needed for `examples/unicode/matinv.uni`:
   * `vary_gen_1103a.use`
   * `if_gen_1103a.use`
   * `jump_gen_1103a.use`
   * `resume_gen_1103a.use`
   * `type_gen_1103a.use`
   * `list_gen_1103a.use`
2. Wire them into the Pass II system tape (`u1_pass2.tap`) and `gen_setup_1103a.use` dispatch table.

### Phase C: End-to-End 2x2 Matrix Inversion (`matinv.uni`) Compilation & Execution
1. Scale `matinv.uni` to a $2 \times 2$ matrix ($N=2, M=1$, e.g., $A = \begin{pmatrix} 4 & 7 \\ 2 & 6 \end{pmatrix}$) with an input data tape on Uniservo 4.
2. Compile all 4 passes (`uni2tap` -> Pass I -> Pass II -> Pass III -> Pass IV), load via `obj_loader_1103a.use`, execute on `atlas`, and verify the printed error `E < 0.01` on `tw` and inverse matrix $A^{-1} = \begin{pmatrix} 0.6 & -0.7 \\ -0.2 & 0.4 \end{pmatrix}$ on Servo 4.

### Phase D: Remaining Generators (`read_gen`, `compute_gen`, `exit_gen`, `print_gen`) & Pass V
1. Add `read_gen_1103a.use` to compile and execute `examples/unicode/simplex.uni` (Dantzig Simplex solver).
2. Add `compute_gen_1103a.use` and `exit_gen_1103a.use` to support user-defined sub-programs (`examples/unicode/fixsub.uni`).
3. Optionally transcribe `print_gen_1103a.use` and Pass V (High-Speed Printer Listing) from `PX 1790 Vol. III`.
