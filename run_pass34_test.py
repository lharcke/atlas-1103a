#!/usr/bin/env python3
import os, shutil, struct, subprocess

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

def read_tap_words(path):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return []
    out = []
    with open(path, "rb") as f:
        while True:
            hdr = f.read(6)
            if len(hdr) < 6:
                break
            sz, _, flag, _ = struct.unpack("<HHBB", hdr)
            rec = f.read(sz)
            if flag == 0xa0:
                for i in range(0, len(rec), 6):
                    val = 0
                    for k, b in enumerate(rec[i:i+6]):
                        val |= (b & 0o77) << (30 - 6 * k)
                    out.append(val)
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

XS3 = {
    ' ': 0o01, '-': 0o02, '0': 0o03, '1': 0o04, '2': 0o05, '3': 0o06, '4': 0o07,
    '5': 0o10, '6': 0o11, '7': 0o12, '8': 0o13, '9': 0o14, '(': 0o17, ',': 0o21,
    '.': 0o22, ';': 0o23, 'A': 0o24, 'B': 0o25, 'C': 0o26, 'D': 0o27, 'E': 0o30,
    'F': 0o31, 'G': 0o32, 'H': 0o33, 'I': 0o34, '<': 0o37, 'J': 0o44, 'K': 0o45,
    'L': 0o46, 'M': 0o47, 'N': 0o50, 'O': 0o51, 'P': 0o52, 'Q': 0o53, 'R': 0o54,
    '*': 0o56, '+': 0o63, '/': 0o64, 'S': 0o65, 'T': 0o66, 'U': 0o67, 'V': 0o70,
    'W': 0o71, 'X': 0o72, 'Y': 0o73, 'Z': 0o74, '=': 0o76,
}

def pack_xs3(text):
    codes = [XS3[c] for c in text]
    while len(codes) % 6:
        codes.append(0o01)
    words = []
    for i in range(0, len(codes), 6):
        w = 0
        for k in range(6):
            w |= (codes[i + k] & 0o77) << (30 - 6 * k)
        words.append(w)
    return words

for fn in ["pass1_md", "pass2_md", "u1.tap", "u1_pass2.tap", "u1_pass3a.tap", "u1_pass3b.tap", "u1_pass4.tap", "u2.tap", "u3.tap", "u4.tap", "u5.tap", "u5_work.tap", "tw", "p1_tmp.lst", "md"]:
    if os.path.exists(fn):
        os.remove(fn)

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
blk0[2] = 0o675034265127
blk0[3] = 0o307765736566
blk0[4] = 0o304777662452
blk0[5] = 0o307777777777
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
dim_image = (dim1_words + [0] * (0o5075 - 0o4400))[:(0o5075 - 0o4400)] + dim2_words
for b in range(5):
    u1_blocks.append((dim_image[b * 120 : (b + 1) * 120] + [0] * 120)[:120])
u1_blocks.append([0] * 120)
write_tap("u1.tap", u1_blocks)

# 2. Build Pass II System Tape (u1_pass2.tap — all 18 generators, 50212..64731)
p2_generators = [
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
]
for src, b_oct, d_oct in p2_generators:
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

# 3. Build Pass III + Pass IV System Tape (u1_pass34.tap)
def assemble_slice(cmds, start_oct, end_oct):
    m = [0] * 0o10000
    for c in cmds:
        run(c)
        load_lst_into_mem("p1_tmp.lst", m, 0, 0o10000)
    return m[start_oct:end_oct]

