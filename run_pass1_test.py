#!/usr/bin/env python3
import os, struct, subprocess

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

# XS3 encoding table for UNICODE Problem Tape (u5.tap)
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

# 1. Clean temporary files
for fn in ["pass1_md", "u1.tap", "u2.tap", "u3.tap", "u5.tap", "tw", "p1_tmp.lst"]:
    if os.path.exists(fn):
        os.remove(fn)

# 2. Assemble resident Monitor (77000) & Drum Error Tables (50333) into pass1_md
run("./stpaulasm examples/use/comp_service_1103a.use -b 77000 -D IA=77000 -d pass1_md -o p1_tmp.lst")
run("./stpaulasm examples/use/trans_errors_1103a.use -b 50333 -d pass1_md -o p1_tmp.lst")
run("./stpaulasm examples/use/pass1_ln_1103a.use -b 2037 -d pass1_md -o p1_tmp.lst")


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

# 3. Assemble XS3-to-Flex table (FC40001..40100) directly at 40001 in pass1_md
run("./stpaulasm examples/use/print_text_1103a.use -d pass1_md -o p1_tmp.lst")

# 4. Stage all Pass I String-Out overlays onto pass1_md (51075..75577)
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
    ("eq_trans_1103a.use",  "4000", "67154"),
    ("pseudo_op_1103a.use",   "4400", "74530"),
]
for src, b_oct, d_oct in overlays:
    run(f"./stpaulasm {src if src.startswith('/') else 'examples/use/'+src} -b {b_oct} --drum-load {d_oct} -d pass1_md -o p1_tmp.lst")

# 5. Assemble all core-resident modules into exact core addresses (00021..03316)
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

# 6. Build u1.tap (System Master Tape)
u1_blocks = []

# Block 0: trans_setup_1103a.use starts directly at 07230 (word 0 of Block 0)
blk0 = (setup_words[:120] + [0] * 120)[:120]
blk0[2] = 0o675034265127  # UNICOD
blk0[3] = 0o307765736566  # E SYST
blk0[4] = 0o304777662452  # EM TAP
blk0[5] = 0o307777777777  # E
u1_blocks.append(blk0)

# Block 1: Remainder of trans_setup_1103a.use (07420..07445) + DR/MR (07450..07565)
blk1 = (setup_words[120:] + [0] * 120)[:120]

u1_blocks.append(blk1)

# Blocks 2..91 (90 blocks = 10,800 words: drum 50333..73412)
drum = read_drum()
d_start = 0o50333 - 0o40000
for b in range(90):
    u1_blocks.append(drum[d_start + b * 120 : d_start + (b + 1) * 120])

# Block 92 (1 block = 117 words: drum 73413..73557)
u1_blocks.append(drum[d_start + 90 * 120 : d_start + 90 * 120 + 117] + [0] * 3)

# Block 93: XS3-to-Flex table (FC40001..40100)
u1_blocks.append(drum[1:65] + [0] * 56)

# Blocks 94..108 (15 blocks: core_mem 00021..03316)
for b in range(15):
    u1_blocks.append((subs_words[b * 120 : (b + 1) * 120] + [0] * 120)[:120])

# Blocks 109..113 (5 blocks: dim1 at 4400 + dim2 at 5075)
dim_image = (dim1_words + [0] * (0o5075 - 0o4400))[:(0o5075 - 0o4400)] + dim2_words
for b in range(5):
    u1_blocks.append((dim_image[b * 120 : (b + 1) * 120] + [0] * 120)[:120])

# Block 114: Empty Fixed Library Catalog (CZ = 0)
u1_blocks.append([0] * 120)

write_tap("u1.tap", u1_blocks)

# 7. Build u2.tap (Empty External Library Tape so CR skips tape search cleanly)
lib_blk0 = [0] * 120
lib_blk0[20] = 0o010146342501  # delta delta L I B delta
lib_blk0[21] = 0o016624523001  # delta T A P E delta
lib_blk0[22] = 0o463425010101  # L I B delta delta delta
lib_blk0[23] = 0o262466010101  # C A T delta delta delta
lib_blk1 = [0] * 120
lib_blk1[0] = 0o463425010101   # L I B delta delta delta
lib_blk1[1] = 0o262466010101   # C A T delta delta delta
lib_blk1[2] = 0                # 0 catalog entries
write_tap("u2.tap", [lib_blk0, lib_blk1])

# 8. Build u5.tap (Corrected Problem Tape: 5-sentence test program)
# Block 0 is title/label block skipped by ZZ35..36 (CE6 = 30 105 0)
p_blk0 = [0] * 120
p_blk1 = [0] * 120
p_blk1 = [0o010101010101] * 120
sentences = [
    ("  10. ", "START ."),
    ("  20. ", "X = 1.5 ."),
    ("  30. ", "Y = X + 2.0 ."),
    ("  40. ", "STOP ."),
    ("  50. ", "END ."),
]
for idx, (lno, stmt) in enumerate(sentences):
    base = idx * 20
    p_blk1[base] = pack_xs3(lno)[0]
    sw = pack_xs3(stmt)
    p_blk1[base + 1 : base + 1 + len(sw)] = sw

p_blk2 = [0o747474747474] * 120
write_tap("u5.tap", [p_blk0, p_blk1, p_blk2])

import shutil; shutil.copy("pass1_md", "md")
# 9. Execute Pass I in ./atlas
cmds = "mt 1 u1\nmt 2 u2\nmt 3 u3\nmt 5 u5\nbp 04400\npak 77000\nstart\nstart\nstart\nstate\nquit\n"
try:
    res = subprocess.run(["./atlas"], timeout=5, input=cmds, text=True, capture_output=True)
    out = res.stdout
except subprocess.TimeoutExpired as e:
    print("=== TIMED OUT AFTER 5s ===")
    out = (e.stdout or b"").decode("utf-8", errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
print("=== ATLAS STDOUT ===")
print(out[-2500:])
if os.path.exists("tw"):
    print("=== TYPEWRITER (tw) ===")
    print("\n".join(open("tw").read().splitlines()[:30]))
print(f"u3.tap size: {os.path.getsize('u3.tap') if os.path.exists('u3.tap') else 0} bytes")

for tmp_f in ["p1_tmp.lst", "tmp_dim1.tap", "tmp_dim2.tap", "pass1_md", "u1.tap", "u2.tap", "u3.tap", "u5.tap", "tw", "md"]:
    if os.path.exists(tmp_f):
        os.remove(tmp_f)
