# UNIVAC Scientific 1103A System Software & Assembly Sources

This directory contains two historical collections of UNIVAC Scientific 1103A software:

1. **[1961 UNICODE Compiler & Runtime (`examples/use/`, `examples/unicode/`)](#part-1--1961-unicode-compiler--runtime)** — transcribed from Remington Rand Univac, *UNICODE Compiler Technical Manual, Volumes I–III* (`PX 1790`, April 1961), assembled natively with `stpaulasm`.
2. **[1957–1958 Lockheed Operational System (`examples/sys/`, `examples/uasm/`)](#part-2--19571958-lockheed-operational-system)** — preserved from Stephen Boyd's 2023 Windows release of the UNIVAC 1103A Emulator (v0.5), assembled with `u1103asm` / `c2t`.

---

## Part 1 — 1961 UNICODE Compiler & Runtime

All `.use` files assemble natively with `stpaulasm` (or convert to 80-column SLAP/USE via `tools/use2uasm.py`). All `.uni`, `.idx`, and `.dat` files convert to Excess-3 AWS `.tap` images via `uni2tap` (see `uni2tap(1)`).

### 1.1 Service, I/O, Librarian & Input Utilities (`examples/use/`)

| File | Description (`PX 1790`) |
| :--- | :--- |
| `tape_handler_1103a.use` | 1103A Tape Handler (Vol. I, pp. 396–405) |
| `comp_service_1103a.use` | Compilation Service Routines (Vol. I, pp. 18–32) |
| `obj_loader_1103a.use` | 1103A Object Program Loader (Vol. I, pp. 35–40) |
| `unicode_librarian_1103a.use` | UNICODE Librarian `WFUA05` (Vol. I, pp. 49–64) |
| `flex_to_xs3_1103a.use` | Flex-to-Excess-Three paper-tape converter `BS`, 1103A patch applied (Vol. I, pp. 10–17) |
| `card_to_unicode_1103a.use` | Card-to-Tape to UNICODE Excess-3 converter `DH` (Vol. I, pp. 166–168, 178–182) |
| `sentinel_blocks_1103a.use` | System Tape Sentinel Blocks (Vol. I, pp. 203–213) |
| `tape_merge_1103a.use` | Tape Merge & Correction Routine (Vol. I, pp. 217–287) |
| `line_num_1103a.use` | Tape Merge Line Number Processor `LN` (Vol. I, pp. 283–287) |
| `service_44600_1103a.use` | Reconstructed Console Service Routines `44600–45525` (Vol. I, pp. 123–127) |
| `sys_tape_1103a.use` | System Tape Package (Vol. I, pp. 123–139) |
| `rw_tape_1103a.use` | System Tape Read-Write Subpackage (Vol. I, pp. 140–150) |

See also [`docs/UNICODE_USER_SUBROUTINES.md`](../docs/UNICODE_USER_SUBROUTINES.md) for writing RECO-II user subroutines (`50200+`) and installing them onto `u2.tap` with `WFUA05`.

### 1.2 Compiler Phases (`examples/use/`)

- **Pass I — Translation:** `trans_setup_1103a.use`, `trans_subs_1103a.use`, `trans_conv_1103a.use`, `trans_errors_1103a.use`, `print_text_1103a.use`, `pass1_ln_1103a.use`, `dim1_trans_1103a.use`, `dim2_trans_1103a.use`, `compute_str_1103a.use`, `read_str_1103a.use`, `type_str_1103a.use`, `list_str_1103a.use`, `print_str_1103a.use`, `if_str_1103a.use`, `vary_str_1103a.use`, `resume_str_1103a.use`, `jump_str_1103a.use`, `stop_str_1103a.use`, `eot_str_1103a.use`, `exit_str_1103a.use`, `start_str_1103a.use`, `eq_trans_1103a.use`, `pseudo_op_1103a.use`.
- **Pass II — Generation:** `gen_setup_1103a.use`, `gen_subs_1103a.use`, and all 18 generators: `start_gen`, `jump_gen`, `if_gen`, `print_gen`, `compute_gen`, `vary_gen`, `resume_gen`, `exit_gen`, `type_gen`, `list_gen`, `read_gen`, `stop_gen`, `dim_gen`, `pseudo_op_gen`, `eot_gen`, `eq_gen1`, `eq_gen2`, `eq_gen3` (`*_1103a.use`).
- **Pass III — Segmentation, Allocation & Initialization:** `seg_setup_1103a.use`, `seg1_1103a.use`, `seg2_1103a.use`, `alloc_setup_1103a.use`, `alloc_1103a.use`, `init_setup_1103a.use`, `init_gen_1103a.use`, `init_sec1_1103a.use`, `init_sec2_1103a.use`, `obj_ctrl_1103a.use`.
- **Pass IV — Processing & Linking:** `proc_setup_1103a.use`, `proc_1103a.use`.
- **Pass V — Program Listing:** `list_setup_1103a.use`, `list_phase_1103a.use`.

### 1.3 Permanent ("Fixed") Library (`50002`–`50112`, `examples/use/`)

| ID | File | Routine |
| :--- | :--- | :--- |
| — | `lib_catalog_1103a.use`, `lib_opfile1_1103a.use` | Catalog `LC` and Op File I `PF` |
| `50002` | `lib_flexpt_1103a.use` | Flex-Print (`TP`/`PT`) |
| `50012` | `lib_genpow_1103a.use` | General Power (`PW`/`GP`) |
| `50022` | `lib_varexp_1103a.use` | Variable Exponent (`VP`/`VE`) |
| `50031` | `lib_ln_1103a.use` | Natural Logarithm (`LN`/`LG`) |
| `50041` | `lib_exp_1103a.use` | Exponential (`EX`/`XP`) |
| `50051` | `lib_sqrt_1103a.use` | Square Root (`SQ`/`SR`) |
| `50062` | `lib_fpprint_1103a.use` | Floating-Point Print (`VC`) |
| `50077` | `lib_inner_list_1103a.use` | "Inner" List (`WI`) |
| `50100` | `lib_inner_read_1103a.use` | "Inner" Read (`RI`) |
| `50112` | `lib_intprint_1103a.use` | Integer Print (`CI`) |

### 1.4 Sample Decks (`examples/unicode/`)

| File(s) | Description |
| :--- | :--- |
| `hello.uni` | Minimal arithmetic deck (`START`, `X=1.5`, `Y=X+2.0`, `END`) |
| `hello_hsp.uni` | Arithmetic deck with two `LIST` statements to `TAPE 4` for HSP output |
| `mathlib.uni` | Permanent Library math test (`SQRT`, `LN`, `EXP`, `POW`) |
| `matinv.uni` | Verbatim `PX 1790 Vol. I` (pp. 153–154) matrix inversion listing |
| `matinv_2x2.{uni,idx,dat}` | Runnable 2×2 matrix inversion + runtime Data Index & `DATA` decks |
| `matinv_10x10.{uni,idx,dat}` | Runnable 10×10 matrix inversion + runtime Data Index & 10×10 `DATA` decks |
| `fixsub.uni`, `fixsub_run.uni` | Floating-to-Fixed sub-program (`PX 1790 Vol. I`, p. 155) + runnable driver |
| `simplex.uni`, `simplex_run.{uni,idx,dat}` | Dantzig Simplex LP (`PX 1790 Vol. I`, pp. 156–158) + runnable Wyndor Glass LP decks |

### 1.5 Monolithic Master System Tape (`tools/build_u1_tap.py`)

`make test-unicode-monolithic` (`run_monolithic_test.py`) packs all 23 sections per `PX 1790 Vol. I, p. 124` (259 decimal / `403₈` blocks, 188,034 bytes):

- Includes `Sec 2` Merge with relocated Uniprint (`UP2653..FC2771`), `Sec 18` Initialization Generator with `IN..CF52` (`03526–04273`, assembled with `RE ID3460` / `IA ID46 IN`) and relocated Tape Handler (`TG4461`), and `Sec 21` with all `20₈` (16 decimal) Fixed Library blocks including `END OF ENTRY` (`TC0=02000` in `Sec 20`).
- `--cores {1,2,3}` (default `1`) patches absolute address `02555` (`SO` in `seg2_1103a.use`, Sec 13) to `10000`/`20000`/`30000` per `PX 1790 Vol. I, p. 199` (PDF p. 208). `run_monolithic_test.py` builds with `--cores 3` so variables and constants allocate downward from Bank 2 top (`27777`).
- Boots directly from `pak 77000` with `WFUA05`-formatted `u2.tap` and `uni2tap`-labeled `u3.tap`, swaps `u3`/`u4` to blank output tapes after `PUT 1500 FT. TAPES ON S. 3 AND 4.`, compiles all **7/7** runnable decks through Passes I–V (verified with `./tap2hsp`), and executes every compiled `obj_out.tap` live:
  - `hello.uni` (`X=1.5`, `Y=3.5` in Bank 2)
  - `hello_hsp.uni` (`END OF RUN`, Servo 4 HSP output via `./tap2hsp`)
  - `mathlib.uni` (`SQRT`/`LN`/`EXP`/`POW` in Bank 2)
  - `fixsub_run.uni` (`IA=4`, `IB=-4`, `IC=0` in Bank 2)
  - `matinv_2x2.uni` (stock `LD01500`, `mj 1 1`, Servo 2 `.idx` → `.dat` swap, `Init Sec 1 → 2`, `E = 5.79501736 e -14`, `END OF RUN`, `C = A⁻¹`, 1,512 B HSP)
  - `matinv_10x10.uni` (10×10 row-packed `.dat` under `--cores 3`, 100/100 `C = A⁻¹`, max error `3.67e-09`, 25,704 B HSP)
  - `simplex_run.uni` (stock `LD01500`, `Init Sec 1 → 2` → runtime `READ`/`LIST`, `Z=36`, `x1=2`, `x2=6`, 7/7 zero back-solution deviations, 28,728 B Servo 3 HSP)

### 1.6 Pre-Built Bootable System Images (`examples/sys/unicode/`)

To run the 1961 UNICODE compiler directly from the `./atlas` console without invoking Python harnesses, build the three pre-packaged images with:

```sh
make unicode-sys
```

This writes three files under `examples/sys/unicode/` (leaving the 1957–1958 Lockheed images in `examples/sys/` untouched):

| File | Size | Description |
| :--- | ---: | :--- |
| `examples/sys/unicode/md` | 131,072 B | Drum image with `comp_service_1103a.use` (`77000–77213`) **and** `obj_loader_1103a.use` (`PR` `77250`, `DA` `77300–77433`) pre-loaded side by side |
| `examples/sys/unicode/unicode_sys.tap` | 188,034 B | Monolithic 23-section 3-core Master System Tape (`--cores 3`), including the Permanent Library (`50002`–`50112`) |
| `examples/sys/unicode/unicode_lib.tap` | 5,082 B | Minimal empty `WFUA05` user library tape for Uniservo 2 (prevents Pass I startup faults; extend later with `WFUA05` for `50200+` user routines) |

### 1.7 Tutorial: Compile & Run `hello_hsp.uni` from the Atlas Console

Working from a clean scratch directory (assuming `atlas-1103a` is at `$REPO`):

**1. Copy the drum image and create blank scratch/output tapes:**

```sh
mkdir /tmp/uni-demo && cd /tmp/uni-demo
cp "$REPO/examples/sys/unicode/md" .
touch u4.tap u5.tap obj_out.tap list_out.tap hsp_out.tap
```

**2. Convert the UNICODE source deck to a labeled problem tape with `uni2tap`:**

```sh
"$REPO/uni2tap" "$REPO/examples/unicode/hello_hsp.uni" u3.tap
```

**3. Boot the UNICODE system tape on `./atlas` and compile:**

```text
$ "$REPO/atlas" -n
1103A> mt 1 /path/to/atlas-1103a/examples/sys/unicode/unicode_sys.tap
1103A> mt 2 /path/to/atlas-1103a/examples/sys/unicode/unicode_lib.tap
1103A> mt 3 u3
1103A> mt 4 u4
1103A> mt 5 u5
1103A> pak 77000
1103A> start
```

Tape Merge copies your program from Servo 3 to Servo 5 and halts with:

```text
      PROGRAM NOW ON TAPE 5.
      PUT 1500 FT. TAPES ON S. 3 AND 4.
```

Swap Servo 3 and Servo 4 to blank output tapes, then issue `start` at each `MSjv` console stop (Passes I → V, including the optional pauses after Pass II and Pass IV) until `COMPILATION COMPLETED.` prints on the typewriter (`tw`):

```text
1103A> ut 3
1103A> mt 3 obj_out
1103A> ut 4
1103A> mt 4 list_out
1103A> start
... # repeat `start` at each stop until "COMPILATION COMPLETED."
```

**4. Boot and execute the compiled object tape (`obj_out.tap`):**

Still at the `./atlas` prompt (or in a fresh `./atlas -n` session with the same `md`), mount `obj_out.tap` on Servo 1 and a blank HSP output tape on Servo 4, then jump to the resident Object Program Loader at `77300`:

```text
1103A> ut 1
1103A> ut 3
1103A> ut 4
1103A> mt 1 obj_out
1103A> mt 4 hsp_out
1103A> pak 77300
1103A> start
```

`obj_loader_1103a.use` loads the Tape Handler and compiled program directly from `obj_out.tap` and runs to:

```text
END OF RUN
TO REWIND I/O TAPES SET SERVO NO IN A HIT START
```

Exit the emulator with `quit`.

**5. Dump the High-Speed Printer output tapes to the terminal with `tap2hsp`:**

```sh
"$REPO/tap2hsp" -o - hsp_out.tap
```

```text
                                                  THE VALUE OF X IS
                                                           X

          1.5

<FF>
                                                  THE VALUE OF Y IS
                                                           Y

          3.5
```

To inspect the Pass V compiler listing tape as well:

```sh
"$REPO/tap2hsp" -o - list_out.tap | head -n 25
```

*(Note: use `-n` on `./atlas` if you want to keep the clean `md` image unmodified on exit. For decks that use `DATA` / index cards such as `matinv_2x2.uni`, convert `.idx` and `.dat` with `uni2tap` and mount them on Servo 2 when prompted.)*

### 1.8 5-Servo Compiler Tape Assignments (`MJ1 = 0`)

| Pass | Servo 1 | Servo 2 | Servo 3 | Servo 4 | Servo 5 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Pass I (Translation) | System | Library | String-Out | (scratch) | Problem Tape (in) |
| Pass II (Generation) | System | Library | String-Out | Gen. Rtns | Op File I (out) |
| Pass III (Allocation) | System | Library | Op File II | Gen. Rtns | Op File I (in) |
| Pass IV (Processing) | System | Library | Op File II | Gen. Rtns | Object Prog (out) |
| Pass V (Listing) | System | HSP Listing | (scratch) | (scratch) | Object Prog (in) |

Between Pass I and Pass II (in the per-pass harnesses), swap Servo 5 from the Problem Tape to a blank scratch tape (`u5_work`) and mount a blank tape on Servo 4 (`u4`). Passes II–IV chain automatically via `ZA10` (`77010`).

**7-Servo Mode (`MJ1 = 1`):** Setting Selective Jump switch 1 (`mj 1 1`) before `pak 77000` is also supported and verified end-to-end with the monolithic system tape. Tape Merge copies the Problem Tape from Servo 3 to Servo 5, skips the `PUT 1500 FT. TAPES ON S. 3 AND 4.` halt, leaves Servo 3 untouched (Servo 4 unused), writes the compiled Object Program to **Servo 6**, and writes the Pass V listing to **Servo 7**. Verified on `hello_hsp.uni` (compile → boot `u6.tap` via `pak 77300` → `END OF RUN` → `tap2hsp -o -` on both runtime `hsp_out.tap` and `u7.tap`).

### 1.9 Pass V, Off-Line HSP Output (`tap2hsp`) & `U-1451` vs `PX 1790`

On the 1103A, bulk output was written to magnetic tape as 120-word Excess-3 blocks (6 × 120-char blockettes, `37` fast-feed, `37 60` printer stop) for off-line printing. Decode both Pass V listing tapes and runtime `LIST` tapes (`50077`) with `./tap2hsp` (see `tap2hsp(1)`).

In the 1957 preliminary manual (`U-1451`, pp. iii, 15–17), off-line HSP output used `WRITE` before `TAPE n`. By the 1961 `PX 1790` production compiler, this became `LIST` with titles/headings following `TAPE n`.

### 1.10 Key Memory Map Notes, Errata & Documented Deviations

- **Two `LN` listings:** Tape Merge `LN` (`line_num_1103a.use`, `LN2340..CD2575`) routes alarms to `SV`, whereas Pass I `LN` (`pass1_ln_1103a.use`, core `DR757–01000`, `LN2037–02051`, `MR2052–02145`, `RC2221–02236`, `UC3033–03057`, `WS3203–03206`; drum `PA50752–51006`, `CD51007–51064`) avoids `OT`/`RA` at `02146–02171` and routes alarms to `PA`/`WA`.
- **Pass I `trans_setup_1103a.use` `+6` shift:** On the 1103A, `ZZ` is `46₈` words (`07230–07275`, 6 longer than 1105), so `CE7276`, `ZY7337`, `ZC7403`, and `ZZ41` (`EJ CE7 ZZ43`, Vol. I p. 351) are shifted by `+6`.
- **Shared subroutine `RE` tables:** The 15 statement translators use the canonical Vol. I pp. 318–319 core addresses (`SY02466`, `TS02762`, `TF02702`, `WB00563`, `VD03116`, `EW01010`, `RH02265`, `RD02237`).
- **Equation Translator (`eq_trans_1103a.use`):** Restored `PC10` (`QT 30000 A`) and bit 17 (`040000`, `"="`) in `PD3–PD12`.
- **`if_gen_1103a.use` (`KK0–KK10`, Vol. II pp. 1039–1040):** Replaced the non-functional `RP 30005 KK43; TJ KK4 KK44` dispatcher with an equivalent 9-word `EJ` relation dispatcher (same word count and labels).
- **`lib_inner_read_1103a.use` (`50100` `RI`):** Removed spurious `RE TN71003` and changed the 6 tape-number operands (`BM3`, `PS13`, `PS36`, `PS51`, `MF0`, `EP13`) from `TN` to `NT` (`RE NT1551`) per Vol. I pp. 68–69 so `RI` does not clobber `WI` (`50077`)'s global `TN`.
- **Other transcription fixes verified against `PX 1790` scans:** `start_gen_1103a.use` (`PT13`) & `gen_subs_1103a.use` (`CG102`: `RJ OP OP2`; `RG30`: `LQ OP1 Q25`; `CH10–CH15` swapped `u`/`v`), `eq_gen3_1103a.use` (`BG12`: `TV GC20 SI1`), `stop_gen_1103a.use` (`IA PG`/`RL`/`CN` bases and `IA PG40/PG100/CN40/CN100`), `trans_subs_1103a.use` (`TS5`: `TP TS4 Q`), `seg1_1103a.use` (`ED0`: `TP CC15 Q`), `seg2_1103a.use` (`HH26`: `SP TE26 17`), `if_str_1103a.use` (`IH32`: `SP VN105 17`), `tape_merge_1103a.use` (`RQ0`: `MJ 0 RQ2`), and `print_text_1103a.use` (`UP20`: `RP 4 US`).
- **Per-pass test targets:** `test-unicode-pass1` (`run_pass1_test.py`), `test-unicode-pass2` (`run_pass2_test.py`), `test-unicode-pass34` (`run_pass34_test.py`), `test-unicode-mathlib` (`run_mathlib_test.py`), `test-unicode-matinv` (`run_matinv_test.py`), `test-unicode-fixsub` (`run_fixsub_test.py`), `test-unicode-simplex` (`run_simplex_test.py`), `test-unicode-pass5` (`run_pass5_test.py`), `test-unicode-monolithic` (`run_monolithic_test.py`), and `test-unicode-librarian` (`run_librarian_test.py`).

---

## Part 2 — 1957–1958 Lockheed Operational System

These files originate from Stephen Boyd's 2023 Windows release of the UNIVAC 1103A Emulator (v0.5), preserved from 1950s Remington Rand / ERA / Lockheed 1103A system software listings.

### 2.1 Operational System & Math Library (`examples/uasm/`, `examples/sys/`)

| File | Description |
| :--- | :--- |
| `examples/uasm/ops.uasm` | Operations Package & multi-unit bootstrap |
| `examples/uasm/psl.uasm` | Prepare System Library (PSL) tape builder |
| `examples/uasm/slap.uasm` | SLAP two-pass symbolic assembler |
| `examples/uasm/read_slap.uasm` | SLAP octal-to-binary tape loader |
| `examples/uasm/odump.uasm` | Octal drum/core dump utility |
| `examples/uasm/twtest.uasm` | Flexowriter typewriter test |
| `examples/uasm/sqroot.uasm` | Floating-point square root (Lockheed `1103AF-SUBR-00003S`) |
| `examples/uasm/sincos.uasm` | Floating-point sine/cosine (Lockheed `1103AF-SUBR-00002S`) |
| `examples/uasm/exp.uasm` | Floating-point exponential (Lockheed `1103AF-SUBR-00004S`) |
| `examples/uasm/lnx.uasm` | Floating-point natural log (Lockheed `1103AF-SUBR-00005S`) |
| `examples/uasm/arctan.uasm` | Floating-point arctangent (Lockheed `1103AF-SUBR-00006S`) |
| `examples/uasm/arcsin_arcos.uasm` | Floating-point arcsin/arccos + `SSQRT` (Lockheed `00007S`/`00008S`/`00011S`) |
| `examples/uasm/cmplx.uasm` | Interpretive complex FPU package (Lockheed `1103AF-SUBR-00024P`) |
| `examples/uasm/dupe.uasm` | Magnetic tape duplicate + backward-read compare utility (Lockheed 1957) |
| `examples/uasm/sl.uasm` | Prepare Service Library (SL) tape builder (Lockheed 1957) |
| `examples/sys/md` | Drum 4 multi-unit Uniservo bootstrap image |
| `examples/sys/lib.aws` | Pre-built system library tape (`BOSS` / `SLAP`) |

### 2.2 Booting `lib.aws` on Atlas

From a clean working directory containing a copy of `examples/sys/md`:

```text
$ cp /path/to/atlas-1103a/examples/sys/md .
$ /path/to/atlas-1103a/atlas
1103A> mt 1 /path/to/atlas-1103a/examples/sys/lib.aws
1103A> pak 40000
1103A> start
MSjv: manually selective stop j = 0
1103A> quit
```

This loads the system library blocks onto Drum 4 and Drum 5 (`40000–57777`) and sets the monitor entry jump at `40001` to `00047`.

### 2.3 Lockheed 1103AF Floating-Point Square Root (`sqroot.uasm`)

Transcribed from the 1957 Lockheed Missile Systems Division 1103AF Operational System Listing (`1103AF-SUBR-00003S`). Evaluates `sqrt(2.0)` (`201552023631` octal at `40011`) and `sqrt(9.0)` (`202600000000` octal at `40012`).
