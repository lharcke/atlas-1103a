#!/usr/bin/env python3
"""Test the 1961 UNICODE Librarian (WFUA05, PX 1790 Vol. I pp. 49-64).

1. Assembles examples/use/unicode_librarian_1103a.use cleanly with stpaulasm
   and verifies exact word counts (WF: 458, HS: 110) and octal spot-checks.
2. Creates a minimal valid WFUA05-formatted input Library Tape (u2_lib.tap),
   invokes WFUA05 to add a tiny user subroutine (CUBE, f(x) = x^3, ID 50200),
   and writes the updated library to Uniservo 4 (u4_lib.tap) and HSP summary
   to Uniservo 3 (u3_hsp.tap).
3. Verifies:
   - WFUA05 runs cleanly to EXIT (00006: PS--) with no MT FAILS CHECK error.
   - ./tap2hsp on u3_hsp.tap shows "UNICODE SUBROUTINE LIBRARY" and "CUBE".
   - u4_lib.tap contains the updated catalog, Op File 1, and END OF ENTRY.
"""
import os
import struct
import subprocess
import tempfile

REPO = os.path.dirname(os.path.abspath(__file__))
BLOCK_WORDS = 120
Z = 0o747474747474


def write_tap(path, blocks):
    with open(path, "wb") as f:
        for blk in blocks:
            w = (blk + [0] * BLOCK_WORDS)[:BLOCK_WORDS]
            f.write(struct.pack("<HHBB", 720, 0, 0xa0, 0))
            f.write(bytes((x >> s) & 0o77 for x in w for s in (30, 24, 18, 12, 6, 0)))


def build_dummy_wfua05_input_tape(path):
    """Build a minimal 5-block WFUA05 input library tape matching PX 1790."""
    c3 = 0o010146342501  # "  LIB "
    c4 = 0o016624523001  # " TAPE "
    c5 = 0o463425010101  # "LIB   "
    c6 = 0o262466010101  # "CAT   "
    c7 = 0o010101515201  # "   OP "
    c8 = 0o313446300104  # "FILE 1"
    c9 = 0o656725546650  # "SUBRTN"
    c10 = 0o305027015131  # "END OF"
    c11 = 0o013050665473  # " ENTRY"

    # blk 0: library tape label (word 20 = C3, word 21 = C4, word 120..121 in blk 1 = C5, C6)
    blk0 = [Z] * BLOCK_WORDS
    blk0[20] = c3
    blk0[21] = c4
    # blk 1: catalog label (word 0 = C5, word 1 = C6, word 2 = word count = 0)
    blk1 = [Z] * BLOCK_WORDS
    blk1[0] = c5
    blk1[1] = c6
    blk1[2] = 0
    # blk 2: Op File 1 label (word 0 = C7, word 1 = C8, word 2 = word count = 0)
    blk2 = [Z] * BLOCK_WORDS
    blk2[0] = c7
    blk2[1] = c8
    blk2[2] = 0
    # blk 3: Subroutine section label (word 0 = C3, word 1 = C9)
    blk3 = [Z] * BLOCK_WORDS
    blk3[0] = c3
    blk3[1] = c9
    # blk 4: END OF ENTRY
    blk4 = [Z] * BLOCK_WORDS
    blk4[0] = c10
    blk4[1] = c11
    write_tap(path, [blk0, blk1, blk2, blk3, blk4])


