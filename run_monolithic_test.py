#!/usr/bin/env python3
"""End-to-end monolithic 1961 UNICODE Master System Tape (u1.tap) test harness.

Boots directly from pak 77000 with only comp_service_1103a.use on drum and
no u1 tape swaps or drum preloads. Properly follows the operator's console
instructions:
  1. Mounts the WFUA05-formatted Library Tape on Uniservo 2 (u2.tap).
  2. Mounts the labeled UNICODE Program source tape on Uniservo 3 (u3.tap).
  3. After Tape Merge halts with "PUT 1500 FT. TAPES ON S. 3 AND 4.",
     unmounts u3 and mounts blank output tapes on u3 (obj_out.tap) and
     u4 (list_out.tap), keeping the original source tape untouched.
  4. Runs all 5 compiler passes through "COMPILATION COMPLETED." and verifies
     the decoded Pass V HSP listing via ./tap2hsp.
"""
import hashlib
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile

REPO = os.path.dirname(os.path.abspath(__file__))
BLOCK_WORDS = 120


def unpack_1103af(w):
    neg = (w >> 35) & 1
    m = (~w if neg else w) & 0o777777777777
    char = (m >> 27) & 0o377
    mant = m & 0o777777777
    if char == 0 or mant == 0:
        return 0.0
    val = math.ldexp(float(mant), char - 0o200 - 27)
    return -val if neg else val


def pack_1103af(x):
    if x == 0.0:
        return 0
    neg = x < 0.0
    ax = abs(x)
    m, e = math.frexp(ax)
    mant = int(round(m * (1 << 27)))
    if mant >= (1 << 27):
        mant >>= 1
        e += 1
    char = e + 0o200
    w = ((char & 0o377) << 27) | (mant & 0o777777777)
    if neg:
        w = (~w) & 0o777777777777
    return w


def load_lst_cmds(lst_path):
    cmds = []
    with open(lst_path) as f:
        for line in f:
            p = line.split()
            if len(p) >= 4 and len(p[0]) == 5 and all(c in "01234567" for c in p[0]) and len(p[1]) == 2:
                cmds.append(f"{p[0]} {p[1]}{p[2]}{p[3]}")
    return cmds


def run_object_tape(td, obj_path, loader_reloc=None, bp_addr=None, extra_tapes=None, pre_resume_cmds=None, inspect_cmds=None, timeout=10):
    """Boot a compiled obj_out.tap on Uniservo 1 using obj_loader_1103a.use."""
    ldr_src = open(os.path.join(REPO, "examples", "use", "obj_loader_1103a.use")).read()
    if loader_reloc:
        ld, le, lt = loader_reloc
        for old, new in [("LD01500", f"LD{ld}"), ("LE01564", f"LE{le}"), ("LT01624", f"LT{lt}")]:
            ldr_src = ldr_src.replace(old, new)
    ldr_use = os.path.join(td, "exec_ldr.use")
    ldr_lst = os.path.join(td, "exec_ldr.lst")
    th_lst = os.path.join(td, "exec_th.lst")
    open(ldr_use, "w").write(ldr_src)
    subprocess.run([os.path.join(REPO, "stpaulasm"), ldr_use, "-o", ldr_lst], check=True, cwd=REPO, capture_output=True)
    subprocess.run(
        [os.path.join(REPO, "stpaulasm"), os.path.join(REPO, "examples", "use", "tape_handler_1103a.use"),
         "-b", "210", "-D", "IA=00000", "-o", th_lst],
        check=True, cwd=REPO, capture_output=True,
    )
    tw_path = os.path.join(td, "tw")
    if os.path.exists(tw_path):
        os.remove(tw_path)

    exec_cmds = load_lst_cmds(th_lst) + load_lst_cmds(ldr_lst)
    exec_cmds.append(f"mt 1 {os.path.basename(obj_path)}")
    if extra_tapes:
        for unit, fname in extra_tapes:
            fpath = os.path.join(td, fname)
            if not os.path.exists(fpath):
                open(fpath, "wb").close()
            exec_cmds.append(f"mt {unit} {os.path.splitext(fname)[0]}")
    if bp_addr:
        exec_cmds.append(f"sb {bp_addr}")
    exec_cmds.append("pak 77300")
    exec_cmds.append("start")
    if pre_resume_cmds:
        exec_cmds.extend(pre_resume_cmds)
        exec_cmds.append("start")
    if inspect_cmds:
        exec_cmds.extend(inspect_cmds)
    exec_cmds.append("quit")

    res = subprocess.run(
        [os.path.join(REPO, "atlas"), "-n"],
        input="\n".join(exec_cmds) + "\n",
        text=True,
        capture_output=True,
        timeout=timeout,
        cwd=td,
    )
    assert "Fault" not in res.stdout, f"Object execution fault:\n{res.stdout[-1200:]}"
    tw_text = open(tw_path).read() if os.path.exists(tw_path) else ""
    return res.stdout, tw_text


