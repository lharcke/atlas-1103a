# FORTRAN II Front End for UNICODE Backend (`1103A`) — Roadmap

**Goal:** Build a 1958 IBM 704 **FORTRAN II** front end in St. Paul RECO-II assembly (`./stpaulasm`) that emits **UNICODE String-Out IR** on Uniservo 3, reusing the real 1961 **UNICODE (`PX 1790`) Passes II–V** backend to generate, segment, allocate, link, and list native UNIVAC 1103A/1103AF machine code.

**Status:** Planned (concept & feasibility validated against `PX 1790` Vol. I–III, `examples/use/*.use`, IBM *Systems Manual for 704 and 709 Fortran* (1960), Sheridan CACM Feb. 1959, and Smithsonian 704 FORTRAN II listing `FORTRAN_II_docs/slices/fort2.sap`).

**Effort Estimate (RECO-II, anchored to UNICODE Pass I = 15,610 lines):**
* **Subset FORTRAN II (Phases 0–3):** ~8,000–12,000 lines (reusing ~2,500–3,000 lines of Pass I shared infrastructure).
* **Full FORTRAN II (Phases 0–5):** ~14,000–20,000 lines, plus ~1,000–2,000 lines for the `50200+` user library `FORMAT` runtime interpreter.

**Hardware Note:** Atlas already emulates **3 × 4,096-word core banks** (`00000–27777`, `MAX_CORE = 3*4096`), **16,384 words of directly addressable drum** (`40000–77777`), **10 Uniservos** (fixed 120-word, variable-block, and continuous modes), and the **1103AF FPU** — exceeding a minimum 4K/8K IBM 704.

---

## Phase 0: Prerequisites & IR Contract

* **0.1 UNICODE Phase E prerequisites:** Complete `UNICODE_ROADMAP.md` Phase E before starting compiler integration:
  * Task 1: Pass III Initialization Generator (`PX 1790 Vol. III`, PDF pp. 421–481).
  * Task 2: Monolithic Uniservo 1 System Tape (`u1.tap`).
  * Task 3: Patch Master Tape constants to enable all 3 core banks (`00000–27777`, `PX 1790 Vol. I`, PDF p. 208).
* **0.2 Document String-Out IR contract & Section 1 Token Mapping Matrix:**
  * Record exact Uniservo 3 (`BK`) statement formats, table layouts (`CB` Combination List, `CL` Constant List, `DL` Dimension List, `IZ` Reference Line Number List), and call-word prefixes (`2xxxx`–`7xxxx`).
  * Specify the explicit translation table from FORTRAN II Section 1 / 1-Prime internal structures to UNICODE String-Out:
    * `SCRIPL` (post-`MC0000` triples) $
ightarrow$ `eq_gen1/2/3` (`FA`/`FS`/`FM`/`FD`, `POW`, and Permanent Library `50012`–`50051`).
    * `FIXCON` / `FLOCON` (`ROYCNV`) $
