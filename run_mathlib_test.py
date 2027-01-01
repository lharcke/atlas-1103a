#!/usr/bin/env python3
"""End-to-end 4-pass 1961 UNICODE Permanent Library math test (mathlib.uni).

Compiles examples/unicode/mathlib.uni (START, X=2.0, S=SQRT X, Z=LN X,
E=EXP 1.0, V=X POW 3.5, G=3.0 POW 4.0, END) through Pass I -> Pass II ->
Pass IIIa -> Pass IIIb -> Pass IV, automatically linking and relocating the
Permanent Library routines (FLEXPT, GENPOW, VAREXP, LN, EXP, SQRT), then
loads and executes the resulting Object Program on ./atlas via a cleanly
relocated copy of obj_loader_1103a.use (LD02000/LE02064/LT02124, above the
01000-01565 compiled segment).
"""
import math
import os
import re
import shutil
import struct
import subprocess


def run(cmd):
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if res.returncode != 0 or "Error" in res.stderr or "Warning" in res.stderr:
        raise RuntimeError(f"Command failed: {cmd}\n{res.stdout}\n{res.stderr}")
    return res


def read_drum(path="pass1_md"):
    with open(path, "rb") as f:
        return list(struct.unpack("<16384Q", f.read()))


def write_tap(path, blocks):
    with open(path, "wb") as f:
        for blk in blocks:
            w = (blk + [0] * 120)[:120]
            f.write(struct.pack("<HHBB", 720, 0, 0xa0, 0))
            f.write(bytes((x >> s) & 0o77 for x in w for s in (30, 24, 18, 12, 6, 0)))


def read_tap_blocks(path):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return []
    blocks = []
    with open(path, "rb") as f:
        while True:
            hdr = f.read(6)
            if len(hdr) < 6:
                break
            sz, _, flag, _ = struct.unpack("<HHBB", hdr)
            rec = f.read(sz)
            if flag == 0xa0:
                words = []
                for i in range(0, len(rec), 6):
                    val = 0
                    for k, b in enumerate(rec[i : i + 6]):
                        val |= (b & 0o77) << (30 - 6 * k)
                    words.append(val)
                blocks.append(words)
    return blocks


def read_tap_words(path):
    out = []
    for blk in read_tap_blocks(path):
        out.extend(blk)
    return out


def load_lst_into_mem(lst_path, mem_arr, lo=0, hi=0o40000):
    with open(lst_path) as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 4 and len(parts[0]) == 5 and all(c in "01234567" for c in parts[0]):
                if len(parts[1]) == 2 and len(parts[2]) == 5 and len(parts[3]) == 5:
                    try:
                        addr = int(parts[0], 8)
                        op = int(parts[1], 8)
                        u = int(parts[2], 8)
                        v = int(parts[3], 8)
                        if lo <= addr < hi:
                            mem_arr[addr] = ((op & 0o77) << 30) | ((u & 0o77777) << 15) | (v & 0o77777)
                    except ValueError:
                        pass


def unpack_1103af(w):
    w &= (1 << 36) - 1
    if w == 0 or w == (1 << 36) - 1:
        return 0.0
    neg = bool(w & (1 << 35))
    c = w ^ ((1 << 36) - 1) if neg else w
    return (-1.0 if neg else 1.0) * ((c & ((1 << 27) - 1)) / (1 << 27)) * (2.0 ** (((c >> 27) & 0o377) - 128))


TMP_FILES = [
    "pass1_md",
    "pass2_md",
    "u1.tap",
    "u1_pass2.tap",
    "u1_pass3a.tap",
    "u1_pass3b.tap",
    "u1_pass4.tap",
    "u2.tap",
    "u3.tap",
    "u4.tap",
    "u5.tap",
    "u5_work.tap",
    "obj.tap",
    "obj_loader_reloc.use",
    "loader.lst",
    "tw",
    "p1_tmp.lst",
    "md",
]

for fn in TMP_FILES:
    if os.path.exists(fn):
        os.remove(fn)