def parse_octal_words(text):
    vals = {}
    for m in re.finditer(r"([0-2][0-7]{4})\s*(?:->)?\s*([0-7]{2})\s+([0-7]{5})\s+([0-7]{5})", text):
        vals[int(m.group(1), 8)] = int(m.group(2) + m.group(3) + m.group(4), 8)
    return vals


def write_tap(path, blocks):
    with open(path, "wb") as f:
        for blk in blocks:
            w = (blk + [0] * BLOCK_WORDS)[:BLOCK_WORDS]
            f.write(struct.pack("<HHBB", 720, 0, 0xa0, 0))
            f.write(bytes((x >> s) & 0o77 for x in w for s in (30, 24, 18, 12, 6, 0)))


def build_library_tape(path):
    """Build a minimal WFUA05-formatted Library Tape for Uniservo 2."""
    lib_blk0 = [0] * BLOCK_WORDS
    lib_blk0[20:24] = [0o010146342501, 0o016624523001, 0o463425010101, 0o262466010101]
    lib_blk1 = [0o463425010101, 0o262466010101] + [0] * (BLOCK_WORDS - 2)
    lib_blk2 = [0, 0o313446300104] + [0] * (BLOCK_WORDS - 2)
    lib_blk3 = [0, 0o656725546650] + [0] * (BLOCK_WORDS - 2)
    lib_blk4 = [0o010146342501] + [0] * (BLOCK_WORDS - 1)
    write_tap(
        path,
        [lib_blk0, lib_blk1, [0] * BLOCK_WORDS, lib_blk2, lib_blk3, lib_blk4, [0o747474747474] * BLOCK_WORDS],
    )