ightarrow$ `CL` Constant List entries (36-bit 1's-complement integers & 1103AF packed floats).
    * `DIM1`–`3` / `SIZ` $
ightarrow$ `DL` Dimension List + `dim_gen` records (handling 1-based FORTRAN indexing).
    * `TEIFNO` (`EFN -> IFN`), `TIFGO`, `TRAD` $
ightarrow$ `IZ` Reference Line Number List + `jump_gen` / `if_gen` targets.
    * `TDO` (`N1, N2, N3` bounds & variable-bound flags) $
ightarrow$ `vary_gen` + `resume_gen` descriptors.
    * `SUBDEF` / `CLOSUB` $
ightarrow$ `PSEUDO-OP` / `COMPUTE` / `EXIT` records.
  * Build a host-side **Python `u3.tap` String-Out detokenizer/dumper** (`tools/dump_stringout.py`) to pretty-print golden `u3.tap` blocks from native UNICODE Pass I (`hello.uni`, `matinv_2x2.uni`, `simplex_run.uni`) for bit-exact IR diffing against FORTRAN II Pass I output.
  * Note: Pass II `CG` (`gen_subs_1103a.use`, `IA CG`) dispatches on a short linear table of 6-char Excess-3 keywords (`RP 20015 CG21`, 13 entries), leaving plenty of room if a new generator overlay is ever needed.
  * Note: Pass III Allocator tape-length limit `TL` (`02243`, default `04704₈` = 2,500 blocks / 300,000 words) can be raised up to `077777₈` (32,767 blocks) if needed.
* **0.3 Sliced Reference Baseline (`fort2_sliced/` & Indexed Manuals):**
  * Use the pre-sliced 7,401-line front-end extraction from `fort2.sap` (dropping Sections 2–6 704 index-register allocation and BSS assembly):
    * `01_sec1_core.sap` (**6,030 lines**, `4F10000`–`4F15970`): Section 1 Common (`F014`), State A (`F019` statement assembly, classification, non-arithmetic & I/O parsers), State B (`F018` arithmetic scan, `ROYCNV`, Sheridan Level Analysis `LA0000` -> `LAMBDA`), State C (`F017` `LAMBDA -> SCRIPL` condensation & CSE `CS0000`/`CCS000`), and State D (`F016` `MC0000` mode check).
    * `03_sec1_prime.sap` (**1,371 lines**, `F1P00010`–`F1P13700`): Section 1-Prime (`F021`, `F022`, `F024`) `EFN -> IFN` resolution (`TEIFNO`), `DIM1`–`3 -> SIZ`, and `EQUIT` equivalence-class canonicalization (`CLEQ`).
    * `02_sec1_diag.sap` (780 lines) & `04_sec1_double_prime.sap` (710 lines): Optional references for error codes and static flow diagnostics.
  * Keep large reference PDFs (`704-FO-02`, `PX 1790`) indexed via `.summary.txt` files and inspect only 1–5 page slices via `pdftotext` / `pdftoppm` on demand.

## Phase 1: Front-End Infrastructure & Source Reader

* **1.1 Reuse/adapt Pass I shared modules:** `tape_handler_1103a.use`, `trans_conv_1103a.use`, `pass1_ln_1103a.use`, `print_text_1103a.use`, and diagnostic/error framework.
* **1.2 72-column fixed-format card scanner (cf. `CA000` / `CD000` / `CB000` in `01_sec1_core.sap`):**
  * Col `1 = C`: comment card (ignored); Col `1 = B`: *(optional)* 36-bit bitwise Boolean formula flag (Sheridan Appendix A2).
  * Cols `1–5`: numeric external statement label (`EFN` → internal formula number `IFN` via `TEIFNO`).
  * Col `6`: continuation indicator (non-blank/non-zero, assembled into statement buffer `F`).
  * Cols `7–72`: statement body (blank-insensitive tokenization; classify arithmetic vs. keyword via top-level `=` scan `CB000`).
  * **6-character identifier limit:** fits cleanly in a single 36-bit 6-bit Excess-3 word (matching IBM 704 BCD).
* **1.3 Symbol table (`CB`) & implicit typing (cf. `TESTFX`):**
  * **`I, J, K, L, M, N`** → fixed-point integer (`64xxx` / `76xxx`). *(Note: `N` is float in UNICODE, integer in FORTRAN II.)*
  * **`A–H, O–Z`** → single-precision floating-point (`65xxx` / `77xxx`).
  * Single-precision only (matching both 1958 FORTRAN II and the 1103AF FPU; `DOUBLE PRECISION` arrived in FORTRAN IV).

---

## Phase 2: Minimal Subset FORTRAN II *(First End-to-End Compile)*

* **2.1 Core declarative & control statements:**
  * `DIMENSION` (`C1200`, 1D/2D/3D arrays → `DL` + `dim_gen`).
  * `GO TO n` (`C0200`) → `jump_gen`.
  * `IF (e) n1, n2, n3` (`C0300`): normalize `e` through the arithmetic triple pipeline, evaluate to temporary, emit two `if_gen` comparisons (`< 0`, `= 0`) plus fallback `jump_gen` for `> 0`.
  * `DO n i = m1, m2 [, m3]` (`C0100`) → `vary_gen` + `resume_gen`. Preserve FORTRAN II **bottom-tested semantics** (always executes at least once) and reject forbidden terminal statements (`GO TO`, `IF`, non-executables).
  * `CONTINUE` (`C1600`), `STOP [octal]` (`C1300`), `PAUSE [octal]` (`C0900`, loading optional octal display code into `Q` before halting), `END` (`C3400`).
* **2.2 Arithmetic assignments & Sheridan IR cut point (`State B -> State C CCS240 -> State D MC0000`):**
  * Port **Sheridan (1959) Sections 4–7**: constant/subscript reduction (`ROYCNV`, `SS000`), operator-precedence stratification (`LA0000` -> `LAMBDA`), length-1 segment telescoping & sorting (`R00000`–`AS3600` -> `SCRIPL`), common subexpression elimination (`CS0000`–`CCS240`), and mixed-mode verification (`MC0000`).
  * **Intercept immediately after `MC0000`:** Discard State C's 704 `AC`/`MQ` register-linkage pass (`PM0000`–`PC0200`, Sheridan Sec. 8) and State D's 704 CIT emitter (`CP0000`+, Sheridan Sec. 9–11). Walk `SCRIPL` segments directly to emit UNICODE String-Out records compatible with `eq_gen1/2/3` (`FA`/`FS`/`FM`/`FD`, `POW`, and Permanent Library math routines `50012`–`50051`).
* **2.3 Simple unformatted I/O:** Lower basic `READ` / `PRINT` statements to existing Permanent Library routines (`50062` `FPPRINT`, `50077` `INNER_LIST`, `50100` `INNER_READ`, `50112` `INTPRINT`).
* **2.4 Milestone verification:** Compile and execute a small `.for` program end-to-end through **untouched** UNICODE Passes II–V.

---

## Phase 3: Extended Control Flow, Functions & Console Hooks

* **3.1 Computed & assigned `GO TO` (`C0200`, `C1000`):**
  * Computed `GO TO (n1, ..., nk), i` lowered to a chain of `if_gen` + `jump_gen` records.
  * `ASSIGN n TO k` and `GO TO k, (n1, ..., nk)` lowered similarly using a dedicated label-index value in `k`.
* **3.2 Statement functions (`FS010`–`FS050`):** Lower directly to UNICODE's existing `61xxx` / `66xxx` **Function** mechanism (`PX 1790 Vol. I`, PDF pp. 201–202).
* **3.3 Subprograms & RECO-II interop (`C3000`, `C3200`, `C3300`):**
  * `SUBROUTINE`, `FUNCTION`, `CALL` (reusing the `SCRIPL` argument pipeline as in `C3300`), and `RETURN` lowered to UNICODE `PSEUDO-OP` / `COMPUTE` / `EXIT`.
  * Document the `RJ`-based calling convention so FORTRAN II `CALL` can invoke custom `50200+` RECO-II routines (with `01000`-relative bodies and `10 u v` relocation flag words).
* **3.4 IBM 704 console hooks (`C0400`, `C0500`, `C1100`):**
  * `IF (SENSE SWITCH i) n1, n2`: map to 1103A `MJ1`, `MJ2`, and `MJ3` — all three are free at Object Program runtime (`MJ1`–`MJ3` are only used at compile/utility time; `PS35: MJ 2 PS33` in `50100` `INNER_READ` has `j = 0`, `u = 2`, an unconditional jump whose `u` field is incremented by `PS21: RA CC1 PS35`, not a switch test).
  * `SENSE LIGHT i` / `IF (SENSE LIGHT i) n1, n2`: simulate with a 4-bit software flag word in memory (no dedicated console Sense Lights on the 1103A).
  * **Documented exclusions (`C0600`–`C0800`):** `IF ACCUMULATOR OVERFLOW`, `IF QUOTIENT OVERFLOW`, and `IF DIVIDE CHECK` — overflow/divide errors are hard `A`-fault stops on the 1103A rather than testable hardware latches.

---

## Phase 4: `FORMAT`, Hollerith & Tape I/O

* **4.1 Compile-time `FORMAT(...)` encoder (`FOR` / `HOLL`):**
  * Compile each `FORMAT` statement into a **contiguous** block of 36-bit words (descriptor codes + packed 6-bit Excess-3 Hollerith literals).
  * Store inside a generated pseudo-routine image or synthetic `DIMENSION` block (not `CL`, since `CL` allocates standalone 1-word constants).
  * Decide whether `READ` with `nH...` overwrites literals in place (authentic IBM 704 behavior) or treats `H` literals as output-only.
* **4.2 `50200+` user library `FORMAT` runtime (`u2.tap`):**
  * Interpret `I`, `F`, `E`, `A` (`A6` = 6 Excess-3 chars per 36-bit word, matching 704 BCD), `X`, `H`, `/`, and repeat counts.
  * Lower formatted `READ` / `WRITE` / `PRINT` to library calls passing unit number, `FORMAT` table address, and variable/array addresses.
* **4.3 Magnetic tape statements (`RIT`, `WOT`, `RBT`, `WBT`, `RWN`, `BSP`, `EFT`):**
  * Formatted BCD: `READ INPUT TAPE n`, `WRITE OUTPUT TAPE n`.
  * Unformatted binary: `READ TAPE n`, `WRITE TAPE n`.
  * Control: `REWIND n`, `BACKSPACE n`, `END FILE n`.
* **4.4 *(Optional)* `WFUA05` Librarian (`PX 1790 Vol. I`, PDF pp. 58–73):** Transcribe for in-emulator management of `50200+` user subroutines on Uniservo 2 (`u2.tap`).

---

## Phase 5: `COMMON`, `EQUIVALENCE` & Relocatable Linking

* **5.1 Blank (unnamed) `COMMON` across 1-, 2-, and 3-bank core (`C3100`):**
  * FORTRAN II defines a single unnamed `COMMON` region allocated downward from the top of High-Speed Storage (HSS), mapping directly onto **Data Area 2 (`g–h`, `76xxx`-type call words)** in `U-1451` Figure I (p. 50)—which is retained across all segments at fixed problem-wide addresses—mirroring IBM 704 FORTRAN II (`Systems Manual` Ch. X, Part C) and UNICODE's configurable core-bank ceiling (`07777` for 1-bank 4K, `17777` for 2-bank 8K, `27777` for 3-bank 12K; `PX 1790 Vol. I`, PDF p. 208).
  * **Front-end offset normalization:** Compute each `COMMON` item's relative offset `off` (`0, 1, 2, ...`, accounting for `DIMENSION` sizes and any `EQUIVALENCE` overhang) independent of physical bank size.
  * **Monolithic / single-deck lowering (zero back-end changes):** Emit `COMMON` as a single synthetic `DIMENSION` backing array (`0COMMON(total_words)`) and fold `off` into every scalar or array subscript reference. UNICODE's stock `alloc_1103a.use` automatically places `0COMMON` at the top of whichever core-bank limit (`07777`, `17777`, or `27777`) is configured on the Master Tape.
  * **Multi-module / separate-compilation upgrade (optional):** Have `alloc_1103a.use` read the active HSS ceiling `MAX_HSS` (`07777` / `17777` / `27777` from Phase 0.1 Task 3), reserve `total_common_words` descending from `MAX_HSS` (`COMMON_BASE = MAX_HSS - total_common_words + 1`) before allocating local variables/constants, and bind each slot to `COMMON_BASE + off` so separately compiled main programs and `SUBROUTINE`/`FUNCTION` decks share identical physical addresses across 4K, 8K, and 12K machines.
* **5.2 `EQUIVALENCE` (`C1500` & `CLEQ` in `03_sec1_prime.sap`):**
  * Port `CLEQ`'s equivalence-class merging and consistency/redundancy check (`F1P08080`–`F1P10380`) together with Section Six Part C's overhang offset calculation.
  * Scalar-to-scalar: assign identical `CB` call words.
  * Array / offset aliasing: union-find equivalence classes into one synthetic backing array with constant offsets folded into subscripts (merging cleanly into `0COMMON` whenever any member of an equivalence ring appears in `COMMON`).
  * Mixed-type aliasing (`INTEGER` ↔ `REAL`): optional alias table in `alloc_1103a.use` assigning two distinct typed call words to the same physical address.
* **5.3 *(Optional)* 1103A BSS-style late loader:**
  * Inspired by IBM 704's `BSS LOADER` (~5 listing pages in `fort2.sap`): collect XS3 routine names in a transfer vector at the top of each relocatable deck and patch them to `MJ 0 <addr>` at load time for true independent compilation and mixing FORTRAN II + raw `stpaulasm` modules.

---

## Phase 6: Toolchain Integration & Regression Suite

* **6.1 Host converter (`for2tap` or flag on `uni2tap`):** Convert 72-column ASCII `.for` decks into 120-word Excess-3 `.tap` Problem Tapes for Uniservo 5.
* **6.2 Automated `make test-fortran2-*` suite:** End-to-end tests covering each phase milestone plus classic 1958–1961 benchmark decks (numerical integration, linear system solver, formatted report).
* **6.3 Documentation & man page:** Document supported syntax, calling conventions, and explicit deviations from IBM 704 FORTRAN II (e.g., 2–3 `MJ` switches vs. 6 Sense Switches, fault-stop overflow/divide behavior, single-word Excess-3 `A6` format).
