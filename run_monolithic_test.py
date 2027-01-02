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


Z_WORD = 0o747474747474
XS3_SPACE = 0o010101010101
XS3 = {
    " ": 0o01, "0": 0o03, "1": 0o04, "2": 0o05, "3": 0o06, "4": 0o07,
    "5": 0o10, "6": 0o11, "7": 0o12, "8": 0o13, "9": 0o14,
    ",": 0o21, ".": 0o22, ";": 0o23,
    "A": 0o24, "B": 0o25, "C": 0o26, "D": 0o27, "E": 0o30, "F": 0o31,
    "G": 0o32, "H": 0o33, "I": 0o34, "J": 0o44, "K": 0o45, "L": 0o46,
    "M": 0o47, "N": 0o50, "O": 0o51, "P": 0o52, "Q": 0o53, "R": 0o54,
    "S": 0o65, "T": 0o66, "U": 0o67, "V": 0o70, "W": 0o71, "X": 0o72,
    "Y": 0o73, "Z": 0o74, "=": 0o76,
}


def pack_xs3_words(text):
    pad = (-len(text)) % 6
    text = text + (" " * pad)
    words = []
    for i in range(0, len(text), 6):
        w = 0
        for ch in text[i : i + 6]:
            w = (w << 6) | XS3[ch]
        words.append(w)
    return words


def build_index_tape(path, text):
    """Build a PX 1790 Vol. III Init Sec 1 data-index tape (XS3)."""
    z_blk = [Z_WORD] * BLOCK_WORDS
    body = pack_xs3_words(text)
    body_blk = body + [XS3_SPACE] * (BLOCK_WORDS - len(body))
    write_tap(path, [z_blk, body_blk, z_blk])


def build_data_tape(path, var_name, values):
    """Build a PX 1790 Vol. I pp. 102-117 DATA tape for automatic read-in.

    Layout:
      blk 0: [Z, Z, " DATA "]
      blk 1: slot 0 (words 0..19) = [Z, Z, <var_name>, " START"]
             slots 1..5 (words 20,40,60,80,100) = one comma/semicolon-terminated item per 20-word blockette
      blk 2+: continuation blocks (slots 0..5 = up to 6 items per block)
      last:  [Z, Z, " END 0"]
    """
    hdr_blk = [Z_WORD, Z_WORD, 0o012724662401] + [XS3_SPACE] * (BLOCK_WORDS - 3)
    name_word = pack_xs3_words(var_name.rjust(6))[0]
    blocks = [hdr_blk]
    # First data block: slot 0 is header, slots 1..5 carry items 0..4
    first_blk = [XS3_SPACE] * BLOCK_WORDS
    first_blk[0:4] = [Z_WORD, Z_WORD, name_word, 0o016566245466]
    for slot_i, val in enumerate(values[:5]):
        off = 20 * (slot_i + 1)
        ws = pack_xs3_words(val)
        first_blk[off : off + len(ws)] = ws
    blocks.append(first_blk)
    # Continuation blocks: slots 0..5 carry up to 6 items each
    rest = values[5:]
    for base in range(0, len(rest), 6):
        cblk = [XS3_SPACE] * BLOCK_WORDS
        for slot_i, val in enumerate(rest[base : base + 6]):
            off = 20 * slot_i
            ws = pack_xs3_words(val)
            cblk[off : off + len(ws)] = ws
        blocks.append(cblk)
    end_blk = [Z_WORD, Z_WORD, 0o013050270151] + [XS3_SPACE] * (BLOCK_WORDS - 3)
    blocks.append(end_blk)
    write_tap(path, blocks)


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

    if deck_name == "matinv_2x2.uni":
        return _verify_matinv_exec(td, obj_path)

    if deck_name == "matinv_10x10.uni":
        return _verify_matinv10_exec(td, obj_path)

    if deck_name == "simplex_run.uni":
        return _verify_simplex_exec(td, obj_path)

    return "compile + Pass V verified"


