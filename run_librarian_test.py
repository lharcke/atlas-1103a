#!/usr/bin/env python3
"""End-to-end test for the 1961 UNICODE Librarian (WFUA05, PX 1790 Vol. I pp. 49-64).

1. Assembles examples/use/unicode_librarian_1103a.use cleanly with stpaulasm
   and verifies exact word counts (WF: 458, HS: 110) and octal spot-checks.
2. Assembles a real user subroutine CUBE (50201, f(x) = x^3, 10 words), stages
   it at drum 60000 (RTN), and runs WFUA05 (u2_lib.tap -> u4_lib.tap, HSP on u3).
3. Verifies WFUA05 HSP3 lists "CUBE", passes MTCHEK, and halts at EXIT (PS--).
4. Mounts u4_lib.tap as u2.tap for a monolithic u1.tap (--cores 3) 5-pass
   compile of "X = 3.0 . Y = CUBE X .", verifies Pass V lists "LIBRARY ROUTINE  CUBE",
   boots obj_out.tap, and asserts X = 3.0 (27775) and Y = 27.0 (27776) exact.
"""
import os
import re
import shutil
import subprocess
import tempfile

REPO = os.path.dirname(os.path.abspath(__file__))
import run_monolithic_test as rmt

BLOCK_WORDS = 120
Z = 0o747474747474

CUBE_BODY_USE = """\
      RE    CB1000
      IA    CB
0     MJ    0           CB5         ; entry
1     0     0           0           ; unused
2     MJ    0           30000       ; exit
3     0     0           0           ; temp x^2
4     0     0           0           ; input x
5     FM    CB4         CB4         ; Q = x * x
6     TP    Q           CB3         ; temp = x^2
7     FM    CB3         CB4         ; Q = x^3
10    MJ    0           CB2         ; return (result in Q)
11    0     0           0           ; pad to 12 oct words
CA    CB12
END.
"""

CUBE_CALL_UNI = """\
      UNICODE PROGRAM .
      CUBE TEST
1     START .
2     X = 3.0 .
3     Y = CUBE X .
4     END .
"""