def build_source_tape(uni_path, out_path):
    """Build a labeled UNICODE PROGRAM source tape for Uniservo 3 via uni2tap."""
    subprocess.run(
        [os.path.join(REPO, "uni2tap"), uni_path, out_path],
        check=True,
        cwd=REPO,
    )


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def run_deck(u1_path, deck_name, expected_tokens):
    uni_path = os.path.join(REPO, "examples", "unicode", deck_name)
    with tempfile.TemporaryDirectory() as td:
        shutil.copy(u1_path, os.path.join(td, "u1.tap"))
        build_library_tape(os.path.join(td, "u2.tap"))
        src_tap = os.path.join(td, "u3.tap")
        build_source_tape(uni_path, src_tap)
        src_hash_before = sha256_file(src_tap)
        for fn in ["obj_out.tap", "list_out.tap", "u4.tap", "u5.tap"]:
            open(os.path.join(td, fn), "wb").close()

        subprocess.run(
            [
                os.path.join(REPO, "stpaulasm"),
                os.path.join(REPO, "examples", "use", "comp_service_1103a.use"),
                "-b", "77000", "-D", "IA=77000",
                "-d", os.path.join(td, "md"),
                "-o", os.path.join(td, "cs.lst"),
            ],
            check=True,
            cwd=REPO,
        )

        # Boot from pak 77000; after Tape Merge halts with "PUT 1500 FT. TAPES ON S. 3 AND 4.",
        # unmount the source tape on u3 and mount blank output tapes on u3 and u4.
        cmds = "\n".join([
            "mt 1 u1",
            "mt 2 u2",
            "mt 3 u3",
            "mt 4 u4",
            "mt 5 u5",
            "pak 77000",
            "start",            # Tape Merge (u3 -> u5) -> halt for tape swap
            "ut 3",
            "mt 3 obj_out",
            "ut 4",
            "mt 4 list_out",
            "start",            # Pass I
            "start",            # Pass II (or continue)
            "start",
            "start",
            "start",
            "start",
            "start",
            "start",
            "start",
            "state",
            "tapes",
            "quit",
        ]) + "\n"

        res = subprocess.run(
            [os.path.join(REPO, "atlas"), "-n"],
            input=cmds,
            text=True,
            capture_output=True,
            timeout=20,
            cwd=td,
        )
        assert "Fault" not in res.stdout, f"{deck_name}: unexpected fault:\n{res.stdout[-1200:]}"

        tw_path = os.path.join(td, "tw")
        assert os.path.exists(tw_path), f"{deck_name}: no typewriter output file 'tw'"
        tw = open(tw_path).read()
        for msg in [
            "PROGRAM NOW ON TAPE 5.",
            "PUT 1500 FT. TAPES ON S. 3 AND 4.",
            "PASS I.",
            "PASS II.",
            "PASS III.",
            "PASS IV.",
            "PASS V.",
            "COMPILATION COMPLETED.",
        ]:
            assert msg in tw, f"{deck_name}: missing console message '{msg}'\nTW:\n{tw}"

        src_hash_after = sha256_file(src_tap)
        assert src_hash_after == src_hash_before, f"{deck_name}: source tape u3.tap was modified!"

        obj_path = os.path.join(td, "obj_out.tap")
        obj_size = os.path.getsize(obj_path)
        lst_size = os.path.getsize(os.path.join(td, "list_out.tap"))
        assert obj_size > 0, f"{deck_name}: obj_out.tap is empty"
        assert lst_size > 0, f"{deck_name}: list_out.tap is empty"

        hsp = subprocess.run(
            [os.path.join(REPO, "tap2hsp"), "-o", "-", "-t", "-p", os.path.join(td, "list_out.tap")],
            text=True,
            capture_output=True,
            timeout=5,
            cwd=REPO,
        )
        for tok in expected_tokens:
            assert tok in hsp.stdout, f"{deck_name}: missing '{tok}' in Pass V HSP listing"

        exec_note = verify_execution(td, deck_name, obj_path)
        print(f"  OK {deck_name:<16} obj={obj_size:>6} B  list={lst_size:>6} B  {exec_note}")


