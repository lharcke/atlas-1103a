# FORTRAN II Front End for UNICODE Backend (`1103A`) — Roadmap

**Goal:** Build a 1958 IBM 704 **FORTRAN II** front end in St. Paul RECO-II assembly (`./stpaulasm`) that emits **UNICODE String-Out IR** on Uniservo 3, reusing the real 1961 **UNICODE (`PX 1790`) Passes II–V** backend to generate, segment, allocate, link, and list native UNIVAC 1103A/1103AF machine code.

**Status:** Planned (concept & feasibility validated against `PX 1790` Vol. I–III, `examples/use/*.use`, and Smithsonian 704 FORTRAN II listing `/Users/lharcke/FORTRAN_II_docs/slices/fort2.sap`).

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
* **0.2 Document String-Out IR contract:** Record exact Uniservo 3 (`BK`) statement formats, table layouts (`CB` Combination List, `CL` Constant List, `DL` Dimension List, `IZ` Reference Line Number List), and call-word prefixes (`2xxxx`–`7xxxx`).
  * Note: Pass II `CG` (`gen_subs_1103a.use`, `IA CG`) dispatches on a short linear table of 6-char Excess-3 keywords (`RP 20015 CG21`, 13 entries), leaving plenty of room if a new generator overlay is ever needed.
  * Note: Pass III Allocator tape-length limit `TL` (`02243`, default `04704₈` = 2,500 blocks / 300,000 words) can be raised up to `077777₈` (32,767 blocks) if needed.
* **0.3 Reference baseline:** Use `fort2.sap` (Section 1 `STATE A–D`, `1 PRIME`, lines `1342–10230`) as a cross-check for FORTRAN II lexical rules, `DO` nesting, and diagnostics.

---

## Phase 1: Front-End Infrastructure & Source Reader

* **1.1 Reuse/adapt Pass I shared modules:** `tape_handler_1103a.use`, `trans_conv_1103a.use`, `pass1_ln_1103a.use`, `print_text_1103a.use`, and diagnostic/error framework.
* **1.2 72-column fixed-format card scanner:**
  * Cols `1–5`: numeric statement label.
  * Col `6`: continuation indicator (non-blank/non-zero).
  * Cols `7–72`: statement body (blank-insensitive tokenization).
  * Col `1 = C`: comment card (ignored).
  * **6-character identifier limit:** fits cleanly in a single 36-bit 6-bit Excess-3 word (matching IBM 704 BCD).
* **1.3 Symbol table (`CB`) & implicit typing:**
  * **`I, J, K, L, M, N`** → fixed-point integer (`64xxx` / `76xxx`). *(Note: `N` is float in UNICODE, integer in FORTRAN II.)*
  * **`A–H, O–Z`** → single-precision floating-point (`65xxx` / `77xxx`).
  * Single-precision only (matching both 1958 FORTRAN II and the 1103AF FPU; `DOUBLE PRECISION` arrived in FORTRAN IV).

---

## Phase 2: Minimal Subset FORTRAN II *(First End-to-End Compile)*

* **2.1 Core declarative & control statements:**
  * `DIMENSION` (1D/2D/3D arrays → `DL` + `dim_gen`).
  * `GO TO n` → `jump_gen`.
  * `IF (e) n1, n2, n3` → evaluate `e` to temporary, emit two `if_gen` comparisons (`< 0`, `= 0`) plus fallback `jump_gen` for `> 0`.
  * `DO n i = m1, m2 [, m3]` → `vary_gen` + `resume_gen`. Preserve FORTRAN II **bottom-tested semantics** (always executes at least once) and reject forbidden terminal statements (`GO TO`, `IF`, non-executables).
  * `CONTINUE`, `STOP [octal]`, `PAUSE [octal]` (loading optional octal display code into `Q` before halting), `END`.
* **2.2 Arithmetic assignments & expression parser:** Emit String-Out compatible with `eq_gen1/2/3` (`FA`/`FS`/`FM`/`FD`, `POW`, and Permanent Library math routines `50012`–`50051`).
* **2.3 Simple unformatted I/O:** Lower basic `READ` / `PRINT` statements to existing Permanent Library routines (`50062` `FPPRINT`, `50077` `INNER_LIST`, `50100` `INNER_READ`, `50112` `INTPRINT`).
* **2.4 Milestone verification:** Compile and execute a small `.for` program end-to-end through **untouched** UNICODE Passes II–V.

---

## Phase 3: Extended Control Flow, Functions & Console Hooks

* **3.1 Computed & assigned `GO TO`:**
  * Computed `GO TO (n1, ..., nk), i` lowered to a chain of `if_gen` + `jump_gen` records.
  * `ASSIGN n TO k` and `GO TO k, (n1, ..., nk)` lowered similarly using a dedicated label-index value in `k`.
