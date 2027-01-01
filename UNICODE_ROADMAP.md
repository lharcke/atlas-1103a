# 1961 UNICODE Compiler (`PX 1790`) — Remaining Modules & Roadmap

**Current Baseline (`add0e26` / `main`):**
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

## 1. Pass II Code Generators (`PX 1790 Vol. II–III`)

**All 18 of 18 Pass II generators are complete** (`add0e26`, verified with `./stpaulasm` for exact octal drum word counts and staged onto `u1_pass2.tap` at `50212`–`64731`):

| Generator Module | UNICODE Statement | Drum Addr / Size | Status | Needed By |
| :--- | :--- | :--- | :--- | :--- |
| `start_gen_1103a.use` | `START` | `CJ50212` / `DR 30` | **Done** | All decks |
| `jump_gen_1103a.use` | `JUMP` unconditional transfer | `EA50242` / `DM 33` | **Done** | `matinv.uni`, `fixsub.uni`, `simplex.uni` |
| `if_gen_1103a.use` | `IF` conditional jump | `EB50275` / `DK 763` | **Done** | `matinv.uni`, `fixsub.uni`, `simplex.uni` |
| `print_gen_1103a.use` | `PRINT` high-speed printer output | `EC51260` / `DO 107` | **Done** | General UNICODE programs |
| `compute_gen_1103a.use` | `COMPUTE` sub-program call | `ED51367` / `DY 551` | **Done** | `fixsub.uni` |
| `vary_gen_1103a.use` | `VARY` loop control | `EF52140` / `DU 766` | **Done** | `matinv.uni`, `fixsub.uni`, `simplex.uni` |
| `resume_gen_1103a.use` | `RESUME` loop continuation | `EY53126` / `DQ 174` | **Done** | `matinv.uni`, `simplex.uni` |
| `exit_gen_1103a.use` | `EXIT` sub-program return | `EH53322` / `DW 34` | **Done** | `fixsub.uni` |
| `type_gen_1103a.use` | `TYPE` online Flexowriter output | `EI53356` / `DT 560` | **Done** | `matinv.uni`, `simplex.uni` |
| `list_gen_1103a.use` | `LIST` magnetic tape output | `EJ54136` / `DN 461` | **Done** | `matinv.uni`, `simplex.uni` |
| `read_gen_1103a.use` | `READ` data tape input | `EK54617` / `DP 430` | **Done** | `simplex.uni` |
| `stop_gen_1103a.use` | `STOP` | `EL55247` / `DS 425` | **Done** | All decks |
| `dim_gen_1103a.use` | `DIMENSION` | `EM55674` / `DZ 53` | **Done** | General UNICODE programs |
| `pseudo_op_gen_1103a.use` | Pseudo-op heading | `EN55747` / `DX 24` | **Done** | `fixsub.uni` |
| `eot_gen_1103a.use` | `END` / end-of-tape | `EO55773` / `DV 502` | **Done** | All decks |
| `eq_gen1_1103a.use` | Equation Generator No. 1 | `ET56475` / `DH 612` | **Done** | All decks |
| `eq_gen2_1103a.use` | Equation Generator No. 2 | `EU57307` / `DI 2604` | **Done** | All decks |
| `eq_gen3_1103a.use` | Equation Generator No. 3 | `EV62113` / `DJ 2615` | **Done** | All decks |

*(All 18 are already registered in `gen_setup_1103a.use` and staged in `run_pass2_test.py`, `run_pass34_test.py`, and `run_mathlib_test.py`.)*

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

## 3. Pass V — High-Speed Printer Listing (`PX 1790 Vol. III`) — **TRANSCRIBED**