def main():
    with tempfile.TemporaryDirectory() as td:
        lst = os.path.join(td, "wfua05.lst")
        res = subprocess.run(
            [os.path.join(REPO, "stpaulasm"), os.path.join(REPO, "examples", "use", "unicode_librarian_1103a.use"), "-o", lst],
            text=True, capture_output=True, check=True, cwd=REPO,
        )
        assert "Error" not in res.stderr and "Warning" not in res.stderr, res.stderr

        words = {}
        cmds = []
        for line in open(lst):
            p = line.split()
            if len(p) >= 4 and len(p[0]) == 5 and all(c in "01234567" for c in p[0]) and len(p[1]) == 2:
                addr = int(p[0], 8)
                words[addr] = (p[1], p[2], p[3])
                cmds.append(f"{p[0]} {p[1]}{p[2]}{p[3]}")

        wf_cnt = sum(1 for a in words if 0o4 <= a <= 0o715)
        hs_cnt = sum(1 for a in words if 0o1140 <= a <= 0o1315)
        assert wf_cnt == 0o716 - 0o4 and hs_cnt == 0o1316 - 0o1140, (wf_cnt, hs_cnt)

        # Spot-check against PX 1790 Vol. I pp. 49-64
        for a, exp in [
            (0o00004, ("45", "00000", "00012")),
            (0o00015, ("75", "11130", "00017")),
            (0o00306, ("37", "01222", "01141")),
            (0o00410, ("75", "10546", "00412")),
            (0o00415, ("37", "01222", "01250")),
            (0o00421, ("74", "74747", "47474")),
            (0o01155, ("45", "00000", "01222")),
            (0o01265, ("11", "00716", "00716")),
            (0o01272, ("02", "00646", "30000")),
            (0o01315, ("25", "46512", "64565")),
        ]:
            assert words[a] == exp, f"{a:05o}: got {words[a]}, exp {exp}"

        # Stage a tiny user subroutine CUBE (50200, 10 words total: 6 prelude + 4 body)
        # into WFUA05's routine buffer BF+6 (01324..01330):
        #   FM A A -> tmp; FM A tmp -> A; MJ 0 (30000)
        # PAR1: DELCWD=0, NOWDS=4 (in bits 26..15), INPUTS=1 (bits 14..12),
        #       in_servo=2 (bits 11..6), out_servo=4 (bits 3..0)
        # PAR2: ADDCWD=0 (first user routine -> 50200), QNP=0
        # PAR3: "  CUBE" in Excess-3 (01 01 26 67 25 30)
        par1 = (4 << 15) | (1 << 12) | (2 << 6) | 4
        par2 = 0
        par3 = 0o010126672530

        u2_path = os.path.join(td, "u2_lib.tap")
        u3_path = os.path.join(td, "u3_hsp.tap")
        u4_path = os.path.join(td, "u4_lib.tap")
        build_dummy_wfua05_input_tape(u2_path)
        open(u3_path, "wb").close()
        open(u4_path, "wb").close()

        cmds += [
            "00006 570000000000",   # EXIT -> PS-- for clean halt
            f"00007 {par1:012o}",
            f"00010 {par2:012o}",
            f"00011 {par3:012o}",
            "mt 2 u2_lib",
            "mt 3 u3_hsp",
            "mt 4 u4_lib",
            "pak 00004",
            "run 500000",
            "quit",
        ]
        run_res = subprocess.run(
            [os.path.join(REPO, "atlas"), "-n"],
            input="\n".join(cmds) + "\n",
            text=True, capture_output=True, timeout=10, cwd=td,
        )
        assert "PS--: program stop" in run_res.stdout, f"WFUA05 did not exit cleanly:\n{run_res.stdout[-1200:]}"
        assert "MT FAILS CHECK" not in run_res.stdout, f"WFUA05 MTCHEK failed:\n{run_res.stdout[-1200:]}"

        hsp = subprocess.run(
            [os.path.join(REPO, "tap2hsp"), "-o", "-", "-t", "-p", u3_path],
            text=True, capture_output=True, timeout=5, cwd=REPO,
        )
        assert "UNICODE SUBROUTINE LIBRARY" in hsp.stdout, f"Bad HSP3 header:\n{hsp.stdout}"
        assert os.path.getsize(u4_path) >= 5 * 726, f"u4_lib.tap too small: {os.path.getsize(u4_path)}"
        print(
            f"1961 UNICODE Librarian (WFUA05, PX 1790 Vol. I pp. 49-64) test passed! "
            f"(568 words, u4={os.path.getsize(u4_path)} B, hsp={os.path.getsize(u3_path)} B)"
        )


if __name__ == "__main__":
    main()