* **3.2 Statement functions:** Lower directly to UNICODE's existing `61xxx` / `66xxx` **Function** mechanism (`PX 1790 Vol. I`, PDF pp. 201–202).
* **3.3 Subprograms & RECO-II interop:**
  * `SUBROUTINE`, `FUNCTION`, `CALL`, `RETURN` lowered to UNICODE `PSEUDO-OP` / `COMPUTE` / `EXIT`.
  * Document the `RJ`-based calling convention so FORTRAN II `CALL` can invoke custom `50200+` RECO-II routines (with `01000`-relative bodies and `10 u v` relocation flag words).
* **3.4 IBM 704 console hooks:**
  * `IF (SENSE SWITCH i) n1, n2`: map to 1103A `MJ1` and `MJ3` (compiler-only `MJ1` is free at Object Program runtime; `MJ2` is tested once by `50100` `INNER_READ`, so available only if `READ` is unused).
  * `SENSE LIGHT i` / `IF (SENSE LIGHT i) n1, n2`: simulate with a 4-bit software flag word in memory (no dedicated console Sense Lights on the 1103A).
  * **Documented exclusions:** `IF ACCUMULATOR OVERFLOW`, `IF QUOTIENT OVERFLOW`, and `IF DIVIDE CHECK` — overflow/divide errors are hard `A`-fault stops on the 1103A rather than testable hardware latches.

---

## Phase 4: `FORMAT`, Hollerith & Tape I/O

* **4.1 Compile-time `FORMAT(...)` encoder:**
  * Compile each `FORMAT` statement into a **contiguous** block of 36-bit words (descriptor codes + packed 6-bit Excess-3 Hollerith literals).
  * Store inside a generated pseudo-routine image or synthetic `DIMENSION` block (not `CL`, since `CL` allocates standalone 1-word constants).
  * Decide whether `READ` with `nH...` overwrites literals in place (authentic IBM 704 behavior) or treats `H` literals as output-only.
* **4.2 `50200+` user library `FORMAT` runtime (`u2.tap`):**
  * Interpret `I`, `F`, `E`, `A` (`A6` = 6 Excess-3 chars per 36-bit word, matching 704 BCD), `X`, `H`, `/`, and repeat counts.
  * Lower formatted `READ` / `WRITE` / `PRINT` to library calls passing unit number, `FORMAT` table address, and variable/array addresses.
* **4.3 Magnetic tape statements:**
  * Formatted BCD: `READ INPUT TAPE n`, `WRITE OUTPUT TAPE n`.
  * Unformatted binary: `READ TAPE n`, `WRITE TAPE n`.
  * Control: `REWIND n`, `BACKSPACE n`, `END FILE n`.
* **4.4 *(Optional)* `WFUA05` Librarian (`PX 1790 Vol. I`, PDF pp. 58–73):** Transcribe for in-emulator management of `50200+` user subroutines on Uniservo 2 (`u2.tap`).

---

## Phase 5: `COMMON`, `EQUIVALENCE` & Relocatable Linking

* **5.1 Blank (unnamed) `COMMON`:**
  * FORTRAN II has a single unnamed `COMMON` area.
  * Front-end lowering: map connected slots to shared `CB` call words (when names/types match) or a single synthetic backing array via `DIMENSION`.
  * Optional backend upgrade: reserve a fixed top-of-core base in `alloc_1103a.use` (descending from `07777` or `27777` with 3 core banks).
* **5.2 `EQUIVALENCE`:**
  * Scalar-to-scalar: assign identical `CB` call words.
  * Array / offset aliasing: union-find equivalence classes into one synthetic backing array with constant offsets folded into subscripts.
  * Mixed-type aliasing (`INTEGER` ↔ `REAL`): optional alias table in `alloc_1103a.use` assigning two distinct typed call words to the same physical address.
* **5.3 *(Optional)* 1103A BSS-style late loader:**
  * Inspired by IBM 704's `BSS LOADER` (~5 listing pages in `fort2.sap`): collect XS3 routine names in a transfer vector at the top of each relocatable deck and patch them to `MJ 0 <addr>` at load time for true independent compilation and mixing FORTRAN II + raw `stpaulasm` modules.

---

## Phase 6: Toolchain Integration & Regression Suite

* **6.1 Host converter (`for2tap` or flag on `uni2tap`):** Convert 72-column ASCII `.for` decks into 120-word Excess-3 `.tap` Problem Tapes for Uniservo 5.
* **6.2 Automated `make test-fortran2-*` suite:** End-to-end tests covering each phase milestone plus classic 1958–1961 benchmark decks (numerical integration, linear system solver, formatted report).
* **6.3 Documentation & man page:** Document supported syntax, calling conventions, and explicit deviations from IBM 704 FORTRAN II (e.g., 2–3 `MJ` switches vs. 6 Sense Switches, fault-stop overflow/divide behavior, single-word Excess-3 `A6` format).