* **Pass V (`list_setup_1103a.use`, `list_phase_1103a.use`):** Transcribed from `PX 1790 Vol. III` (setup block PDF pp. 573–574, manual pp. 1759–1760; Groups I–IV PDF pp. 610–664, manual pp. 1796–1850). Assembles cleanly with `./stpaulasm` (zero errors/warnings, exact `RE`/`CA` region matches: setup `07230..07314` = `65₈` words; phase `00653..01247`, `01252..02306`, `02311..03014` = `2136₈` / 1,118 words).
* **Off-line HSP Simulator (`tap2hsp.c`, `tap2hsp.1`):** Decodes AWS-format `.tap`/`.aws` 120-word Excess-3 blocks (6 × 120-char blockettes) to plain ASCII with LF line endings, handling HSP fast-feed (`37`, `\f`) and printer stop (`37 60`, `HSPK6`/`XT37`). Verified against both `matinv_2x2.uni` and `hello_hsp.uni`.
* **Pass V (`run_pass5_test.py` / `make test-unicode-pass5`):** Verified end-to-end Pass I–V compilation → `u1_pass5.tap` → `u4_list.tap` → `./tap2hsp` on both `hello.uni` (7,560 bytes) and `matinv_2x2.uni` (96,012 bytes, 803 lines, 14 pages, `END OF LISTING` + printer stop) with zero source changes needed in `list_setup_1103a.use`, `list_phase_1103a.use`, or `tap2hsp.c`.
* **Next:** Wire Pass V cleanly into Phase E's monolithic system tape (no `u5_p5.tap` stitching needed once Pass I/II share one Uniservo 5 Corrected Problem Tape).

---

## 4. Plan to Move Forward

### Phase A: Remaining 4 Permanent Library I/O Routines — **DONE (`2ef1427`)**
* All 10/10 Permanent Library routines (`50002`–`50112`, including `50062` `VC`, `50077` `WI`, `50100` `RI`, `50112` `CI`) are transcribed, assembled, and packaged onto `u1_pass4.tap`.

### Phase B: Pass II Generators — **DONE (`add0e26`)**
* All 18/18 Pass II generators (including all 6 needed for `matinv.uni`: `vary_gen`, `if_gen`, `jump_gen`, `resume_gen`, `type_gen`, `list_gen`) are transcribed, verified with `./stpaulasm` (exact octal drum word-count matches), and staged onto `u1_pass2.tap`. `run_pass2_test.py`, `run_pass34_test.py`, and `run_mathlib_test.py` all pass.

### Phase C: End-to-End 2x2 Matrix Inversion (`matinv_2x2.uni`) — **DONE**
* `run_matinv_test.py` (`make test-unicode-matinv`) compiles `examples/unicode/matinv_2x2.uni` cleanly through Pass I → II → IIIa → IIIb → IV (segment `01175..03406`, `2212` octal words + Tape Handler at `00210`), loads via relocated `obj_loader_1103a.use` (`LD04000`/`LE04064`/`LT04124`), executes on `./atlas` with $A = \begin{pmatrix} 4 & 7 \\ 2 & 6 \end{pmatrix}$, and verifies:
  * Typewriter output: `E = 0` and `END OF RUN`
  * Inverse $C = A^{-1}$ at `03413–03416`: `0.599999949` (`err=5.07e-8`), `-0.699999928` (`err=7.15e-8`), `-0.199999982` (`err=1.75e-8`), `0.399999976` (`err=2.38e-8`)
  * Servo 4 (`data4.tap`): formatted `LIST` output for `A(I,J)` (756 bytes)
* Bugs fixed during Phase C: `trans_setup_1103a.use` (`ZZ41` `EJ CE7 ZZ35` → `ZZ43`), `uni2tap.c` (`>` → `016`), `gen_subs_1103a.use` (`CH10..CH15` swapped `u`/`v` halves, `RG30` `LQ OP1 25` → `LQ OP1 Q25`), `stop_gen_1103a.use` (4 `IA SG...` → `IA PG40`/`PG100`/`CN40`/`CN100`), `if_gen_1103a.use` (`KK0..KK10` direct `EJ` relation dispatch).