def _invert_matrix(A):
    n = len(A)
    M = [row[:] + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(A)]
    for i in range(n):
        piv = M[i][i]
        for j in range(2 * n):
            M[i][j] /= piv
        for r in range(n):
            if r != i:
                f = M[r][i]
                for j in range(2 * n):
                    M[r][j] -= f * M[i][j]
    return [row[n:] for row in M]


def _verify_matinv10_exec(td, obj_path):
    """Execute 10x10 matinv_10x10.uni through Init Sec 1 -> LD01500 -> Init Sec 2 (multi-block DATA)."""
    N = 10
    A = [[4.0 if i == j else (1.0 if abs(i - j) == 1 else 0.0) for j in range(N)] for i in range(N)]
    C_exp = _invert_matrix(A)
    flat_vals = [
        f"{A[i][j]:.1f}{';' if (i == N - 1 and j == N - 1) else ','}"
        for i in range(N) for j in range(N)
    ]
    ldr_lst = os.path.join(td, "mi10_ldr.lst")
    th_lst = os.path.join(td, "mi10_th.lst")
    subprocess.run(
        [os.path.join(REPO, "stpaulasm"), os.path.join(REPO, "examples", "use", "obj_loader_1103a.use"), "-o", ldr_lst],
        check=True, cwd=REPO, capture_output=True,
    )
    subprocess.run(
        [os.path.join(REPO, "stpaulasm"), os.path.join(REPO, "examples", "use", "tape_handler_1103a.use"),
         "-b", "210", "-D", "IA=00000", "-o", th_lst],
        check=True, cwd=REPO, capture_output=True,
    )
    build_index_tape(os.path.join(td, "idx2_10.tap"), " INPUT, TAPE 2, A, END. ")
    build_data_tape(os.path.join(td, "data2_10.tap"), "A", flat_vals)
    hsp_path = os.path.join(td, "matinv10_hsp.tap")
    open(hsp_path, "wb").close()
    tw_path = os.path.join(td, "tw")
    if os.path.exists(tw_path):
        os.remove(tw_path)
    exec_cmds = load_lst_cmds(th_lst) + load_lst_cmds(ldr_lst) + [
        "mj 1 1",
        f"mt 1 {os.path.basename(obj_path)}",
        "mt 2 idx2_10",
        "mt 4 matinv10_hsp",
        "pak 77300",
        "run 500000",
        "ut 2",
        "mt 2 data2_10",
        "run 5000000",
        "quit",
    ]
    res = subprocess.run(
        [os.path.join(REPO, "atlas"), "-n"],
        input="\n".join(exec_cmds) + "\n",
        text=True, capture_output=True, timeout=20, cwd=td,
    )
    assert "Fault" not in res.stdout, f"matinv_10x10.uni fault:\n{res.stdout[-1200:]}"
    tw = open(tw_path).read() if os.path.exists(tw_path) else ""
    for msg in ["INDEX OK", "DATA TAPE NOT MOUNTED ON SERVOS  2", "E =", "END OF RUN"]:
        assert msg in tw, f"matinv_10x10.uni missing '{msg}':\n{tw}"
    hsp = subprocess.run(
        [os.path.join(REPO, "tap2hsp"), "-o", "-", "-t", "-p", hsp_path],
        text=True, capture_output=True, timeout=5, cwd=REPO,
    )
    in_c = False
    parsed_c = {}
    for line in hsp.stdout.splitlines():
        if "C(I,K)" in line:
            in_c = True
            continue
        if in_c:
            m = re.match(r"\s*([+-]?\d+\.\d*|\d+)\s*(?:[eE]\s*([+-]?\d+))?\s+(\d+)\s+(\d+)\s*$", line)
            if m:
                num = float(m.group(1))
                if m.group(2) is not None:
                    num *= 10.0 ** int(m.group(2))
                parsed_c[(int(m.group(3)), int(m.group(4)))] = num
    assert len(parsed_c) == 100, f"matinv_10x10.uni parsed {len(parsed_c)}/100 C(I,K) entries"
    max_err = max(abs(parsed_c[(i, j)] - C_exp[i][j]) for i in range(N) for j in range(N))
    assert max_err < 1e-6, f"matinv_10x10.uni max error {max_err:.3e}"
    return f"exec: 100/100 C=A^-1 (max err {max_err:.2e}), HSP ({os.path.getsize(hsp_path)} B)"