def write_tap(path, blocks):
    rmt.write_tap(path, blocks)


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

    blk0 = [Z] * BLOCK_WORDS
    blk0[20], blk0[21] = c3, c4
    blk1 = [Z] * BLOCK_WORDS
    blk1[0], blk1[1], blk1[2] = c5, c6, 0
    blk2 = [Z] * BLOCK_WORDS
    blk2[0], blk2[1], blk2[2] = c7, c8, 0
    blk3 = [Z] * BLOCK_WORDS
    blk3[0], blk3[1] = c3, c9
    blk4 = [Z] * BLOCK_WORDS
    blk4[0], blk4[1] = c10, c11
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
        wf_cmds = []
        for line in open(lst):
            p = line.split()
            if len(p) >= 4 and len(p[0]) == 5 and all(c in "01234567" for c in p[0]) and len(p[1]) == 2:
                addr = int(p[0], 8)
                words[addr] = (p[1], p[2], p[3])
                wf_cmds.append(f"{p[0]} {p[1]}{p[2]}{p[3]}")

        wf_cnt = sum(1 for a in words if 0o4 <= a <= 0o715)
        hs_cnt = sum(1 for a in words if 0o1140 <= a <= 0o1315)
        assert wf_cnt == 0o716 - 0o4 and hs_cnt == 0o1316 - 0o1140, (wf_cnt, hs_cnt)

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

        # Assemble real CUBE body (12 oct = 10 dec words) and stage at drum 60000 (RTN)
        cb_use = os.path.join(td, "cube.use")
        cb_lst = os.path.join(td, "cube.lst")
        open(cb_use, "w").write(CUBE_BODY_USE)
        subprocess.run([os.path.join(REPO, "stpaulasm"), cb_use, "-o", cb_lst], check=True, cwd=REPO, capture_output=True)
        cb_words = [
            f"{p[1]}{p[2]}{p[3]}"
            for line in open(cb_lst)
            for p in [line.split()]
            if len(p) >= 4 and len(p[0]) == 5 and all(c in "01234567" for c in p[0]) and len(p[1]) == 2
        ]
        assert len(cb_words) == 0o12, len(cb_words)
        for i, w in enumerate(cb_words):
            wf_cmds.append(f"{0o60000 + i:05o} {w}")

        # PAR1: DELCWD=0, NOWDS=12 oct, INPUTS=1, in_servo=2, out_servo=4
        # PAR2: ADDCWD=001 (bits 35..27 -> LQ 27 oct = 010 in u -> K9(0170)+010 = 0200 -> 50201)
        # PAR3: "CUBE" padded with 77 (matching lib_catalog_1103a.use)
        par1 = (len(cb_words) << 15) | (1 << 12) | (2 << 6) | 4
        par2 = 0o001 << 27
        par3 = 0o266725307777

        u2_path = os.path.join(td, "u2_lib.tap")
        u3_path = os.path.join(td, "u3_hsp.tap")
        u4_path = os.path.join(td, "u4_lib.tap")
        build_dummy_wfua05_input_tape(u2_path)
        open(u3_path, "wb").close()
        open(u4_path, "wb").close()

        wf_cmds += [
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
            input="\n".join(wf_cmds) + "\n",
            text=True, capture_output=True, timeout=10, cwd=td,
        )
        assert "PS--: program stop" in run_res.stdout, f"WFUA05 did not exit cleanly:\n{run_res.stdout[-1200:]}"
        assert "MT FAILS CHECK" not in run_res.stdout, f"WFUA05 MTCHEK failed:\n{run_res.stdout[-1200:]}"

        hsp = subprocess.run(
            [os.path.join(REPO, "tap2hsp"), "-o", "-", "-t", "-p", u3_path],
            text=True, capture_output=True, timeout=5, cwd=REPO,
        )
        assert "UNICODE SUBROUTINE LIBRARY" in hsp.stdout and "CUBE" in hsp.stdout, f"Bad HSP3:\n{hsp.stdout}"
        assert os.path.getsize(u4_path) == 10 * 726, f"u4_lib.tap size: {os.path.getsize(u4_path)}"

        # End-to-end compile & execute "Y = CUBE X ." using u4_lib.tap as u2.tap
        comp_td = os.path.join(td, "comp")
        os.makedirs(comp_td)
        u1_path = os.path.join(comp_td, "u1.tap")
        subprocess.run(
            ["python3", os.path.join(REPO, "tools", "build_u1_tap.py"), "--cores", "3", "-o", u1_path],
            check=True, cwd=REPO, capture_output=True,
        )
        shutil.copy(u4_path, os.path.join(comp_td, "u2.tap"))
        uni_path = os.path.join(comp_td, "cube_call.uni")
        open(uni_path, "w").write(CUBE_CALL_UNI)
        rmt.build_source_tape(uni_path, os.path.join(comp_td, "u3.tap"))
        for fn in ["obj_out.tap", "list_out.tap", "u4.tap", "u5.tap"]:
            open(os.path.join(comp_td, fn), "wb").close()
        subprocess.run(
            [os.path.join(REPO, "stpaulasm"), os.path.join(REPO, "examples", "use", "comp_service_1103a.use"),
             "-b", "77000", "-D", "IA=77000", "-d", os.path.join(comp_td, "md"), "-o", os.path.join(comp_td, "cs.lst")],
            check=True, cwd=REPO, capture_output=True,
        )
        comp_cmds = "\n".join([
            "mt 1 u1", "mt 2 u2", "mt 3 u3", "mt 4 u4", "mt 5 u5",
            "pak 77000", "start",
            "ut 3", "mt 3 obj_out", "ut 4", "mt 4 list_out",
            "start", "start", "start", "start", "start", "start", "start", "start", "start",
            "quit",
        ]) + "\n"
        cres = subprocess.run([os.path.join(REPO, "atlas"), "-n"], input=comp_cmds, text=True,
                              capture_output=True, timeout=20, cwd=comp_td)
        assert "Fault" not in cres.stdout, f"Compile fault:\n{cres.stdout[-1200:]}"
        ctw = open(os.path.join(comp_td, "tw")).read()
        assert "COMPILATION COMPLETED." in ctw, f"Missing COMPILATION COMPLETED:\n{ctw}"

        list_hsp = subprocess.run(
            [os.path.join(REPO, "tap2hsp"), "-o", "-", "-t", "-p", os.path.join(comp_td, "list_out.tap")],
            text=True, capture_output=True, timeout=5, cwd=REPO,
        )
        assert "LIBRARY ROUTINE  CUBE" in list_hsp.stdout, f"Missing CUBE in Pass V listing:\n{list_hsp.stdout}"

        obj_path = os.path.join(comp_td, "obj_out.tap")
        exec_out, _ = rmt.run_object_tape(comp_td, obj_path, bp_addr="01013", inspect_cmds=["fshow 27775 27777"])
        vals = rmt.parse_octal_words(exec_out)
        assert vals[0o27775] == 0o202600000000, f"X @ 27775: {vals.get(0o27775, 0):012o}"
        assert vals[0o27776] == 0o205660000000, f"Y = CUBE(3.0) @ 27776: {vals.get(0o27776, 0):012o}"

        print(
            f"1961 UNICODE Librarian (WFUA05, PX 1790 Vol. I pp. 49-64) end-to-end test passed! "
            f"(568w, u4={os.path.getsize(u4_path)} B, CUBE(3.0)=27.0 exact)"
        )


if __name__ == "__main__":
    main()
