# Atlas — UNIVAC Scientific 1103A Emulator (v0.7.6)

A portable POSIX/macOS C emulator and toolchain for the 1950s **UNIVAC Scientific 1103A** (36-bit, 1's complement scientific computer), licensed under **GPLv3+**.

## Components
- **`atlas`**: Interactive 1103A/1103AF CPU and hardware FPU, core/drum memory, 10-unit Uniservo magnetic tape, paper tape, and Flexowriter typewriter emulator (`-lreadline`; supports `-n`/`--no-save-drum`, `-e`/`--strict`, `-h`/`--help`).
- **`u1103asm`**: Two-pass SLAP/USE symbolic assembler (`.uasm` -> `.lst` + binary drum `md`).
- **`stpaulasm`**: Stand-alone St. Paul RECO / UNICODE regional assembler (`.use` -> `.lst`, binary drum `md`, or 120-word `.tap` blocks).
- **`c2t` / `t2p`**: Excess-3 card-to-tape (`.aws`) and tape-to-printer (`.prn`) utilities.
- **`uni2tap`**: ASCII 1961 UNICODE source deck (`.uni`, including Remington Rand card-punch equivalents `&`, `#`, `$`, `%`, `:`) to 120-word Uniservo II `.tap` Problem Tape converter.
- **`tap2hsp`**: UNIVAC off-line High-Speed Printer (HSP) simulator for Excess-3 `.tap`/`.aws` tapes (Pass V Program Listing tapes and Routine `50077` `LIST` output tapes; decodes 6 × 120-char blockettes, `37 60` stop, and `37` fast-feed page breaks to ASCII).
- **`as2md`**: Octal machine code to magnetic drum image loader.
- **`tools/use2uasm.py`**: Remington Rand Univac St. Paul USE assembly (`RE`/`IA`/`CA` regions) to 80-column `.uasm` converter.

## Build & Test
```sh
make          # build atlas, as2md, c2t, t2p, tap2hsp, u1103asm, stpaulasm, uni2tap
make test     # run CPU, paper tape, Uniservo, FPU, CLI, assembler, and UNICODE Pass I-V regression tests
make docs     # render PDF manuals into docs/ (requires mandoc or groff)
```

## Quick Start
```sh
cp examples/sys/md .
./atlas
```
See the man pages (`atlas.1`, `c2t.1`, `t2p.1`, `tap2hsp.1`, `u1103asm.1`, `stpaulasm.1`, `uni2tap.1`, `use2uasm.1`, or rendered PDFs in `docs/`), `examples/README.md`, and `UNICODE_ROADMAP.md` for full documentation.

## License & Provenance
The **GNU General Public License v3 or later (GPLv3+)** (see `COPYING`) applies to the Atlas 0.7.6 C source code, native POSIX implementations of `c2t`, `t2p`, `tap2hsp`, `u1103asm`, `stpaulasm`, `uni2tap`, and `tools/use2uasm.py`, test suite, documentation, and build scripts, copyright (C) 2004–2026 Leif Harcke.

Uniservo magnetic tape features and companion utility behavior were reverse-engineered from and verified against the 2023 Windows v0.5 release by Stephen W. Boyd (which was not distributed under GPLv3). Hardware behavior for Uniservo II tape operations, 3-bank core carry, repeat/jump edge cases, paper tape I/O, interrupt deferral, and 1103AF floating-point edge cases (Section VIII) was verified against Guenther F. Paprotny, *1103A and 1105 Programming: Special Discussion of Commands and Input-Output Equipment* (Remington Rand Univac, 1958), and the official Remington Rand Univac *UNIVAC Scientific 1103A Programming Manual* (`U-1519`, 1958). The `examples/` directory—including the historical 1950s–1961 Remington Rand / ERA / Lockheed 1103A assembly listings (`examples/uasm/*.uasm` and `examples/use/*.use`) and pre-built system images (`examples/sys/md` and `examples/sys/lib.aws`)—contains archival system software preserved from Stephen W. Boyd's 2023 package and Remington Rand Univac technical manuals (`PX 1790`, April 1961) and is not covered by the GPLv3+ copyright notice above.
