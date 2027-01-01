#!/usr/bin/env python3
"""End-to-end 5-pass 1961 UNICODE compilation + Pass V HSP listing test.

Compiles examples/unicode/hello.uni and examples/unicode/matinv_2x2.uni
through Pass I -> Pass II -> Pass IIIa -> Pass IIIb -> Pass IV -> Pass V
using per-pass Uniservo 1 tape images (u1_pass5.tap for Pass V), decodes
the resulting Uniservo 4 HSP listing tape via ./tap2hsp, and verifies the
expected sections, variable/array addresses, and END OF LISTING trailer.
"""
import os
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
    blks = []
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return blks
    with open(path, "rb") as f:
        while True:
            hdr = f.read(6)
            if len(hdr) < 6:
                break
            sz, _, flag, _ = struct.unpack("<HHBB", hdr)
            rec = f.read(sz)
            if flag == 0xa0:
                ws = []
                for i in range(0, len(rec), 6):
                    val = 0
                    for k, b in enumerate(rec[i : i + 6]):
                        val |= (b & 0o77) << (30 - 6 * k)
                    ws.append(val)
                blks.append(ws)
    return blks


def read_tap_words(path):
    return [w for b in read_tap_blocks(path) for w in b]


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


def assemble_slice(cmds, start_oct, end_oct):
    m = [0] * 0o10000
    for c in cmds:
        run(c)
        load_lst_into_mem("p1_tmp.lst", m, 0, 0o10000)
    return m[start_oct:end_oct]