def _encode_simplex_data_blocks(vals):
    """Encode floats into 120-word Excess-3 blocks (space-separated, ',' at end)."""
    blockettes = []
    cur = []
    for idx, v in enumerate(vals):
        s = f"{int(round(v))}" if abs(v - round(v)) < 1e-9 else f"{v:.6g}"
        tok = [XS3[c] for c in s]
        sep = 0o21 if (idx == len(vals) - 1) else 0o01
        if len(cur) + len(tok) + 1 > 120:
            cur.extend([0o01] * (120 - len(cur)))
            blockettes.append(cur)
            cur = []
        cur.extend(tok)
        cur.append(sep)
    if cur:
        cur.extend([0o01] * (120 - len(cur)))
        blockettes.append(cur)
    while len(blockettes) % 6 != 0:
        blockettes.append([0o01] * 120)
    blocks = []
    for b in range(0, len(blockettes), 6):
        chars = [c for blkt in blockettes[b : b + 6] for c in blkt]
        blocks.append([sum((chars[i + k] << (30 - 6 * k)) for k in range(6)) for i in range(0, 720, 6)])
    return blocks


def _simplex_sentinel(syn_str, first=True):
    blk = [XS3_SPACE] * BLOCK_WORDS
    blk[0] = Z_WORD
    blk[1] = Z_WORD
    blk[2] = pack_xs3_words(syn_str.rjust(6))[0]
    blk[3] = 0o016566245466 if first else 0
    return blk


