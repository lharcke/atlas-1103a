#!/usr/bin/env python3
"""End-to-end 4-pass 1961 UNICODE 2x2 matrix inversion test (matinv_2x2.uni).

Compiles examples/unicode/matinv_2x2.uni through Pass I -> Pass II ->
Pass IIIa -> Pass IIIb -> Pass IV with zero diagnostics, loads the linked
Object Program (01175..03406, plus 1103A Tape Handler at 00210) via a
relocated copy of obj_loader_1103a.use (LD04000/LE04064/LT04124), feeds
A = [[4, 7], [2, 6]], executes on ./atlas, and verifies:
  - Typewriter prints E = 0 and END OF RUN message
  - Computed inverse C = A^-1 = [[0.6, -0.7], [-0.2, 0.4]] to < 1e-7
  - Servo 4 (data4.tap) receives formatted LIST output for A(I,J)
"""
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


def pack_1103af(val):
    if val == 0.0:
        return 0
    neg = val < 0.0
    m = abs(val)
    exp = 0
    while m >= 1.0:
        m /= 2.0
        exp += 1
    while m < 0.5:
        m *= 2.0
        exp -= 1
    frac = int(round(m * (1 << 27)))
    if frac >= (1 << 27):
        frac >>= 1
        exp += 1
    w = ((exp + 128) << 27) | (frac & ((1 << 27) - 1))
    return w ^ ((1 << 36) - 1) if neg else w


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
    "data4.tap",
    "obj_loader_reloc.use",
    "loader.lst",
    "th.lst",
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

    # 2. Build Pass II System Tape (all 18 generators, 50212..64731)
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

    # 3. Assemble Pass III/IV & Permanent Library (all 10 routines 50002..50112)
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

    write_tap("u1_pass3a.tap", [seg_setup_w] + [seg_main_w[b * 120 : (b + 1) * 120] for b in range(9)] + [opf_blk])
    write_tap("u1_pass3b.tap", [alloc_setup_w] + [alloc_main_w[b * 120 : (b + 1) * 120] for b in range(7)])
    write_tap("u1_pass4.tap", [proc_setup_w] + [proc_main_w[b * 120 : (b + 1) * 120] for b in range(6)] + perm_lib_blocks)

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

    # 4. Pack matinv_2x2.uni and run Passes I -> II -> IIIa -> IIIb -> IV
    run("./uni2tap examples/unicode/matinv_2x2.uni u5.tap")

    shutil.copy("pass1_md", "md")
    cmds = (
        "mt 1 u1\nmt 2 u2\nmt 3 u3\nmt 5 u5\n"
        "bp 77010\npak 77000\nstart\n"
        "ut 1\nmt 1 u1_pass2\nut 5\nmt 5 u5_work\nmt 4 u4\n"
        "start\n"
        "ut 1\nmt 1 u1_pass3a\nstart\nstart\n"
        "ut 1\nmt 1 u1_pass3b\nstart\n"
        "ut 1\nmt 1 u1_pass4\nstart\n"
        "quit\n"
    )
    res = subprocess.run(["./atlas"], timeout=20, input=cmds, text=True, capture_output=True)
    assert "Fault" not in res.stdout, f"Unexpected fault during compilation:\n{res.stdout[-1500:]}"

    u3_blks = read_tap_blocks("u3.tap")
    u5_blks = read_tap_blocks("u5_work.tap")
    assert len(u5_blks) == 24, f"Expected 24 blocks on u5_work.tap, got {len(u5_blks)}"
    seg_hdr = u3_blks[8][:7]
    end_addr = (seg_hdr[6] >> 15) & 0o77777
    load_base = 0o01175
    code_len = end_addr - load_base
    compiled_code = [w for b in u3_blks[9:20] for w in b][:code_len]
    n_consts = u5_blks[11][1] & 0o77777
    const_pool = u5_blks[12][:n_consts]
    const_base = 0o10000 - n_consts

    # 5. Build obj.tap with Tape Handler at 00210 + constants + compiled segment
    with open("examples/use/obj_loader_1103a.use") as f:
        ldr = f.read()
    ldr = (
        ldr
        .replace("RE LD01500", "RE LD04000")
        .replace("RE LE01564", "RE LE04064")
        .replace("RE LT01624", "RE LT04124")
    )
    with open("obj_loader_reloc.use", "w") as f:
        f.write(ldr)
    run("./stpaulasm obj_loader_reloc.use -b 77300 -o loader.lst")
    loader_cmds = []
    with open("loader.lst") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 4 and len(parts[0]) == 5 and all(c in "01234567" for c in parts[0]):
                if len(parts[1]) == 2 and len(parts[2]) == 5 and len(parts[3]) == 5:
                    loader_cmds.append(f"{parts[0]} {parts[1]}{parts[2]}{parts[3]}")

    run("./stpaulasm examples/use/tape_handler_1103a.use -b 210 -D IA=00000 -o th.lst")
    th_words = {}
    with open("th.lst") as f:
        for line in f:
            parts = line.split()
            if len(parts) >= 4 and len(parts[0]) == 5 and all(c in "01234567" for c in parts[0]):
                if len(parts[1]) == 2 and len(parts[2]) == 5 and len(parts[3]) == 5:
                    addr = int(parts[0], 8)
                    if 0o210 <= addr < 0o1000:
                        th_words[addr] = (int(parts[1], 8) << 30) | (int(parts[2], 8) << 15) | int(parts[3], 8)
    th_min, th_max = min(th_words), max(th_words)
    th_list = [th_words.get(a, 0) for a in range(th_min, th_max + 1)]

    obj_blks = []
    obj_blk0 = [0] * 120
    obj_blk0[20:24] = [0o675034265127, 0o300151254430, 0o266601525451, 0o325424472201]
    obj_blks.append(obj_blk0)

    const_blk = [0] * 120
    const_blk[0] = (len(const_pool) << 15) | const_base
    const_blk[1 : 1 + len(const_pool)] = const_pool
    obj_blks.append(const_blk)

    for base_addr, data in [(load_base, compiled_code), (th_min, th_list)]:
        pos = 0
        while pos < len(data):
            chunk = data[pos : pos + 119]
            b = [0] * 120
            b[0] = (len(chunk) << 15) | (base_addr + pos)
            b[1 : 1 + len(chunk)] = chunk
            obj_blks.append(b)
            pos += len(chunk)

    tv_blk = [0] * 120
    tv_blk[0] = load_base + 1
    obj_blks.append(tv_blk)
    write_tap("obj.tap", obj_blks)

    # 6. Execute with A = [[4, 7], [2, 6]] and verify E = 0, C = A^-1, and data4.tap
    if os.path.exists("tw"):
        os.remove("tw")
    c_base = end_addr + 4
    exec_cmds = (
        "\n".join(loader_cmds) + "\n"
        "mt 1 obj\nmt 4 data4\nbp 01176\npak 77300\nstart\n"
        f"{end_addr+0:05o} {pack_1103af(4.0):012o}\n"
        f"{end_addr+1:05o} {pack_1103af(7.0):012o}\n"
        f"{end_addr+2:05o} {pack_1103af(2.0):012o}\n"
        f"{end_addr+3:05o} {pack_1103af(6.0):012o}\n"
        "start\n"
        f"show {c_base:05o}\n"
        "quit\n"
    )
    exec_res = subprocess.run(["./atlas"], input=exec_cmds, text=True, capture_output=True, timeout=15)
    assert "END OF RUN" in exec_res.stdout, f"Program did not reach STOP:\n{exec_res.stdout[-1200:]}"

    tw_text = open("tw").read()
    assert "E = 0" in tw_text, f"Expected 'E = 0' on typewriter, got:\n{tw_text}"
    assert "END OF RUN" in tw_text, f"Expected 'END OF RUN' on typewriter, got:\n{tw_text}"
    assert os.path.exists("data4.tap") and os.path.getsize("data4.tap") > 0, "data4.tap was not written by LIST"

    vals = {}
    after_run = exec_res.stdout.split("END OF RUN")[-1]
    for m in re.finditer(r"^(0[0-7]{4})\s+([0-7]{2})\s+([0-7]{5})\s+([0-7]{5})", after_run, re.M):
        vals[int(m.group(1), 8)] = int(m.group(2) + m.group(3) + m.group(4), 8)

    expected_inv = [
        ("C(0,0)", c_base + 0,  0.6),
        ("C(0,1)", c_base + 1, -0.7),
        ("C(1,0)", c_base + 2, -0.2),
        ("C(1,1)", c_base + 3,  0.4),
    ]
    for label, addr, exp in expected_inv:
        w = vals[addr]
        got = unpack_1103af(w)
        err = abs(got - exp)
        assert err < 1e-7, f"{label} @ {addr:05o}: got {got:.9f} ({w:012o}), exp {exp:.9f} (err={err:.2e})"
        print(f"  {label} @ {addr:05o}: {w:012o}  got={got:13.9f}  exp={exp:13.9f}  err={err:.2e}")

    print(f"  tw: 'E = 0' and 'END OF RUN'; data4.tap: {os.path.getsize('data4.tap')} bytes")
    print("1961 UNICODE 2x2 Matrix Inversion (matinv_2x2.uni) end-to-end test passed!")
finally:
    for fn in TMP_FILES:
        if os.path.exists(fn):
            os.remove(fn)