def build_system_tapes():
    # 1. Pass I
    run("./stpaulasm examples/use/comp_service_1103a.use -b 77000 -D IA=77000 -d pass1_md -o p1_tmp.lst")
    run("./stpaulasm examples/use/trans_errors_1103a.use -b 50333 -d pass1_md -o p1_tmp.lst")
    run("./stpaulasm examples/use/pass1_ln_1103a.use -b 2037 -d pass1_md -o p1_tmp.lst")
    run("./stpaulasm examples/use/print_text_1103a.use -d pass1_md -o p1_tmp.lst")

    for src, b_oct, d_oct in [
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
    ]:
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

    # 2. Pass II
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

    # 3. Pass IIIa, IIIb, IV, V & Permanent Library
    seg_setup_w = assemble_slice(["./stpaulasm examples/use/seg_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
    seg_main_w = assemble_slice(
        [
            "./stpaulasm examples/use/seg1_1103a.use -b 674 -o p1_tmp.lst",
            "./stpaulasm examples/use/seg2_1103a.use -b 1373 -o p1_tmp.lst",
        ],
        0o674, 0o674 + 9 * 120,
    )
    alloc_setup_w = assemble_slice(["./stpaulasm examples/use/alloc_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
    alloc_main_w = assemble_slice(["./stpaulasm examples/use/alloc_1103a.use -b 674 -o p1_tmp.lst"], 0o674, 0o674 + 7 * 120)
    alloc_main_w[0o2242 - 0o674] = 0o004620200000
    alloc_main_w[0o2243 - 0o674] = 0o000470400000
    proc_setup_w = assemble_slice(["./stpaulasm examples/use/proc_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
    proc_main_w = assemble_slice(["./stpaulasm examples/use/proc_1103a.use -b 653 -o p1_tmp.lst"], 0o653, 0o653 + 6 * 120)
    list_setup_w = assemble_slice(["./stpaulasm examples/use/list_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
    list_phase_w = assemble_slice(["./stpaulasm examples/use/list_phase_1103a.use -b 653 -o p1_tmp.lst"], 0o653, 0o653 + 10 * 120)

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

    write_tap("u1_pass3a.tap", [seg_setup_w] + [seg_main_w[b * 120 : (b + 1) * 120] for b in range(9)] + [opf_blk])
    write_tap("u1_pass3b.tap", [alloc_setup_w] + [alloc_main_w[b * 120 : (b + 1) * 120] for b in range(7)])
    write_tap("u1_pass4.tap", [proc_setup_w] + [proc_main_w[b * 120 : (b + 1) * 120] for b in range(6)] + perm_lib_blocks)
    write_tap("u1_pass5.tap", [list_setup_w] + [list_phase_w[b * 120 : (b + 1) * 120] for b in range(10)])

    blk0 = [Z] * 120
    blk0[20] = 0o010146342501
    blk0[21] = 0o016624523001
    blk1 = [Z] * 120
    blk1[0] = 0o463425010101
    blk1[1] = 0o262466010101
    blk1[2] = cat_words[0]
    blk2 = (cat_words[1 : 1 + cat_words[0]] + [Z] * 120)[:120]
    blk3 = [Z] * 120
    blk3[0] = 0o010101515201
    blk3[1] = 0o313446300104
    blk3[2] = 0o36
    blk4 = (opf_words[:36] + [Z] * 120)[:120]
    blk5 = [Z] * 120
    blk5[0] = 0o010146342501
    blk5[1] = 0o656725546650
    blk6 = [0o305027015131, 0o013050665473] + [Z] * 118
    write_tap("u2.tap", [blk0, blk1, blk2, blk3, blk4, blk5, blk6])


def compile_and_list(uni_path, expected_substrings):
    for fn in ["u3.tap", "u4.tap", "u4_list.tap", "u5.tap", "u5_work.tap", "u5_p5.tap", "tw"]:
        if os.path.exists(fn):
            os.remove(fn)

    run(f"./uni2tap {uni_path} u5.tap")
    shutil.copy("pass1_md", "md")
    res14 = subprocess.run(
        ["./atlas"],
        timeout=20,
        text=True,
        capture_output=True,
        input=(
            "mt 1 u1\nmt 2 u2\nmt 3 u3\nmt 5 u5\n"
            "bp 77010\npak 77000\nstart\n"
            "ut 1\nmt 1 u1_pass2\nut 5\nmt 5 u5_work\nmt 4 u4\n"
            "start\n"
            "ut 1\nmt 1 u1_pass3a\nstart\nstart\n"
            "ut 1\nmt 1 u1_pass3b\nstart\n"
            "ut 1\nmt 1 u1_pass4\nstart\n"
            "show 00013\n"
            "quit\n"
        ),
    )
    assert "Fault" not in res14.stdout, f"Fault in Pass I-IV for {uni_path}:\n{res14.stdout[-1200:]}"

    n_src_expected = None
    for line in res14.stdout.splitlines():
        if line.startswith("00013 "):
            parts = line.split()
            n_src_expected = int(parts[3], 8)
            break
    assert n_src_expected is not None, f"Could not read fixed addr 00013 for {uni_path}"

    # Build authentic Corrected Problem Tape image for Pass V:
    # blk 0: UNICODE title block (TL5 at word 0)
    # blk 1..n_src_expected: source blocks (padded to match addr 00013)
    # remaining: OP FILE 1, LIST 1, DIMENS, CONSTA, SYMBOL, etc. from u5_work[1:]
    Z = 0o747474747474
    u5_blks = read_tap_blocks("u5.tap")
    u5w_blks = read_tap_blocks("u5_work.tap")
    lbl = list(u5_blks[0])
    lbl[0] = 0o675034265127  # UNICODE (TL5)
    src_blks = u5_blks[1:]
    while len(src_blks) < n_src_expected:
        src_blks.append([Z] * 120)
    src_blks = src_blks[:n_src_expected]
    write_tap("u5_p5.tap", [lbl] + src_blks + u5w_blks[1:])

    shutil.copy("pass1_md", "md")
    res15 = subprocess.run(
        ["./atlas"],
        timeout=20,
        text=True,
        capture_output=True,
        input=(
            "mt 1 u1\nmt 2 u2\nmt 3 u3\nmt 5 u5\n"
            "bp 77010\npak 77000\nstart\n"
            "ut 1\nmt 1 u1_pass2\nut 5\nmt 5 u5_work\nmt 4 u4\n"
            "start\n"
            "ut 1\nmt 1 u1_pass3a\nstart\nstart\n"
            "ut 1\nmt 1 u1_pass3b\nstart\n"
            "ut 1\nmt 1 u1_pass4\nstart\n"
            "ut 1\nmt 1 u1_pass5\nut 4\nmt 4 u4_list\nut 5\nmt 5 u5_p5\n"
            "start\nstart\n"
            "state\n"
            "quit\n"
        ),
    )
    assert "pak: 01510" in res15.stdout, f"Pass V did not reach PT20 stop for {uni_path}:\n{res15.stdout[-1200:]}"
    assert os.path.exists("u4_list.tap") and os.path.getsize("u4_list.tap") > 0, "u4_list.tap empty"

    hsp = subprocess.run(["./tap2hsp", "-o", "-", "-t", "-p", "u4_list.tap"], capture_output=True, text=True, timeout=5)
    assert hsp.returncode == 0, f"tap2hsp failed:\n{hsp.stderr}"
    assert "printer stop encountered" in hsp.stderr, f"Missing printer stop in tap2hsp stderr:\n{hsp.stderr}"

    for s in expected_substrings:
        assert s in hsp.stdout, f"Missing {s!r} in Pass V listing for {uni_path}"

    sz = os.path.getsize("u4_list.tap")
    nlines = len(hsp.stdout.splitlines())
    print(f"  {uni_path}: u4_list.tap={sz} bytes, {nlines} HSP lines, all assertions passed")


TMP_FILES = [
    "pass1_md", "pass2_md", "u1.tap", "u1_pass2.tap", "u1_pass3a.tap",
    "u1_pass3b.tap", "u1_pass4.tap", "u1_pass5.tap", "u2.tap", "u3.tap",
    "u4.tap", "u4_list.tap", "u5.tap", "u5_work.tap", "u5_p5.tap", "tw",
    "p1_tmp.lst", "md",
]

for fn in TMP_FILES:
    if os.path.exists(fn):
        os.remove(fn)

try:
    build_system_tapes()
    compile_and_list(
        "examples/unicode/hello.uni",
        [
            "PROGRAM LISTING",
            "NON-SUBSCRIPTED VARIABLES",
            "X      07774",
            "Y      07775",
            "CONSTANT POOL",
            "20 16000 00000",
            "20 24000 00000",
            "SEGMENT 1",
            "SENTENCE NUMBER   10.",
            "SENTENCE NUMBER   20.",
            "SENTENCE NUMBER   30.",
            "END OF LISTING",
        ],
    )
    compile_and_list(
        "examples/unicode/matinv_2x2.uni",
        [
            "PROGRAM LISTING",
            "MATRIX INVERSION",
            "SUBSCRIPTED VARIABLES (DRUM)",
            "A    40001-40004",
            "C    40005-40010",
            "R    40011-40012",
            "NON-SUBSCRIPTED VARIABLES",
            "CONSTANT POOL",
            "SEGMENT 1",
            "PREFACE",
            "SENTENCE NUMBER    2.",
            "SUBSCRIPTED VARIABLES (CORE)",
            "A    03407-03412",
            "C    03413-03416",
            "R    03417-03420",
            "TERMINATION (SECTION  1)",
            "END OF LISTING",
        ],
    )
    compile_and_list(
        "examples/unicode/fixsub_run.uni",
        [
            "PROGRAM LISTING",
            "FIXSUB TEST",
            "SUBSCRIPTED VARIABLES (DRUM)",
            "Z    40001-40003",
            "NON-SUBSCRIPTED VARIABLES",
            "CONSTANT POOL",
            "SEGMENT 1",
            "PREFACE",
            "SENTENCE NUMBER    2.",
            "SUBSCRIPTED VARIABLES (CORE)",
            "Z    01412-01414",
            "TERMINATION (SECTION  1)",
            "END OF LISTING",
        ],
    )
    compile_and_list(
        "examples/unicode/simplex_run.uni",
        [
            "PROGRAM LISTING",
            "NON-SUBSCRIPTED VARIABLES",
            "CONSTANT POOL",
            "SEGMENT 1",
            "END OF LISTING",
        ],
    )
    print("1961 UNICODE Pass V Program Listing (u1_pass5.tap -> tap2hsp) test passed!")
finally:
    for fn in TMP_FILES:
        if os.path.exists(fn):
            os.remove(fn)
