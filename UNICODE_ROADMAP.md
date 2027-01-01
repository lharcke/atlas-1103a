# 1961 UNICODE Compiler (`PX 1790`) — Remaining Modules & Roadmap

**Current Baseline (`79eaac2` / `main`):**
* **Pass I (`run_pass1_test.py` / `make test-unicode-pass1`):** Complete (29 modules: `trans_setup`, `trans_subs`, `trans_conv`, `pass1_ln`, `dim1_trans`, `dim2_trans`, `trans_errors`, and all 15 statement translators). Verified on `hello.uni`, `matinv.uni` (46 sentences), and `simplex.uni` (79 sentences) with zero diagnostics.
* **Pass II–IV + Execution (`run_pass34_test.py` / `make test-unicode-pass34`):** End-to-end compilation and execution working for `examples/unicode/hello.uni` (`START .`, `X = 1.5 .`, `Y = X + 2.0 .`, `END .` → `X = 1.5` at `07774`, exact `Y = 3.5` `20 27000 00000` at `07775`).
* **Permanent Library Math Suite (`run_mathlib_test.py` / `make test-unicode-mathlib`):** End-to-end 4-pass compilation, automatic Pass IV linking/relocation of all 6 math/print library routines (`50002`–`50051`, `01000–01565` = `0566` octal words), and execution via relocated `obj_loader_1103a.use` (`LD02000`/`LE02064`/`LT02124`) passing for `examples/unicode/mathlib.uni`:
  * `X = 2.0` (`202400000000`, `err=0.00e+00`)
  * `S = SQRT X` (`201552023632`, `1.414213568`, `err=5.60e-09`)
  * `Z = LN X` (`200542710300`, `0.693147182`, `err=1.90e-09`)
  * `E = EXP 1.0` (`202533741243`, `2.718281835`, `err=6.86e-09`)
  * `V = X POW 3.5` (`204552023632`, `11.313708544`, `err=4.48e-08`)
  * `G = 3.0 POW 4.0` (`207504000000`, `81.000000000`, `err=0.00e+00`)
* **1103AF FPU & Toolchain (`fpu.c`, `stpaulasm.c`, `uni2tap.c`):** Full `make test` passes (`NPuv` 35-bit mask & `mag << 27` / `exp + 8` per U-1519 `2-159`, `NPuv` unconditional `(X) -> Q`, `A34` half-LSB rounding per U-1519 `2-133d`, `A<octal>` = `032000 + octal`, inline `10 u v` flag word emission, `emit_off` for `RE <body_reg>1000` library preludes).

---

## 1. Missing Pass II Code Generators (`PX 1790 Vol. II–III`)

Currently `examples/use/` contains the **6 generators** required for `hello.uni` and `mathlib.uni` (`start_gen`, `stop_gen`, `eot_gen`, `eq_gen1`, `eq_gen2`, `eq_gen3`). The remaining statement generators are needed to compile the full PX 1790 Vol. I sample programs (`matinv.uni`, `fixsub.uni`, `simplex.uni`):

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

## 2. Permanent Library Routines (`PX 1790 Vol. I`, Section II.B, pp. 74–128)

**All 10 of 10 routines (plus Catalog `LC` and Op File I `PF`) are complete** (`2ef1427`, packaged onto `u1_pass4.tap`):