seg_setup_w = assemble_slice(["./stpaulasm examples/use/seg_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
seg_main_w  = assemble_slice([
    "./stpaulasm examples/use/seg1_1103a.use -b 674 -o p1_tmp.lst",
    "./stpaulasm examples/use/seg2_1103a.use -b 1373 -o p1_tmp.lst",
], 0o674, 0o674 + 9 * 120)
alloc_setup_w = assemble_slice(["./stpaulasm examples/use/alloc_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
alloc_main_w  = assemble_slice(["./stpaulasm examples/use/alloc_1103a.use -b 674 -o p1_tmp.lst"], 0o674, 0o674 + 7 * 120)
alloc_main_w[0o2242 - 0o674] = 0o004620200000
alloc_main_w[0o2243 - 0o674] = 0o000470400000
proc_setup_w  = assemble_slice(["./stpaulasm examples/use/proc_setup_1103a.use -b 7230 -o p1_tmp.lst"], 0o7230, 0o7230 + 120)
proc_main_w   = assemble_slice(["./stpaulasm examples/use/proc_1103a.use -b 653 -o p1_tmp.lst"], 0o653, 0o653 + 6 * 120)

u1_p3a_blocks = [seg_setup_w]
for b in range(9):
    u1_p3a_blocks.append(seg_main_w[b * 120 : (b + 1) * 120])
write_tap("u1_pass3a.tap", u1_p3a_blocks)

u1_p3b_blocks = [alloc_setup_w]
for b in range(7):
    u1_p3b_blocks.append(alloc_main_w[b * 120 : (b + 1) * 120])
write_tap("u1_pass3b.tap", u1_p3b_blocks)

u1_p4_blocks = [proc_setup_w]
for b in range(6):
    u1_p4_blocks.append(proc_main_w[b * 120 : (b + 1) * 120])
write_tap("u1_pass4.tap", u1_p4_blocks)

# 4. Build u2.tap & u5.tap
lib_blk0 = [0] * 120
lib_blk0[20] = 0o010146342501
lib_blk0[21] = 0o016624523001
lib_blk0[22] = 0o463425010101
lib_blk0[23] = 0o262466010101
lib_blk1 = [0] * 120
lib_blk1[0] = 0o463425010101
lib_blk1[1] = 0o262466010101
lib_blk2 = [0] * 120
lib_blk2[1] = 0o313446300104
lib_blk3 = [0] * 120
lib_blk3[1] = 0o656725546650
lib_blk4 = [0] * 120
lib_blk4[0] = 0o010146342501
write_tap("u2.tap", [lib_blk0, lib_blk1, [0]*120, lib_blk2, lib_blk3, lib_blk4, [0o747474747474] * 120])

run("./uni2tap examples/unicode/hello.uni u5.tap")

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

u5_words = read_tap_words("u5_work.tap")
assert len(u5_words) // 120 == 15, f"Expected 15 blocks on u5_work.tap, got {len(u5_words) // 120}"
assert u5_words[10 * 120] == 0o313446300106, f"Missing FILE 3 sentinel: {oct(u5_words[10 * 120])}"

u3_words = read_tap_words("u3.tap")
assert len(u3_words) // 120 == 12, f"Expected 12 blocks on u3.tap, got {len(u3_words) // 120}"
obj_words = u3_words[-4 * 120 :]
seg_hdr = obj_words[0:7]
assert seg_hdr[0] == 0o653032473050 and seg_hdr[1] == 0o660101010101, "Missing SEGMENT header in Pass IV output"
assert seg_hdr[5] == 0o000001301000, f"Unexpected segment descriptor: {oct(seg_hdr[5])}"

compiled_code = obj_words[120 : 120 + 11]
assert compiled_code[3] == 0o110777607774, f"Expected TP 07776 07774, got {oct(compiled_code[3])}"
assert compiled_code[6] == 0o640777407777, f"Expected FA 07774 07777, got {oct(compiled_code[6])}"
assert compiled_code[7] == 0o113100007775, f"Expected TP Q 07775, got {oct(compiled_code[7])}"

run("./stpaulasm examples/use/obj_loader_1103a.use -b 77300 -o loader.lst")
loader_cmds = []
with open("loader.lst") as f:
    for line in f:
        parts = line.split()
        if len(parts) >= 4 and len(parts[0]) == 5 and all(c in "01234567" for c in parts[0]):
            if len(parts[1]) == 2 and len(parts[2]) == 5 and len(parts[3]) == 5:
                loader_cmds.append(f"{parts[0]} {parts[1]}{parts[2]}{parts[3]}")

const_pool = u5_words[5 * 120 : 5 * 120 + 2]
assert const_pool == [0o201600000000, 0o202400000000], f"Unexpected constants: {[oct(x) for x in const_pool]}"

obj_blk0 = [0] * 120
obj_blk0[20:24] = [0o675034265127, 0o300151254430, 0o266601525451, 0o325424472201]
obj_blk1 = [0] * 120
obj_blk1[0] = 0o000000207776
obj_blk1[1:3] = const_pool
obj_blk2 = [0] * 120
obj_blk2[0] = (len(compiled_code) << 15) | 0o01000
obj_blk2[1 : 1 + len(compiled_code)] = compiled_code
obj_blk3 = [0] * 120
obj_blk3[0] = 0o000000001001
write_tap("obj.tap", [obj_blk0, obj_blk1, obj_blk2, obj_blk3])

exec_cmds = (
    "\n".join(loader_cmds) + "\n"
    "mt 1 obj\nbp 01012\npak 77300\nstart\npak 07774\nstate\nquit\n"
)
exec_res = subprocess.run(["./atlas"], input=exec_cmds, text=True, capture_output=True, timeout=10)
assert "breakpoint at addr: 01012" in exec_res.stdout, f"Compiled program did not reach END:\n{exec_res.stdout[-1000:]}"
assert "07774 ->20 16000 00000" in exec_res.stdout, f"Expected X = 1.5 at 07774:\n{exec_res.stdout[-800:]}"
assert "07775   20 27000 00000" in exec_res.stdout, f"Expected Y = 3.5 at 07775:\n{exec_res.stdout[-800:]}"

print("1961 UNICODE end-to-end 4-pass compilation & execution (X=1.5, Y=X+2.0 -> 3.5) test passed!")

for tmp_f in ["p1_tmp.lst", "loader.lst", "pass1_md", "pass2_md", "u1.tap", "u1_pass2.tap", "u1_pass3a.tap", "u1_pass3b.tap", "u1_pass4.tap", "u2.tap", "u3.tap", "u4.tap", "u5.tap", "u5_work.tap", "obj.tap", "tw", "md"]:
    if os.path.exists(tmp_f):
        os.remove(tmp_f)