### Phase D: Sample Decks (`simplex.uni`, `fixsub.uni`, `hello_hsp.uni`) & Pass V Integration — **DONE**
* `read_gen`, `compute_gen`, `exit_gen`, and `print_gen` are already transcribed and staged (`add0e26`).
* Pass V source (`list_setup_1103a.use`, `list_phase_1103a.use`) and `tap2hsp` (`tap2hsp.c`, `tap2hsp.1`) are complete.
* Added `examples/unicode/hello_hsp.uni` (two separate `LIST` statements to `TAPE 4`) and fixed `tape.c` so `tape_ef()` saves `prev_unit` before switching `tape_unit_idx` and flushes pending blockette writes to the correct unit (`obj.tap` no longer corrupted; both `hello_hsp.uni` and `matinv_2x2.uni` now write 1,512 bytes / 2 complete blocks to `data4.tap`).
1. ~~Compile and execute `examples/unicode/simplex.uni` (Dantzig Simplex solver).~~ **DONE (`run_simplex_test.py` / `make test-unicode-simplex`, runnable deck `examples/unicode/simplex_run.uni`; removed spurious `RE TN71003` and switched `BM3/PS13/PS36/PS51/MF0/EP13` to `NT` (`RE NT1551`) in `lib_inner_read_1103a.use` per PX 1790 Vol. I pp. 68–69)**
2. ~~Compile and execute `examples/unicode/fixsub.uni` (user-defined sub-program).~~ **DONE (`run_fixsub_test.py` / `make test-unicode-fixsub`, wrapping `FIX` in `examples/unicode/fixsub_run.uni`)**
3. ~~Package Pass V onto `u1_pass5.tap` and verify end-to-end Pass I–V → `tap2hsp` listing output using the per-pass harness.~~ **DONE (`run_pass5_test.py` / `make test-unicode-pass5`)**

### Phase E: Pass III Initialization Generator & Monolithic System Tape (`u1.tap`) — **PLANNED**
1. **Task 1 — Pass III Initialization Generator (`PX 1790 Vol. III`, PDF pp. 421–481):** Must be transcribed and verified before attempting the monolithic System Tape so multi-segment programs and automatic data read-in run without Python-side loader/tape-handler workarounds.
   * Initialization Generation Setup (`ZI`/`ZW`, PDF pp. 423–425)
   * Initialization Generation (`GI`/`IG`, PDF pp. 436–440)
   * Section 1 of Initialization (`IA`/`IN`, PDF pp. 453–468) — automatic data read-in & data-tape index checking (`INDEX O.K.`)
   * Section 2 of Initialization (`ID`/`DD`, PDF pp. 470–472) — automatic data read-in
   * Object Program Control (`ON`/`CT`/`MT`, PDF pp. 478–481) — segment switching and Move Tape routine
2. **Task 2 — Monolithic UNICODE System Tape (`u1.tap`):**
   * Combine all compiler phases (sentinel blocks `ZZ`, Pass I, Pass II generators, Pass IIIa + Permanent Library Op File I, Pass IIIb, Pass III Initialization Generator, Pass IV + Permanent Library bodies, and Pass V) into a single Uniservo 1 System Tape image matching the PX 1790 Vol. I System Tape Package layout (pp. 132–158).
   * Remove per-pass `u1_pass*` tape swaps and Python-side `pass1_md` / `pass2_md` drum preloads so `./atlas` boots directly from `pak 77000; start` and runs end-to-end with only authentic 1103A console `MS` pauses.
   * *(Optional / separate: Unicode Librarian `WFUA05`, `PX 1790 Vol. I`, PDF pp. 58–73, for managing `50200+` user subroutines on Uniservo 2 `u2.tap`.)*
3. **Task 3 — Enable All 3 Core Memory Banks (`PX 1790 Vol. I`, PDF p. 208):**
   * Atlas already emulates all 3 × 4,096-word core banks (`00000–27777`, `MAX_CORE = 3*4096`), but stock UNICODE hardcodes a 1-bank (`07777`) limit in its Allocator constants (`alloc_setup_1103a.use`, `alloc_1103a.use`).
   * Patch the Master Tape constants per `PX 1790 Vol. I`, PDF p. 208 (*"e. Use of Second and Third Memory Cores in Object Program"*) so Object Programs can utilize banks 1 and 2 (`10000–17777` and `20000–27777`).