def _verify_simplex_exec(td, obj_path):
    """Execute simplex_run.uni through Init Sec 1 -> LD01500 -> Init Sec 2 -> full LP."""
    LF, LG = 7, 16
    X = [[0.0] * (LG + 1) for _ in range(LF + 1)]
    for i in range(1, LG + 1):
        X[0][i] = float(i)
    rows = [
        (4.0,  {1: 1.0, 3: 1.0}),
        (12.0, {2: 2.0, 4: 1.0}),
        (18.0, {1: 3.0, 2: 2.0, 5: 1.0}),
        (10.0, {6: 1.0}),
        (10.0, {7: 1.0}),
        (10.0, {8: 1.0}),
        (10.0, {9: 1.0}),
    ]
    for j, (rhs, coeffs) in enumerate(rows, start=1):
        X[j][0] = rhs
        for col, val in coeffs.items():
            X[j][col] = val

    X_flat = [X[j][i] for j in range(LF + 1) for i in range(LG + 1)]
    C = [0.0] * (LG + 1)
    C[1], C[2] = 3.0, 5.0
    PSI = [0.0] * (LF + 1)
    P = [0.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]

    data_blks = [[Z_WORD, Z_WORD, 0o012724662401] + [XS3_SPACE] * (BLOCK_WORDS - 3)]
    data_blks.append(_simplex_sentinel("X"))
    data_blks.extend(_encode_simplex_data_blocks(X_flat))
    data_blks.append(_simplex_sentinel("C"))
    data_blks.extend(_encode_simplex_data_blocks(C))
    data_blks.append(_simplex_sentinel("PSI"))
    data_blks.extend(_encode_simplex_data_blocks(PSI))
    data_blks.append(_simplex_sentinel("P"))
    data_blks.extend(_encode_simplex_data_blocks(P))
    for idx, (rhs, coeffs) in enumerate(rows):
        A = [0.0] * (LG + 1)
        A[0] = rhs
        for col, val in coeffs.items():
            A[col] = val
        data_blks.append(_simplex_sentinel("A", first=(idx == 0)))
        data_blks.extend(_encode_simplex_data_blocks(A))
    data_blks.append([Z_WORD, Z_WORD, 0o013050270151] + [XS3_SPACE] * (BLOCK_WORDS - 3))
    write_tap(os.path.join(td, "spx_data4.tap"), data_blks)
    build_index_tape(os.path.join(td, "spx_idx2.tap"), " INPUT, TAPE 4, X, C, PSI, P, A, END. ")
    hsp_path = os.path.join(td, "spx_data3.tap")
    open(hsp_path, "wb").close()

    ldr_lst = os.path.join(td, "spx_ldr.lst")
    th_lst = os.path.join(td, "spx_th.lst")
    subprocess.run(
        [os.path.join(REPO, "stpaulasm"), os.path.join(REPO, "examples", "use", "obj_loader_1103a.use"), "-o", ldr_lst],
        check=True, cwd=REPO, capture_output=True,
    )
    subprocess.run(
        [os.path.join(REPO, "stpaulasm"), os.path.join(REPO, "examples", "use", "tape_handler_1103a.use"),
         "-b", "210", "-D", "IA=00000", "-o", th_lst],
        check=True, cwd=REPO, capture_output=True,
    )
    tw_path = os.path.join(td, "tw")
    if os.path.exists(tw_path):
        os.remove(tw_path)

    exec_cmds = load_lst_cmds(th_lst) + load_lst_cmds(ldr_lst) + [
        "mj 1 1",
        f"mt 1 {os.path.basename(obj_path)}",
        "mt 2 spx_idx2",
        "mt 3 spx_data3",
        "mt 4 spx_data4",
        "pak 77300",
        "run 5000000",
        "quit",
    ]
    res = subprocess.run(
        [os.path.join(REPO, "atlas"), "-n"],
        input="\n".join(exec_cmds) + "\n",
        text=True, capture_output=True, timeout=20, cwd=td,
    )
    assert "Fault" not in res.stdout, f"simplex_run.uni fault:\n{res.stdout[-1200:]}"
    tw = open(tw_path).read() if os.path.exists(tw_path) else ""
    for expected in ["INDEX OK", "K = 2", "MR = 2", "K = 1", "MR = 3", "C(0) = 36.", "X(0,0) = 3.", "END OF RUN"]:
        assert expected in tw, f"simplex_run.uni missing {expected!r}:\n{tw}"

    hsp = subprocess.run(
        [os.path.join(REPO, "tap2hsp"), "-o", "-", "-t", "-p", hsp_path],
        text=True, capture_output=True, timeout=5, cwd=REPO,
    )
    out = hsp.stdout
    for sec in ["VARIABLES IN BASIS", "DELTA", "FINAL TABLEAU", "VALUES OF VARIABLES", "BACK SOLUTION", "PROFIT FUNCTION", "CYCLE COUNT"]:
        assert sec in out, f"simplex_run.uni missing HSP section {sec!r}"
    back_sol = out.split("BACK SOLUTION")[1].split("PROFIT FUNCTION")[0]
    assert back_sol.count(" 0. ") == 7, f"Expected 7 zero deviations:\n{back_sol}"
    vals_sec = out.split("VALUES OF VARIABLES")[1].split("BACK SOLUTION")[0]
    assert "2.                             1" in vals_sec and "6.                             2" in vals_sec
    profit_sec = out.split("PROFIT FUNCTION")[1].split("CYCLE COUNT")[0]
    assert "36." in profit_sec
    cycle_sec = out.split("CYCLE COUNT")[1]
    assert "3." in cycle_sec
    return f"exec: Z=36, x1=2, x2=6, 7x0 back-sol, HSP ({os.path.getsize(hsp_path)} B)"


