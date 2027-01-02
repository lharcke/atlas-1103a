# Writing 1961 UNICODE User Subroutines in RECO-II (`stpaulasm`)

This guide explains how to write a user-defined library subroutine in the St. Paul
RECO-II regional assembly dialect for `stpaulasm`, install it onto a Uniservo 2
Library Tape (`u2.tap`) using the 1961 UNICODE Librarian (`WFUA05`), and compile,
link, and execute it from a `.uni` program using the monolithic Master System Tape
(`u1.tap`).

For a complete working reference implementation, see `run_librarian_test.py`
(`make test-unicode-librarian`).

---

## 1. Subroutine Body Layout (1961 `PX 1790`)

A UNICODE user library routine is assembled as a relocatable block based at `01000`
octal. When added via `WFUA05`, the Librarian automatically prepends the 6-word
library **prelude** (stripped before execution) and writes the routine into the
Variable Library (`50200+`) on Uniservo 2.

```text
Offset   Role
------   ---------------------------------------------------------------
0        MJ  0  START      Entry jump to first executable instruction
1        RJ  30000 30000   Diagnostic / error exit (or 0 if unused)
2        MJ  0  30000      Return exit (caller patches v-address)
3        0   0  0          Output slot or temporary storage
4        0   0  0          Input 1 slot (single-precision 1103AF float)
5+       ...               Body instructions; return value in Q register
```

### Example: `CUBE` (`f(x) = x^3`, `12` octal / `10` decimal words)

Save as `cube.use`:

```text
      RE    CB1000
      IA    CB
0     MJ    0           CB5         ; entry
1     0     0           0           ; unused / diagnostic
2     MJ    0           30000       ; exit (callee fills v)
3     0     0           0           ; temp x^2
4     0     0           0           ; input x
5     FM    CB4         CB4         ; Q = x * x
6     TP    Q           CB3         ; temp = x^2
7     FM    CB3         CB4         ; Q = x^3
10    MJ    0           CB2         ; return (result in Q)
11    0     0           0           ; pad to 12 oct words
CA    CB12
END.
```

> **Note on 1103AF `FMuv`:** Hardware floating-point multiply (`FM`, opcode `66`)
> places its 36-bit product in **`Q`** (`31000`), not `A` (`32000`). Return
> single-value function results in `Q`.

Assemble with `stpaulasm`:

```bash
./stpaulasm cube.use -o cube.lst
```

Verify there are no errors or warnings and note the exact octal word count
(`12` octal = `10` decimal in the example above).

---

## 2. Installing the Routine with `WFUA05`

The Librarian (`examples/use/unicode_librarian_1103a.use`) reads an existing
`WFUA05`-formatted Library Tape from an input servo (e.g., `u2`), merges your
routine from drum address **`60000` (`RTN`)**, writes the updated Library Tape to
an output servo (e.g., `u4`), runs a backward read-back checksum (`MTCHEK`), and
writes a summary listing to the High-Speed Printer tape on **Uniservo 3** (`u3`).

### Staging Requirements

1. Assemble and load `WFUA05` into core (`00004–00715` and `01140–01315`):
   ```bash
   ./stpaulasm examples/use/unicode_librarian_1103a.use -o wfua05.lst
   ```
2. Set `EXIT` (`00006`) to `570000000000` (`PS--`) to halt cleanly on completion.
3. Load your assembled subroutine body words sequentially onto drum starting at
   **`60000`** (`60000`..`60011` for `CUBE`).
4. Set the three parameter words at `00007`–`00011`:

| Address | Name | Bit Layout |
| :--- | :--- | :--- |
| `00007` | `PAR1` | Bits `35–27`: `DELCWD` (0 = no delete) · Bits `26–15`: `NOWDS` (word count) · Bits `14–12`: `INPUTS` · Bits `11–6`: input servo (`0` = create dummy library, `2` = `u2`) · Bits `3–0`: output servo (`4` = `u4`) |
| `00010` | `PAR2` | Bits `35–27`: `ADDCWD` relative slot (`001` → `50201`, `002` → `50202`, …; `WFUA05` computes `K9(0170) + (ADDCWD << 3)`) · Bits `26–0`: packed `Q, N, P` counts (`0` for simple routines) |
| `00011` | `PAR3` | 6-character Excess-3 routine name, **padded on the right with `77`** (not Excess-3 space `01`) to match `lib_catalog_1103a.use` |