| Library ID | Routine Name | Status | File / PDF Pages (Vol. I) | Purpose & Sample Deck Usage |
| :--- | :--- | :--- | :--- | :--- |
| `50002` | Flex-Print (`TP`/`PT`) | **Done** | `lib_flexpt_1103a.use` (pp. 79–80) | On-line typewriter Flex code print-out |
| `50012` | General Power (`PW`/`GP`) | **Done** | `lib_genpow_1103a.use` (pp. 81–83) | $x^y$ exponentiation (`N^2` in `matinv.uni`) |
| `50022` | Variable Exponent (`VP`/`VE`) | **Done** | `lib_varexp_1103a.use` (pp. 84–86) | Floating-point variable power |
| `50031` | Natural Logarithm (`LN`/`LG`) | **Done** | `lib_ln_1103a.use` (pp. 88–89) | $\ln(x)$ single-precision floating point |
| `50041` | Exponential (`EX`/`XP`) | **Done** | `lib_exp_1103a.use` (pp. 91–92) | $e^x$ single-precision floating point |
| `50051` | Square Root (`SQ`/`SR`) | **Done** | `lib_sqrt_1103a.use` (pp. 94–95) | $\sqrt{x}$ single-precision floating point |
| `50062` | Floating-Point Print (`VC`) | **Done** | `lib_fpprint_1103a.use` (pp. 97–100) | Decimal conversion & typewriter print (`TYPE E .` in `matinv.uni`) |
| `50077` | "Inner" List (`WI`) | **Done** | `lib_inner_list_1103a.use` (pp. 101–110) | Tape formatting & output (`LIST ... TAPE 4 .` in `matinv.uni`, `simplex.uni`) |
| `50100` | "Inner" Read (`RI`) | **Done** | `lib_inner_read_1103a.use` (pp. 111–126) | Automatic Data Read-In & `READ` (`matinv.uni`, `simplex.uni`) |
| `50112` | Integer Print (`CI`) | **Done** | `lib_intprint_1103a.use` (pp. 127–128) | Fixed-point decimal print (`TYPE K .`, `TYPE MR .` in `simplex.uni`) |

* **Key tape-layout note:** Per PX 1790, the Permanent ("Fixed") Library (`50002`–`50112`) resides on **Uniservo 1** (`u1_pass3a.tap` Op File I right after `seg2`, `u1_pass4.tap` routine bodies right after `proc_main`). **Uniservo 2** (`u2.tap`) carries the `WFUA05`-formatted catalog and user/variable library (`50200+`, pp. 49–64).

---

## 3. Optional Pass V — High-Speed Printer Listing (`PX 1790 Vol. III`)

* **Pass V (`list_pass5` / High-Speed Printer output):** Formats the compiled Object Program, symbol allocations, and segment map onto an output tape for off-line printing. Not required for Object Program execution (`obj_loader_1103a.use`), but completes the archival PX 1790 compiler suite.

---

## 4. Plan to Move Forward

### Phase A: Finish Remaining 4 Permanent Library I/O Routines (`PX 1790 Vol. I`, pp. 97–128)
1. Transcribe `50062` (`lib_fpprint_1103a.use`), `50077` (`lib_inner_list_1103a.use`), `50100` (`lib_inner_read_1103a.use`), and `50112` (`lib_intprint_1103a.use`) using `RE <body_reg>1000` (so `stpaulasm.c`'s `emit_off` keeps symbols 1000-relative while emitting after the 6-word prelude) and keeping inline `10 u v` relocation flag words.
2. Verify each routine's assembled `.tap` word count matches its prelude length (`204`, `206`, `557`, `77` octal), append them to `u1_pass4.tap` after `sqrt`, and verify Pass IV links them cleanly.
*(Note: Keep `u1_pass3a.tap`'s Op File I `PF0..PF35` intact — it already contains entries for all 10 routines `50002`–`50112`.)*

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
2. Compile all 4 passes (`uni2tap` → Pass I → Pass II → Pass III → Pass IV), load via relocated `obj_loader_1103a.use` (choose `LD` above the compiled segment end), execute on `atlas`, and verify the printed error `E < 0.01` on `tw` and inverse matrix $A^{-1} = \begin{pmatrix} 0.6 & -0.7 \\ -0.2 & 0.4 \end{pmatrix}$ on Servo 4.

### Phase D: Remaining Generators (`read_gen`, `compute_gen`, `exit_gen`, `print_gen`) & Pass V
1. Add `read_gen_1103a.use` to compile and execute `examples/unicode/simplex.uni` (Dantzig Simplex solver).
2. Add `compute_gen_1103a.use` and `exit_gen_1103a.use` to support user-defined sub-programs (`examples/unicode/fixsub.uni`).
3. Optionally transcribe `print_gen_1103a.use` and Pass V (High-Speed Printer Listing) from `PX 1790 Vol. III`.