def verify_execution(td, deck_name, obj_path):
    """Execute compiled obj_out.tap for runnable decks and verify results."""
    # With --cores 3 (PX 1790 Vol. I p. 199, addr 02555 = 30000), variables
    # and constants allocate downward from the top of Bank 2 (27777).
    if deck_name == "hello.uni":
        out, _ = run_object_tape(td, obj_path, bp_addr="01012", inspect_cmds=["show 27774 27777"])
        vals = parse_octal_words(out)
        assert vals[0o27774] == 0o201600000000, f"X @ 27774: {vals.get(0o27774, 0):012o}"
        assert vals[0o27775] == 0o202700000000, f"Y @ 27775: {vals.get(0o27775, 0):012o}"
        return "exec: X=1.5, Y=3.5 (bank 2: 27774-27775)"

    if deck_name == "hello_hsp.uni":
        _, tw = run_object_tape(
            td, obj_path,
            loader_reloc=("02000", "02064", "02124"),
            extra_tapes=[(4, "hsp_data.tap")],
        )
        assert "END OF RUN" in tw, f"hello_hsp.uni missing END OF RUN:\n{tw}"
        hsp = subprocess.run(
            [os.path.join(REPO, "tap2hsp"), "-o", "-", "-t", "-p", os.path.join(td, "hsp_data.tap")],
            text=True, capture_output=True, timeout=5, cwd=REPO,
        )
        assert "THE VALUE OF X IS" in hsp.stdout and "1.5" in hsp.stdout, f"Bad HSP X:\n{hsp.stdout}"
        assert "THE VALUE OF Y IS" in hsp.stdout and "3.5" in hsp.stdout, f"Bad HSP Y:\n{hsp.stdout}"
        return f"exec: HSP X=1.5, Y=3.5 ({os.path.getsize(os.path.join(td, 'hsp_data.tap'))} B)"

    if deck_name == "mathlib.uni":
        out, _ = run_object_tape(
            td, obj_path,
            loader_reloc=("02000", "02064", "02124"),
            bp_addr="01041",
            inspect_cmds=["show 27765 27772"],
        )
        vals = parse_octal_words(out)
        for label, addr, exp, tol in [
            ("X", 0o27765, 2.0, 1e-9),
            ("S", 0o27766, math.sqrt(2.0), 1e-7),
            ("Z", 0o27767, math.log(2.0), 1e-7),
            ("E", 0o27770, math.exp(1.0), 1e-7),
            ("V", 0o27771, 2.0 ** 3.5, 1e-5),
            ("G", 0o27772, 3.0 ** 4.0, 1e-5),
        ]:
            got = unpack_1103af(vals[addr])
            assert abs(got - exp) <= tol, f"mathlib {label}: got {got}, exp {exp}"
        return "exec: SQRT/LN/EXP/POW verified (bank 2)"

    if deck_name == "fixsub_run.uni":
        out, tw = run_object_tape(td, obj_path, inspect_cmds=["show 27755 27761"])
        assert "IA = 4" in tw and "END OF RUN" in tw, f"fixsub_run.uni bad tw:\n{tw}"
        after = out.split("END OF RUN")[-1]
        vals = parse_octal_words(after)
        assert vals[0o27756] == 4, f"IA @ 27756: {vals.get(0o27756, 0):012o}"
        assert vals[0o27760] == 0o777777777773, f"IB @ 27760: {vals.get(0o27760, 0):012o}"
        assert vals[0o27761] == 0, f"IC @ 27761: {vals.get(0o27761, 0):012o}"
        return "exec: IA=4, IB=-4, IC=0 (bank 2)"

    # matinv_2x2.uni and simplex_run.uni compile with the Sec 18 automatic DATA
    # read-in transfer vector (expecting a formatted DATA tape at runtime);
    # their standalone numeric execution is verified by run_matinv_test.py and
    # run_simplex_test.py.
    return "compile + Pass V verified"


def main():
    decks = [
        ("hello.uni", ["PROGRAM LISTING", "20 16000 00000", "20 24000 00000", "END OF LISTING"]),
        ("hello_hsp.uni", ["PROGRAM LISTING", "END OF LISTING"]),
        ("mathlib.uni", ["PROGRAM LISTING", "SQRT", "FLEXPT", "LN", "EXP", "GENPOW", "VAREXP", "END OF LISTING"]),
        ("matinv_2x2.uni", ["PROGRAM LISTING", "END OF LISTING"]),
        ("fixsub_run.uni", ["PROGRAM LISTING", "END OF LISTING"]),
        ("simplex_run.uni", ["PROGRAM LISTING", "END OF LISTING"]),
    ]
    with tempfile.TemporaryDirectory() as td:
        u1_path = os.path.join(td, "u1.tap")
        subprocess.run(
            ["python3", os.path.join(REPO, "tools", "build_u1_tap.py"), "--cores", "3", "-o", u1_path],
            check=True,
            cwd=REPO,
        )
        print("Running monolithic u1.tap 5-pass compile tests:")
        for deck_name, tokens in decks:
            run_deck(u1_path, deck_name, tokens)
    print("Monolithic 1961 UNICODE Master System Tape (all 5 passes, 6 decks) test passed!")


if __name__ == "__main__":
    main()
