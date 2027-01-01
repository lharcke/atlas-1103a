# Candidate 1956–1963 Languages for the UNIVAC Scientific 1103A (`Atlas`)

**Overview:** Beyond **1961 UNICODE** (already running natively via `PX 1790`) and **1958 FORTRAN II** (in progress via `FORTRAN_II_ROADMAP.md`), the UNIVAC 1103A/1103AF (`3 × 4,096` words of 36-bit one's-complement core, `16,384` words of drum, `10` Uniservos, and hardware single-precision FPU) is an architectural match for several other late-1950s and early-1960s programming languages.

Unlike mid-1970s microcomputer systems (`BASIC`, `C`, `CP/M`) that assume 8-bit byte addressing and hardware pushdown stack pointers, first- and early-second-generation languages designed around **36-bit words**, **6-character identifiers**, and **static or explicit list-cell storage** map naturally onto the 1103A ISA.

---

## Architectural Comparison of Candidate Era Languages

| **Language & Era** | **Historical Pedigree** | **Fit with 1103A / 1103AF ISA** | **Implementation Path on Atlas** |
| :--- | :--- | :--- | :--- |
| **1. LISP (LISP I / 1.5 Subset)** *(1958–1960, John McCarthy)* | Developed at MIT on the 36-bit **IBM 704**, where every machine word holds two 15-bit pointers (`CAR`/`CDR`) plus a 6-bit tag/prefix field. | **Natural Word-Layout Fit:** The 1103A's `OCuv` word (`6-bit OC` \| `15-bit U` \| `15-bit V`) matches a 704 cons cell bit-for-bit (`U` = `CAR`, `V` = `CDR`, `OC` = GC mark/atom tag); `TUuv`/`TVuv` patch pointers directly and `RPjnw` sweeps GC marks. Requires a small software stack array for recursive `EVAL` and leaves ~7,000–8,000 free cons cells in 12K core. | **Resident Interpreter (~3,000–4,000 RECO-II words)** in Core Bank 0 using Flexowriter/paper tape `READ`/`PRINT` and `1103AF` numeric atoms. |
| **2. MAD (Michigan Algorithm Decoder)** *(1959, Arden, Galler, Graham)* | Developed at the Univ. of Michigan for the 36-bit IBM 704/709 as a faster, cleaner scientific alternative to FORTRAN II (`THROUGH` loops, `WHENEVER` conditionals, matrix notation). | **Excellent:** Built for a 36-bit word-addressed scientific machine with static activation records, no recursion, and heavy array/floating-point math. | **Front End -> UNICODE String-Out IR** on Uniservo 3, reusing UNICODE Passes II–V (`VARY`, `IF`, `EQUATION`). |
| **3. ALGOL 58 / Early ALGOL 60 Subset** *(1958–1962)* | Originally **IAL** (International Algebraic Language). Historical processors were built for the **1103A** (Armour Research Foundation; Scandinavian sites) and **1105** (UNC Chapel Hill), though **no RECO/USE assembly source listings survive** in public archives (Bitsavers, CHM, CBI). | **Very Good (Static Subset):** Block structure and `for` loops map cleanly onto `VARY`/`RESUME` and `12K` core when recursive procedures and dynamic `own` arrays are excluded; unlocks the *CACM Collected Algorithms* corpus. | **Front End -> UNICODE String-Out IR** (recreating a lost 1103A processor by reusing UNICODE's surviving back end). |
| **4. IPL-V (Information Processing Language V)** *(1958, Newell, Shaw, Simon)* | Early AI list-processing language (Logic Theorist, General Problem Solver); ran on IBM 704/709, UNIVAC 1105, and IBM 650. | **Natural Fit:** Packs 36-bit list cells (`SYMB` + `LINK` in `U`/`V` 15-bit fields) and uses explicit software pushdown lists (`H0`–`H5` system cells) rather than hardware stack frames. | **Compact Resident Interpreter (~2,500–3,500 RECO-II words)** in Core Bank 0, leaving ~8,000+ words for list cells. |
| **5. IT (Internal Translator)** *(1956–1957, Alan Perlis)* | Pre-FORTRAN algebraic compiler for the IBM 650 and Datatron 205; direct ancestor of both **UNICODE** and **ALGOL 58**. | **Exact Historical Cousin:** UNICODE's algebraic syntax and `Y1`/`I1`/`C1` variable conventions descended directly from Perlis's IT/FORTRANSIT lineage. | **Lightweight Front End (~2,000–3,000 RECO-II lines)** emitting UNICODE String-Out IR. |
| **6. JOVIAL (J2 / J3 Subset)** *(1959–1960, Jules Schwartz / SDC)* | "Jules' Own Version of the International Algebraic Language," built for early command-and-control / space-tracking mainframes (AN/FSQ-7, 7090, CDC 1604). | **Good (Numeric/Table Subset):** Fixed-point scaling (`S`-type), bit/byte slicing (`BIT`/`BYTE` fields inside 36-bit words), and static `COMPOOL` data tables align well with 1103A `LA`/`LQ`/`SP` bit-masking. | **Custom Front End** targeting `stpaulasm` or UNICODE String-Out IR. |
| **7. FLOW-MATIC / COBOL-60 Subset** *(1957–1960, Grace Hopper)* | Remington Rand's English-like business data-processing language (built for UNIVAC I/II) that directly birthed COBOL. | **Moderate:** Uniservo II `120`-word tape blocking and Excess-3 character handling fit natively, though decimal arithmetic (`ADD X TO Y`) requires software routines rather than the 1103AF FPU. | **Tape-to-Tape Translator** lowering record layouts (`01`/`02` levels) to `stpaulasm` Uniservo routines. |

---

## Why These Fit Better Than 1970s Microcomputer Languages

* **36-Bit Word Addressing vs. Byte Pointers:** 1970s languages (`C`, `Pascal`, `8080 BASIC`) assume flat byte-addressed memory (`char *`). On the 1103A, stepping through characters packed six-per-word requires shift-and-mask sequences (`LA`/`LQ`/`QT`), whereas 1956–1963 languages pack 6-character identifiers and `CAR`/`CDR` pointers directly into 36-bit words.
* **Static Cells & Explicit Lists vs. Hardware Stack Pointers:** Because the 1103A's `RJuv` writes a fixed `MJ` return jump directly into memory cell `u` (and `RPjnw` uses self-modifying `u`/`v` fields), languages with static activation records (`MAD`, `IT`, static `ALGOL`) or explicit software pushdown lists (`IPL-V`, software-stack `LISP`) avoid fighting the ISA.
* **Shared Back-End Leverage:** Any algebraic language in this set (`MAD`, `ALGOL 58/60`, `IT`, numeric `JOVIAL`) can emit **UNICODE String-Out IR** on Uniservo 3—reusing Passes II–V (`eq_gen1/2/3`, `seg1/2`, `alloc_1103a`, `proc_1103a`, `list_phase`, and Permanent Library routines `50002`–`50112`) without writing a new code generator or linker.

---

## Character Encoding Note (6-Bit Excess-3 / BCD vs. Post-1963 ASCII)

* **No ASCII Requirement:** None of these 1956–1963 languages required ASCII (ASA X3.4 was not published until **1963**). All seven were designed around **6-bit character sets** packed six characters per 36-bit word (or 5-/7-track paper tape codes) on 48- to 64-character uppercase alphabets.
* **Native 1103A Compatibility:**
  * **LISP, IPL-V, FLOW-MATIC / COBOL-60:** Operate directly in **6-bit UNIVAC Excess-3 (`XS3`)** or **6-bit Flexowriter** character codes without syntax changes.
  * **MAD, IT, JOVIAL:** Use period-delimited operators (`.AND.`, `.G.`, `.E.`) or card-punch symbol substitutions (similar to `uni2tap.c`'s `&`, `#`, `$`, `%`, `:` mappings for UNICODE) so every operator fits inside standard 48-character punch-card / Excess-3 sets.
  * **ALGOL 58 / 60:** Separates its abstract *Reference Language* (`←`, `×`, `≤`, `≠`) from machine-specific *Hardware Representations*, allowing standard 6-bit Excess-3 keyword stropping (`'BEGIN'` or `.BEGIN.`) on the 1103A.