def _verify_matinv_exec(td, obj_path):
    """Execute matinv_2x2.uni through Init Sec 1 -> LD01500 -> Init Sec 2 (IN..CF52)."""
    ldr_lst = os.path.join(td, "mi_ldr.lst")
    th_lst = os.path.join(td, "mi_th.lst")
    subprocess.run(
        [os.path.join(REPO, "stpaulasm"), os.path.join(REPO, "examples", "use", "obj_loader_1103a.use"), "-o", ldr_lst],
        check=True, cwd=REPO, capture_output=True,
    )
    subprocess.run(
        [os.path.join(REPO, "stpaulasm"), os.path.join(REPO, "examples", "use", "tape_handler_1103a.use"),
         "-b", "210", "-D", "IA=00000", "-o", th_lst],
        check=True, cwd=REPO, capture_output=True,
    )
    build_index_tape(os.path.join(td, "idx2.tap"), " INPUT, TAPE 2, A, END. ")
    build_data_tape(os.path.join(td, "data2.tap"), "A", ["4.0,", "7.0,", "2.0,", "6.0;"])
    hsp_path = os.path.join(td, "matinv_hsp.tap")
    open(hsp_path, "wb").close()
    tw_path = os.path.join(td, "tw")
    if os.path.exists(tw_path):
        os.remove(tw_path)
    exec_cmds = load_lst_cmds(th_lst) + load_lst_cmds(ldr_lst) + [
        "mj 1 1",
        f"mt 1 {os.path.basename(obj_path)}",
        "mt 2 idx2",
        "mt 4 matinv_hsp",
        "pak 77300",
        "run 200000",     # Init Sec 1 checks index, halts for DATA tape swap on Servo 2
        "ut 2",
        "mt 2 data2",
        "run 200000",     # Init Sec 2 (IN..CF52) loads A, executes matinv_2x2
        "fshow 03407 03416",
        "quit",
    ]
    res = subprocess.run(
        [os.path.join(REPO, "atlas"), "-n"],
        input="\n".join(exec_cmds) + "\n",
        text=True, capture_output=True, timeout=10, cwd=td,
    )
    assert "Fault" not in res.stdout, f"matinv_2x2.uni fault:\n{res.stdout[-1200:]}"
    tw = open(tw_path).read() if os.path.exists(tw_path) else ""
    for msg in ["INDEX OK", "DATA TAPE NOT MOUNTED ON SERVOS  2", "E =", "END OF RUN"]:
        assert msg in tw, f"matinv_2x2.uni missing '{msg}':\n{tw}"
    vals = parse_octal_words(res.stdout)
    for label, addr, exp, tol in [
        ("A00", 0o03407, 4.0, 1e-9), ("A01", 0o03410, 7.0, 1e-9),
        ("A10", 0o03411, 2.0, 1e-9), ("A11", 0o03412, 6.0, 1e-9),
        ("C00", 0o03413, 0.6, 1e-6), ("C01", 0o03414, -0.7, 1e-6),
        ("C10", 0o03415, -0.2, 1e-6), ("C11", 0o03416, 0.4, 1e-6),
    ]:
        got = unpack_1103af(vals[addr])
        assert abs(got - exp) <= tol, f"matinv_2x2 {label} @ {addr:05o}: got {got}, exp {exp}"
    hsp = subprocess.run(
        [os.path.join(REPO, "tap2hsp"), "-o", "-", "-t", "-p", hsp_path],
        text=True, capture_output=True, timeout=5, cwd=REPO,
    )
    assert "A(I,J)" in hsp.stdout and "C(I,K)" in hsp.stdout, f"Bad matinv HSP:\n{hsp.stdout}"
    return f"exec: Init Sec 1/2 DATA, C=A^-1, HSP ({os.path.getsize(hsp_path)} B)"


def main():
    decks = [
        ("hello.uni", ["PROGRAM LISTING", "20 16000 00000", "20 24000 00000", "END OF LISTING"]),
        ("hello_hsp.uni", ["PROGRAM LISTING", "END OF LISTING"]),
        ("mathlib.uni", ["PROGRAM LISTING", "SQRT", "FLEXPT", "LN", "EXP", "GENPOW", "VAREXP", "END OF LISTING"]),
        ("matinv_2x2.uni", ["PROGRAM LISTING", "END OF LISTING"]),
        ("matinv_10x10.uni", ["PROGRAM LISTING", "END OF LISTING"]),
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
    print("Monolithic 1961 UNICODE Master System Tape (all 5 passes, 7 decks) test passed!")


if __name__ == "__main__":
    main()