For `CUBE` (`12` octal words, 1 input, `u2` → `u4`, slot `50201`, name `"CUBE"`):

- `PAR1 = (0o12 << 15) | (1 << 12) | (2 << 6) | 4` → `00 00121 00204`
- `PAR2 = (0o001 << 27)` → `00 10000 00000`
- `PAR3 = 0o266725307777` (`C`=26, `U`=67, `B`=25, `E`=30, pad=`77 77`)

> **Why `77` padding matters:** `WFUA05` prints `PAR3` cleanly either way, but
> Pass I (`trans_setup_1103a.use`) matches library names using `77`-padded words
> (just like `LN` = `465077777777`, `EXP` = `307252777777`, and
> `SQRT` = `655354667777`). Padding with `01` causes Pass I to treat the name as
> an ordinary variable instead of a library routine.

5. Mount the input library tape on Servo 2, a blank HSP tape on Servo 3, and a
   blank output library tape on Servo 4, then run from `pak 00004`.

When `WFUA05` completes cleanly (`PS--: program stop`), `./tap2hsp` on Servo 3
prints:

```text
UNICODE SUBROUTINE LIBRARY   @

POSITION     NAME        WORDS      INPUTS          Q           N           P

    1       CUBE           10           1           0           0           0

   10 BLOCKS
```

---

## 3. Compiling, Linking, and Running from UNICODE

Mount the updated Library Tape produced by `WFUA05` as **`u2.tap`** when booting
the monolithic Master System Tape (`u1.tap`):

```text
      UNICODE PROGRAM .
      CUBE TEST
1     START .
2     X = 3.0 .
3     Y = CUBE X .
4     END .
```

During compilation:
- **Pass I** reads `CUBE` from `LIB CAT` on `u2.tap`.
- **Pass II** emits the call sequence (`TP X <in>; RJ <ret> <entry>; TP Q Y`).
- **Pass III** (`seg1_1103a.use`) allocates space for `CUBE` after the main
  segment (`01014–01025` in the test).
- **Pass IV** loads the `CUBE` body from `u2.tap` and relocates internal
  addresses.
- **Pass V** prints `LIBRARY ROUTINE  CUBE` in the HSP listing.

Executing `obj_out.tap` via `obj_loader_1103a.use` (`pak 77300`) computes
`X = 3.0` (`20 26000 00000` at `27775`) and `Y = 27.0` (`20 56600 00000` at
`27776`).

---

## 4. Differences from the 1957 Preliminary Manual (`U-1451`, p. 43)

If you consult the 1957 *UNICODE Preliminary Reference Manual* (`U-1451`, p. 43),
note the format streamlined by 1961 (`PX 1790`):

| Aspect | 1957 `U-1451` | 1961 `PX 1790` / `WFUA05` |
| :--- | :--- | :--- |
| Call-word range | `73xxx` | `50xxx` (`50002–50112` Fixed, `50200+` User) |
| Prelude length | 8 words (`1–8`) | 6 words (`0–5`) |
| Temporary storage word | Dedicated word (`4`) | Removed |
| Inputs / Outputs | Words `5` / `6` | Words `3` / `4` |
| Routine name | 12 chars (2 words, `7–8`) | 6 chars (1 word, `5`, `77`-padded) |
| Body entry header | `MJ START`, `RJ Diagnostic`, `MJ EXIT` | Unchanged (body offsets `0–2`) |

---

## 5. Quick Verification Checklist

- [ ] Subroutine assembled with `RE <reg>1000`, `IA <reg>`, `CA <reg><size>`.
- [ ] First three body words are `MJ 0 START`, diagnostic/`0`, `MJ 0 30000`.
- [ ] Return value placed in `Q` (remember `FM` outputs to `Q`).
- [ ] Staged at drum `60000` before launching `WFUA05`.
- [ ] `PAR3` padded with `77` (not `01`).
- [ ] `WFUA05` exits cleanly at `00006` with no `MT FAILS CHECK` error.
- [ ] Pass V listing shows `LIBRARY ROUTINE  <NAME>` (not under `NON-SUBSCRIPTED VARIABLES`).