try:
    # 1. Assemble Pass I Monitor, Drum Error Tables, and Pass I Overlays
    run("./stpaulasm examples/use/comp_service_1103a.use -b 77000 -D IA=77000 -d pass1_md -o p1_tmp.lst")
    run("./stpaulasm examples/use/trans_errors_1103a.use -b 50333 -d pass1_md -o p1_tmp.lst")
    run("./stpaulasm examples/use/pass1_ln_1103a.use -b 2037 -d pass1_md -o p1_tmp.lst")
    run("./stpaulasm examples/use/print_text_1103a.use -d pass1_md -o p1_tmp.lst")

    overlays = [
        ("compute_str_1103a.use", "4400", "51075"),
        ("read_str_1103a.use",    "4400", "53350"),
        ("type_str_1103a.use",    "4400", "53573"),
        ("list_str_1103a.use",    "4000", "55013"),
        ("print_str_1103a.use",   "4400", "60766"),
        ("if_str_1103a.use",      "4417", "61236"),
        ("vary_str_1103a.use",    "4400", "63661"),
        ("resume_str_1103a.use",  "4400", "66325"),
        ("jump_str_1103a.use",    "4700", "66414"),
        ("stop_str_1103a.use",    "4400", "66560"),
        ("eot_str_1103a.use",     "4400", "66610"),
        ("exit_str_1103a.use",    "4400", "67035"),
        ("start_str_1103a.use",   "4400", "67107"),
        ("eq_trans_1103a.use",    "4000", "67154"),
        ("pseudo_op_1103a.use",   "4400", "74530"),
    ]
    for src, b_oct, d_oct in overlays:
        run(f"./stpaulasm examples/use/{src} -b {b_oct} --drum-load {d_oct} -d pass1_md -o p1_tmp.lst")

    run("./stpaulasm examples/use/trans_setup_1103a.use -b 7230 -t tmp_setup.tap -o p1_tmp.lst")
    setup_words = read_tap_words("tmp_setup.tap")
    os.remove("tmp_setup.tap")

    core_mem = [0] * 0o4000
    for cmd in [
        "./stpaulasm examples/use/trans_subs_1103a.use -b 714 -o p1_tmp.lst",
        "./stpaulasm examples/use/tape_handler_1103a.use -b 21 -D IA=00000 -o p1_tmp.lst",
        "./stpaulasm examples/use/print_text_1103a.use -b 421 -o p1_tmp.lst",
        "./stpaulasm examples/use/trans_conv_1103a.use -b 2350 -o p1_tmp.lst",
        "./stpaulasm examples/use/pass1_ln_1103a.use -b 2037 -o p1_tmp.lst",
    ]:
        run(cmd)
        load_lst_into_mem("p1_tmp.lst", core_mem, 0, 0o4000)
    subs_words = core_mem[0o21 : 0o3317]

    run("./stpaulasm examples/use/dim1_trans_1103a.use -b 4400 -t tmp_dim1.tap -o p1_tmp.lst")
    run("./stpaulasm examples/use/dim2_trans_1103a.use -b 5075 -t tmp_dim2.tap -o p1_tmp.lst")
    dim1_words = read_tap_words("tmp_dim1.tap")
    dim2_words = read_tap_words("tmp_dim2.tap")
    os.remove("tmp_dim1.tap")
    os.remove("tmp_dim2.tap")

    u1_blocks = []
    blk0 = (setup_words[:120] + [0] * 120)[:120]
    blk0[2:6] = [0o675034265127, 0o307765736566, 0o304777662452, 0o307777777777]
    u1_blocks.append(blk0)
    u1_blocks.append((setup_words[120:] + [0] * 120)[:120])

    drum1 = read_drum("pass1_md")
    d_start = 0o50333 - 0o40000
    for b in range(90):
        u1_blocks.append(drum1[d_start + b * 120 : d_start + (b + 1) * 120])
    u1_blocks.append(drum1[d_start + 90 * 120 : d_start + 90 * 120 + 117] + [0] * 3)
    u1_blocks.append(drum1[1:65] + [0] * 56)
    for b in range(15):
        u1_blocks.append((subs_words[b * 120 : (b + 1) * 120] + [0] * 120)[:120])
    dim_image = (dim1_words + [0] * (0o5075 - 0o4400))[: (0o5075 - 0o4400)] + dim2_words
    for b in range(5):
        u1_blocks.append((dim_image[b * 120 : (b + 1) * 120] + [0] * 120)[:120])
    u1_blocks.append([0] * 120)
    write_tap("u1.tap", u1_blocks)

    # 2. Build Pass II System Tape (u1_pass2.tap — all 18 generators, 50212..64731)
    for src, b_oct, d_oct in [
        ("start_gen_1103a.use",     "2512", "50212"),
        ("jump_gen_1103a.use",      "2512", "50242"),
        ("if_gen_1103a.use",        "2512", "50275"),
        ("print_gen_1103a.use",     "2512", "51260"),
        ("compute_gen_1103a.use",   "2512", "51367"),
        ("vary_gen_1103a.use",      "2512", "52140"),
        ("resume_gen_1103a.use",    "2512", "53126"),
        ("exit_gen_1103a.use",      "2512", "53322"),
        ("type_gen_1103a.use",      "2512", "53356"),
        ("list_gen_1103a.use",      "2512", "54136"),
        ("read_gen_1103a.use",      "2512", "54617"),
        ("stop_gen_1103a.use",      "2512", "55247"),
        ("dim_gen_1103a.use",       "2512", "55674"),
        ("pseudo_op_gen_1103a.use", "2512", "55747"),
        ("eot_gen_1103a.use",       "2512", "55773"),
        ("eq_gen1_1103a.use",       "2512", "56475"),
        ("eq_gen2_1103a.use",       "2512", "57307"),
        ("eq_gen3_1103a.use",       "2512", "62113"),
    ]:
        run(f"./stpaulasm examples/use/{src} -b {b_oct} --drum-load {d_oct} -d pass2_md -o p1_tmp.lst")

    run("./stpaulasm examples/use/gen_setup_1103a.use -b 7230 -t tmp_gsetup.tap -o p1_tmp.lst")
    gsetup_words = read_tap_words("tmp_gsetup.tap")
    os.remove("tmp_gsetup.tap")

    p2_core = [0] * 0o4000
    run("./stpaulasm examples/use/gen_subs_1103a.use -b 537 -o p1_tmp.lst")
    load_lst_into_mem("p1_tmp.lst", p2_core, 0, 0o4000)
    gsubs_words = p2_core[0o537 : 0o2057]

    u1_p2_blocks = [(gsetup_words[:120] + [0] * 120)[:120]]
    drum2 = read_drum("pass2_md")
    cj_start = 0o50212 - 0o40000
    for b in range(54):
        u1_p2_blocks.append(drum2[cj_start + b * 120 : cj_start + (b + 1) * 120])
    for b in range(6):
        u1_p2_blocks.append((gsubs_words[b * 120 : (b + 1) * 120] + [0] * 120)[:120])
    write_tap("u1_pass2.tap", u1_p2_blocks)

    # 3. Assemble Pass III/IV & Permanent Library Catalog, Op File I, and 6 routines
    def assemble_slice(cmds, start_oct, end_oct):
        m = [0] * 0o10000
        for c in cmds:
            run(c)
            load_lst_into_mem("p1_tmp.lst", m, 0, 0o10000)
        return m[start_oct:end_oct]

    seg_setup_w = assemble_slice(["./stpaulasm examples/use/seg_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
    seg_main_w = assemble_slice(
        [
            "./stpaulasm examples/use/seg1_1103a.use -b 674 -o p1_tmp.lst",
            "./stpaulasm examples/use/seg2_1103a.use -b 1373 -o p1_tmp.lst",
        ],
        0o674,
        0o674 + 9 * 120,
    )
    alloc_setup_w = assemble_slice(["./stpaulasm examples/use/alloc_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
    alloc_main_w = assemble_slice(["./stpaulasm examples/use/alloc_1103a.use -b 674 -o p1_tmp.lst"], 0o674, 0o674 + 7 * 120)
    alloc_main_w[0o2242 - 0o674] = 0o004620200000
    alloc_main_w[0o2243 - 0o674] = 0o000470400000
    proc_setup_w = assemble_slice(["./stpaulasm examples/use/proc_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
    proc_main_w = assemble_slice(["./stpaulasm examples/use/proc_1103a.use -b 653 -o p1_tmp.lst"], 0o653, 0o653 + 6 * 120)

    run("./stpaulasm examples/use/lib_catalog_1103a.use -t tmp_cat.tap -o p1_tmp.lst")
    cat_words = read_tap_words("tmp_cat.tap")
    os.remove("tmp_cat.tap")
    run("./stpaulasm examples/use/lib_opfile1_1103a.use -t tmp_opf.tap -o p1_tmp.lst")
    opf_words = read_tap_words("tmp_opf.tap")
    os.remove("tmp_opf.tap")
    Z = 0o747474747474
    opf_blk = (opf_words[:36] + [Z] * 120)[:120]

    perm_lib_blocks = []
    for name in [
        "flexpt", "genpow", "varexp", "ln", "exp", "sqrt",
        "fpprint", "inner_list", "inner_read", "intprint",
    ]:
        run(f"./stpaulasm examples/use/lib_{name}_1103a.use -t tmp_lib.tap -o p1_tmp.lst")
        ws = read_tap_words("tmp_lib.tap")
        os.remove("tmp_lib.tap")
        for i in range(0, len(ws), 120):
            perm_lib_blocks.append(ws[i : i + 120])
    perm_lib_blocks.append([0o305027015131, 0o013050665473] + [Z] * 118)

    # In PX 1790, Permanent ("Fixed") Library Op File I follows seg2 on u1_pass3a.tap,
    # and Permanent Library routine bodies follow proc_main on u1_pass4.tap.
    write_tap("u1_pass3a.tap", [seg_setup_w] + [seg_main_w[b * 120 : (b + 1) * 120] for b in range(9)] + [opf_blk])
    write_tap("u1_pass3b.tap", [alloc_setup_w] + [alloc_main_w[b * 120 : (b + 1) * 120] for b in range(7)])
    write_tap("u1_pass4.tap", [proc_setup_w] + [proc_main_w[b * 120 : (b + 1) * 120] for b in range(6)] + perm_lib_blocks)

    # 4. Build u2.tap in WFUA05 format (PX 1790 Vol. I pp. 49-64)
    blk0 = [Z] * 120
    blk0[20] = 0o010146342501  # "  LIB "
    blk0[21] = 0o016624523001  # " TAPE "
    blk1 = [Z] * 120
    blk1[0] = 0o463425010101   # "LIB   "
    blk1[1] = 0o262466010101   # "CAT   "
    blk1[2] = cat_words[0]     # 0o24
    blk2 = (cat_words[1 : 1 + cat_words[0]] + [Z] * 120)[:120]
    blk3 = [Z] * 120
    blk3[0] = 0o010101515201   # "   OP "
    blk3[1] = 0o313446300104   # "FILE 1"
    blk3[2] = 0o36
    blk4 = (opf_words[:36] + [Z] * 120)[:120]
    blk5 = [Z] * 120
    blk5[0] = 0o010146342501   # "  LIB "
    blk5[1] = 0o656725546650   # "SUBROU"
    blk6 = [0o305027015131, 0o013050665473] + [Z] * 118
    write_tap("u2.tap", [blk0, blk1, blk2, blk3, blk4, blk5, blk6])

    # 5. Pack mathlib.uni and run Passes I -> II -> IIIa -> IIIb -> IV
    run("./uni2tap examples/unicode/mathlib.uni u5.tap")

    shutil.copy("pass1_md", "md")
    cmds = (
        "mt 1 u1\nmt 2 u2\nmt 3 u3\nmt 5 u5\n"
        "bp 04400\npak 77000\nstart\nstart\n"
        "ut 1\nmt 1 u1_pass2\nut 5\nmt 5 u5_work\nmt 4 u4\n"
        "start\n"
        "ut 1\nmt 1 u1_pass3a\nbp 77010\n"
        "start\nstart\n"
        "ut 1\nmt 1 u1_pass3b\n"
        "02242 004620200000\n02243 000470400000\n"
        "start\n"
        "ut 1\nmt 1 u1_pass4\n"
        "start\n"
        "state\nquit\n"
    )
    res = subprocess.run(["./atlas"], timeout=15, input=cmds, text=True, capture_output=True)
    assert "Fault" not in res.stdout, f"Unexpected fault during compilation:\n{res.stdout[-1500:]}"

    u5_blks = read_tap_blocks("u5_work.tap")
    assert len(u5_blks) == 18, f"Expected 18 blocks on u5_work.tap, got {len(u5_blks)}"
    assert u5_blks[13][0] == 0o313446300106, f"Missing FILE 3 sentinel: {oct(u5_blks[13][0])}"

    u3_blks = read_tap_blocks("u3.tap")
    assert len(u3_blks) == 15, f"Expected 15 blocks on u3.tap, got {len(u3_blks)}"
    seg_hdr = u3_blks[8][0:7]
    assert seg_hdr[0] == 0o653032473050 and seg_hdr[1] == 0o660101010101, "Missing SEGMENT header in Pass IV output"
    assert seg_hdr[6] == 0o370156601564, f"Unexpected segment tail descriptor: {oct(seg_hdr[6])}"

    code_len = (seg_hdr[6] >> 15) & 0o77777
    code_len -= 0o01000
    assert code_len == 0o566, f"Expected 0566 octal words of linked code, got {oct(code_len)}"
    compiled_code = (u3_blks[9] + u3_blks[10] + u3_blks[11] + u3_blks[12])[:code_len]
    const_pool = u5_blks[8][:5]
    assert const_pool == [
        0o202400000000,  # 2.0
        0o201400000000,  # 1.0
        0o202700000000,  # 3.5
        0o202600000000,  # 3.0
        0o203400000000,  # 4.0
    ], f"Unexpected constant pool: {[oct(x) for x in const_pool]}"

    # 6. Build obj.tap and execute via relocated obj_loader_1103a.use (LD02000/LE02064/LT02124)
    # Stock obj_loader_1103a.use sits at 01500-01663, which overlaps mathlib's 01000-01565 segment.
    with open("examples/use/obj_loader_1103a.use") as f:
        loader_src = f.read()
    loader_src = (
        loader_src
        .replace("RE LD01500", "RE LD02000")
        .replace("RE LE01564", "RE LE02064")
        .replace("RE LT01624", "RE LT02124")
    )
    with open("obj_loader_reloc.use", "w") as f:
        f.write(loader_src)
    run("./stpaulasm obj_loader_reloc.use -b 77300 -o loader.lst")
    loader_cmds = []
    with open("loader.lst") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 4 and len(parts[0]) == 5 and all(c in "01234567" for c in parts[0]):
                if len(parts[1]) == 2 and len(parts[2]) == 5 and len(parts[3]) == 5:
                    loader_cmds.append(f"{parts[0]} {parts[1]}{parts[2]}{parts[3]}")

    obj_blks = []
    obj_blk0 = [0] * 120
    obj_blk0[20:24] = [0o675034265127, 0o300151254430, 0o266601525451, 0o325424472201]
    obj_blks.append(obj_blk0)

    const_blk = [0] * 120
    const_blk[0] = (len(const_pool) << 15) | 0o07773
    const_blk[1 : 1 + len(const_pool)] = const_pool
    obj_blks.append(const_blk)

    pos = 0
    while pos < len(compiled_code):
        chunk = compiled_code[pos : pos + 119]
        b = [0] * 120
        b[0] = (len(chunk) << 15) | (0o01000 + pos)
        b[1 : 1 + len(chunk)] = chunk
        obj_blks.append(b)
        pos += len(chunk)

    tv_blk = [0] * 120
    tv_blk[0] = 0o000000001001
    obj_blks.append(tv_blk)
    write_tap("obj.tap", obj_blks)

    exec_cmds = (
        "\n".join(loader_cmds) + "\n"
        "mt 1 obj\nbp 01041\npak 77300\nstart\npak 07765\nstate\npak 07770\nstate\nquit\n"
    )
    exec_res = subprocess.run(["./atlas"], input=exec_cmds, text=True, capture_output=True, timeout=10)
    assert "breakpoint at addr: 01041" in exec_res.stdout, (
        f"Compiled mathlib.uni did not reach END breakpoint 01041:\n{exec_res.stdout[-1200:]}"
    )

    vals = {}
    for m in re.finditer(r"(077[67][0-7])\s*(?:->)?\s*([0-7]{2})\s+([0-7]{5})\s+([0-7]{5})", exec_res.stdout):
        vals[int(m.group(1), 8)] = int(m.group(2) + m.group(3) + m.group(4), 8)

    checks = [
        ("X = 2.0",         0o07765, 2.0,            1e-9),
        ("S = SQRT X",      0o07766, math.sqrt(2.0), 1e-7),
        ("Z = LN X",        0o07767, math.log(2.0),  1e-7),
        ("E = EXP 1.0",     0o07770, math.exp(1.0),  1e-7),
        ("V = X POW 3.5",   0o07771, 2.0 ** 3.5,     1e-5),
        ("G = 3.0 POW 4.0", 0o07772, 3.0 ** 4.0,     1e-5),
    ]
    for label, addr, expected, tol in checks:
        w = vals.get(addr, 0)
        got = unpack_1103af(w)
        err = abs(got - expected)
        assert err <= tol, f"{label} @ {addr:05o}: got {got:.9f} ({w:012o}), expected {expected:.9f} (err={err:.2e})"
        print(f"  {label:16s} @ {addr:05o}: {w:012o}  got={got:14.9f}  exp={expected:14.9f}  err={err:.2e}")

    print("1961 UNICODE Permanent Library end-to-end mathlib.uni test passed!")
finally:
    for fn in TMP_FILES:
        if os.path.exists(fn):
            os.remove(fn)
