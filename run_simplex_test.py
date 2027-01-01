#!/usr/bin/env python3
"""End-to-end 4-pass 1961 UNICODE compilation + execution test for Simplex LP.

Compiles examples/unicode/simplex_run.uni (Dantzig Simplex Linear Programming
solver, PX 1790 Vol. I pp. 156-158) through Pass I -> Pass II -> Pass IIIa ->
Pass IIIb -> Pass IV, links Permanent Library routines 50077 (WI, Inner List)
and 50100 (RI, Inner Read), executes the Wyndor Glass Co. LP problem on
./atlas with Tape Handler at 00210 and relocated obj_loader_1103a.use at
LD07100, and verifies both the typewriter summary and Uniservo 3 HSP output
via ./tap2hsp (optimal profit Z=36, x1=2, x2=6, cycle count=3, zero back-
solution deviations).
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


def xs3_char(c):
    if "0" <= c <= "9":
        return ord(c) - ord("0") + 3
    m = {
        " ": 0o01, "-": 0o02, ",": 0o21, ".": 0o22, ";": 0o23,
        "A": 0o24, "B": 0o25, "C": 0o26, "D": 0o27, "E": 0o30, "F": 0o31,
        "G": 0o32, "H": 0o33, "I": 0o34, "J": 0o44, "K": 0o45, "L": 0o46,
        "M": 0o47, "N": 0o50, "O": 0o51, "P": 0o52, "Q": 0o53, "R": 0o54,
        "S": 0o65, "T": 0o66, "U": 0o67, "V": 0o70, "W": 0o71, "X": 0o72,
        "Y": 0o73, "Z": 0o74,
    }
    return m[c]


def pack_left_77(s):
    cs = [xs3_char(c) for c in s[:6]] + [0o77] * (6 - len(s))
    w = 0
    for c in cs:
        w = (w << 6) | c
    return w


def pack_right_01(s):
    cs = [0o01] * (6 - len(s)) + [xs3_char(c) for c in s[:6]]
    w = 0
    for c in cs:
        w = (w << 6) | c
    return w


def encode_data_blocks(vals):
    """Encode floats into 120-word Excess-3 blocks (space-separated, ',' at dataset end)."""
    blockettes = []
    cur = []
    for idx, v in enumerate(vals):
        s = f"{int(round(v))}" if abs(v - round(v)) < 1e-9 else f"{v:.6g}"
        tok = [xs3_char(c) for c in s]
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
        words = []
        for i in range(0, 720, 6):
            w = 0
            for c in chars[i : i + 6]:
                w = (w << 6) | c
            words.append(w)
        blocks.append(words)
    return blocks


def make_sentinel(syn_str, first=True):
    blk = [0o010101010101] * 120
    blk[0] = 0o747474747474
    blk[1] = 0o747474747474
    blk[2] = pack_right_01(syn_str)
    blk[3] = 0o016566245466 if first else 0o000000000000  # delta START
    return blk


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
    run("./stpaulasm examples/use/comp_service_1103a.use -b 77000 -D IA=77000 -d pass2_md -o p1_tmp.lst")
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
    gsubs_words = p2_core[0o537:0o2057]

    u1_p2_blocks = [(gsetup_words[:120] + [0] * 120)[:120]]
    drum2 = read_drum("pass2_md")
    cj_start = 0o50212 - 0o40000
    for b in range(54):
        u1_p2_blocks.append(drum2[cj_start + b * 120 : cj_start + (b + 1) * 120])
    for b in range(6):
        u1_p2_blocks.append((gsubs_words[b * 120 : (b + 1) * 120] + [0] * 120)[:120])
    write_tap("u1_pass2.tap", u1_p2_blocks)

    # 3. Pass IIIa, IIIb, IV
    seg_setup_w = assemble_slice(["./stpaulasm examples/use/seg_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
    seg_main_w = assemble_slice([
        "./stpaulasm examples/use/seg1_1103a.use -b 674 -o p1_tmp.lst",
        "./stpaulasm examples/use/seg2_1103a.use -b 1373 -o p1_tmp.lst",
    ], 0o674, 0o674 + 9 * 120)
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
    for name in ["flexpt", "genpow", "varexp", "ln", "exp", "sqrt", "fpprint", "inner_list", "inner_read", "intprint"]:
        run(f"./stpaulasm examples/use/lib_{name}_1103a.use -t tmp_lib.tap -o p1_tmp.lst")
        ws = read_tap_words("tmp_lib.tap")
        os.remove("tmp_lib.tap")
        for i in range(0, len(ws), 120):
            perm_lib_blocks.append(ws[i : i + 120])
    perm_lib_blocks.append([0o305027015131, 0o013050665473] + [Z] * 118)

    write_tap("u1_pass3a.tap", [seg_setup_w] + [seg_main_w[b * 120 : (b + 1) * 120] for b in range(9)] + [opf_blk])
    write_tap("u1_pass3b.tap", [alloc_setup_w] + [alloc_main_w[b * 120 : (b + 1) * 120] for b in range(7)])
    write_tap("u1_pass4.tap", [proc_setup_w] + [proc_main_w[b * 120 : (b + 1) * 120] for b in range(6)] + perm_lib_blocks)

    blk0 = [Z] * 120; blk0[20] = 0o010146342501; blk0[21] = 0o016624523001
    blk1 = [Z] * 120; blk1[0] = 0o463425010101; blk1[1] = 0o262466010101; blk1[2] = cat_words[0]
    blk2 = (cat_words[1 : 1 + cat_words[0]] + [Z] * 120)[:120]
    blk3 = [Z] * 120; blk3[0] = 0o010101515201; blk3[1] = 0o313446300104; blk3[2] = 0o36
    blk4 = (opf_words[:36] + [Z] * 120)[:120]
    blk5 = [Z] * 120; blk5[0] = 0o010146342501; blk5[1] = 0o656725546650
    blk6 = [0o305027015131, 0o013050665473] + [Z] * 118
    write_tap("u2.tap", [blk0, blk1, blk2, blk3, blk4, blk5, blk6])


def build_data_tape():
    # Classic Wyndor Glass Co. LP (LF=7 rows, LG=16 cols):
    #   Maximize Z = 3*x1 + 5*x2
    #   s.t. x1 + x3 = 4, 2*x2 + x4 = 12, 3*x1 + 2*x2 + x5 = 18,
    #        x6 = x7 = x8 = x9 = 10
    #   Optimal solution: x1 = 2, x2 = 6, Z = 36, cycle count = 3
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
    C[1] = 3.0
    C[2] = 5.0
    PSI = [0.0] * (LF + 1)
    P = [0.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0]

    data_blks = []
    data_blks.append(make_sentinel("X"))
    data_blks.extend(encode_data_blocks(X_flat))
    data_blks.append(make_sentinel("C"))
    data_blks.extend(encode_data_blocks(C))
    data_blks.append(make_sentinel("PSI"))
    data_blks.extend(encode_data_blocks(PSI))
    data_blks.append(make_sentinel("P"))
    data_blks.extend(encode_data_blocks(P))
    for idx, (rhs, coeffs) in enumerate(rows):
        A = [0.0] * (LG + 1)
        A[0] = rhs
        for col, val in coeffs.items():
            A[col] = val
        data_blks.append(make_sentinel("A", first=(idx == 0)))
        data_blks.extend(encode_data_blocks(A))
    end_blk = [0o010101010101] * 120
    end_blk[0] = 0o747474747474
    end_blk[1] = 0o747474747474
    end_blk[2] = 0o013050270151  # delta END delta 0
    data_blks.append(end_blk)
    write_tap("data4.tap", data_blks)


def compile_and_run():
    run("./uni2tap examples/unicode/simplex_run.uni u5.tap")
    shutil.copy("pass1_md", "md")
    comp = subprocess.run(
        ["./atlas"], timeout=20, text=True, capture_output=True,
        input=(
            "mt 1 u1\nmt 2 u2\nmt 3 u3\nmt 5 u5\n"
            "bp 77010\npak 77000\nstart\n"
            "ut 1\nmt 1 u1_pass2\nut 5\nmt 5 u5_work\nmt 4 u4\n"
            "start\n"
            "ut 1\nmt 1 u1_pass3a\nstart\nstart\n"
            "ut 1\nmt 1 u1_pass3b\nstart\n"
            "ut 1\nmt 1 u1_pass4\nstart\n"
            "quit\n"
        ),
    )
    if "breakpoint at addr: 77010" not in comp.stdout:
        raise RuntimeError(f"Compilation did not stop at bp 77010:\n{comp.stdout[-1200:]}")

    build_data_tape()

    u3 = read_tap_blocks("u3.tap")
    u5w = read_tap_blocks("u5_work.tap")
    seg_hdr = u3[9][:7]
    end_addr = (seg_hdr[6] >> 15) & 0o77777
    load_base = 0o01344
    code_len = end_addr - load_base
    compiled_code = [w for b in u3[10:45] for w in b][:code_len]
    n_consts = u5w[12][1] & 0o77777
    const_pool = u5w[13][:n_consts]
    const_base = 0o10000 - n_consts

    with open("examples/use/obj_loader_1103a.use") as f:
        ldr = f.read()
    ldr = (
        ldr
        .replace("RE LD01500", "RE LD07100")
        .replace("RE LE01564", "RE LE07164")
        .replace("RE LT01624", "RE LT07224")
    )
    with open("spx_ldr.use", "w") as f:
        f.write(ldr)
    run("./stpaulasm spx_ldr.use -b 77300 -o spx_ldr.lst")
    loader_cmds = []
    for line in open("spx_ldr.lst"):
        parts = line.split()
        if len(parts) >= 4 and len(parts[0]) == 5 and all(c in "01234567" for c in parts[0]):
            if len(parts[1]) == 2 and len(parts[2]) == 5 and len(parts[3]) == 5:
                loader_cmds.append(f"{parts[0]} {parts[1]}{parts[2]}{parts[3]}")

    run("./stpaulasm examples/use/tape_handler_1103a.use -b 210 -D IA=00000 -o spx_th.lst")
    th_words = {}
    for line in open("spx_th.lst"):
        parts = line.split()
        if len(parts) >= 4 and len(parts[0]) == 5 and all(c in "01234567" for c in parts[0]):
            if len(parts[1]) == 2 and len(parts[2]) == 5 and len(parts[3]) == 5:
                addr = int(parts[0], 8)
                if 0o210 <= addr < 0o1000:
                    th_words[addr] = (int(parts[1], 8) << 30) | (int(parts[2], 8) << 15) | int(parts[3], 8)
    th_min, th_max = min(th_words), max(th_words)
    th_list = [th_words.get(a, 0) for a in range(th_min, th_max + 1)]

    idx_base = 0o01260
    idx_table = [
        pack_left_77("X"),   pack_right_01("X"),
        pack_left_77("C"),   pack_right_01("C"),
        pack_left_77("PSI"), pack_right_01("PSI"),
        pack_left_77("P"),   pack_right_01("P"),
        pack_left_77("A"),   pack_right_01("A"),
        0o016624523001,      # delta TAPE delta
        0o000000000004,      # Servo 4
        0o012724662401,      # delta DATA delta
    ]
    n_idx = len(idx_table)
    fx_block = [(idx_base << 15) | idx_base, (0o20000 + n_idx) << 15 | n_idx]

    obj_blks = []
    b0 = [0] * 120
    b0[20:24] = [0o675034265127, 0o300151254430, 0o266601525451, 0o325424472201]
    obj_blks.append(b0)

    cb = [0] * 120
    cb[0] = (len(const_pool) << 15) | const_base
    cb[1 : 1 + len(const_pool)] = const_pool
    obj_blks.append(cb)

    ib = [0] * 120
    ib[0] = (len(fx_block) << 15) | 0o01000
    ib[1 : 1 + len(fx_block)] = fx_block
    obj_blks.append(ib)

    tb = [0] * 120
    tb[0] = (len(idx_table) << 15) | idx_base
    tb[1 : 1 + len(idx_table)] = idx_table
    obj_blks.append(tb)

    for base_addr, data in [(load_base, compiled_code), (th_min, th_list)]:
        pos = 0
        while pos < len(data):
            chunk = data[pos : pos + 119]
            b = [0] * 120
            b[0] = (len(chunk) << 15) | (base_addr + pos)
            b[1 : 1 + len(chunk)] = chunk
            obj_blks.append(b)
            pos += len(chunk)

    tv = [0] * 120
    tv[0] = load_base + 1
    obj_blks.append(tv)
    write_tap("obj.tap", obj_blks)

    for fn in ["tw", "data3.tap"]:
        if os.path.exists(fn):
            os.remove(fn)

    exec_cmds = "\n".join(loader_cmds) + "\nmt 1 obj\nmt 3 data3\nmt 4 data4\npak 77300\nstart\nquit\n"
    res = subprocess.run(["./atlas"], input=exec_cmds, text=True, capture_output=True, timeout=10)
    if "MT-Fault" in res.stdout or "DATA INDEX ERROR" in res.stdout or "INADEQUATE DATA" in res.stdout:
        raise RuntimeError(f"Runtime fault during simplex execution:\n{res.stdout[-1200:]}")

    tw = open("tw").read() if os.path.exists("tw") else ""
    for expected in ["K = 2", "MR = 2", "K = 1", "MR = 3", "C(0) = 36.", "X(0,0) = 3.", "END OF RUN"]:
        assert expected in tw, f"Missing {expected!r} in tw:\n{tw}"

    assert os.path.exists("data3.tap") and os.path.getsize("data3.tap") > 0, "data3.tap missing or empty"
    hsp = subprocess.run(["./tap2hsp", "-o", "-", "-t", "-p", "data3.tap"], capture_output=True, text=True, timeout=5)
    out = hsp.stdout
    for sec in [
        "VARIABLES IN BASIS",
        "DELTA",
        "FINAL TABLEAU",
        "VALUES OF VARIABLES",
        "BACK SOLUTION",
        "PROFIT FUNCTION",
        "CYCLE COUNT",
    ]:
        assert sec in out, f"Missing HSP section {sec!r}"

    # Verify key numeric results in the HSP sections
    back_sol = out.split("BACK SOLUTION")[1].split("PROFIT FUNCTION")[0]
    assert back_sol.count(" 0. ") == 7, f"Expected 7 zero deviations in BACK SOLUTION:\n{back_sol}"
    vals_sec = out.split("VALUES OF VARIABLES")[1].split("BACK SOLUTION")[0]
    assert "2.                             1" in vals_sec, f"Expected x1 = 2:\n{vals_sec}"
    assert "6.                             2" in vals_sec, f"Expected x2 = 6:\n{vals_sec}"
    profit_sec = out.split("PROFIT FUNCTION")[1].split("CYCLE COUNT")[0]
    assert "36." in profit_sec, f"Expected C(0) = 36.:\n{profit_sec}"
    cycle_sec = out.split("CYCLE COUNT")[1]
    assert "3." in cycle_sec, f"Expected X(0,0) = 3.:\n{cycle_sec}"

    print(
        f"1961 UNICODE Simplex LP (simplex_run.uni: compile={code_len:o}w, "
        f"Z=36, x1=2, x2=6, cycles=3, 7x0 back-solution, data3.tap={os.path.getsize('data3.tap')}B) passed!"
    )


TMP_FILES = [
    "pass1_md", "pass2_md", "u1.tap", "u1_pass2.tap", "u1_pass3a.tap",
    "u1_pass3b.tap", "u1_pass4.tap", "u2.tap", "u3.tap", "u4.tap",
    "u5.tap", "u5_work.tap", "obj.tap", "data3.tap", "data4.tap",
    "tw", "p1_tmp.lst", "md", "spx_ldr.use", "spx_ldr.lst", "spx_th.lst",
]

for fn in TMP_FILES:
    if os.path.exists(fn):
        os.remove(fn)

try:
    build_system_tapes()
    compile_and_run()
finally:
    for fn in TMP_FILES:
        if os.path.exists(fn):
            os.remove(fn)
