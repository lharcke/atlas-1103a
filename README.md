# Atlas — UNIVAC Scientific 1103A Emulator (v0.6)

A portable POSIX/macOS C emulator and toolchain for the 1950s **UNIVAC Scientific 1103A** (36-bit, 1's complement scientific computer), licensed under **GPLv3+**.

## Components
- **`atlas`**: Interactive 1103A CPU, core/drum memory, 10-unit Uniservo magnetic tape, paper tape, and Flexowriter typewriter emulator (`-lreadline`).
- **`u1103asm`**: Two-pass SLAP/USE symbolic assembler (`.uasm` -> `.lst` + binary drum `md`).
- **`c2t` / `t2p`**: Excess-3 card-to-tape (`.aws`) and tape-to-printer (`.prn`) utilities.
- **`as2md`**: Octal machine code to magnetic drum image loader.

## Build & Test
```sh
make          # build atlas, as2md, c2t, t2p, u1103asm
make test     # run CPU, paper tape, Uniservo, and assembler regression tests
make docs     # render PDF manuals into docs/ (requires mandoc or groff)
```

## Quick Start
```sh
cp examples/sys/md .
./atlas
```
See `man ./atlas.1` (or `docs/atlas.pdf`) and `examples/README` for full documentation.
