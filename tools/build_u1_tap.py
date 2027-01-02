#!/usr/bin/env python3
"""Build the monolithic 1961 UNICODE Master System Tape (u1.tap).

Follows the exact 23-section layout documented in PX 1790 Vol. I, p. 124
(PDF p. 133): total 345 octal (229 decimal) 120-word AWS tape blocks.

Usage:
    python3 tools/build_u1_tap.py [-o u1.tap]
"""
import argparse
import os
import struct
import subprocess
import tempfile

Z = 0o747474747474
BLOCK_WORDS = 120


def run(cmd):
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if res.returncode != 0 or "Error" in res.stderr:
        raise RuntimeError(f"Command failed: {cmd}\n{res.stdout}\n{res.stderr}")
    return res


def read_drum(path):
    with open(path, "rb") as f:
        return list(struct.unpack("<16384Q", f.read()))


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
                    for k, b in enumerate(rec[i : i + 6]):
                        val |= (b & 0o77) << (30 - 6 * k)
                    out.append(val)
    return out


def write_tap(path, blocks):
    with open(path, "wb") as f:
        for blk in blocks:
            w = (blk + [0] * BLOCK_WORDS)[:BLOCK_WORDS]
            f.write(struct.pack("<HHBB", 720, 0, 0xa0, 0))
            f.write(bytes((x >> s) & 0o77 for x in w for s in (30, 24, 18, 12, 6, 0)))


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


def assemble_slice(cmds, start_oct, end_oct, tmp_lst):
    m = [0] * 0o10000
    for c in cmds:
        run(f"{c} -o {tmp_lst}")
        load_lst_into_mem(tmp_lst, m, 0, 0o10000)
    return m[start_oct:end_oct]


def pad_blocks(words, n_blocks, fill=0):
    out = []
    for b in range(n_blocks):
        chunk = words[b * BLOCK_WORDS : (b + 1) * BLOCK_WORDS]
        out.append((chunk + [fill] * BLOCK_WORDS)[:BLOCK_WORDS])
    return out


def build_monolithic_u1(out_path, cores=1):
    with tempfile.TemporaryDirectory() as td:
        tmp_lst = os.path.join(td, "tmp.lst")
        tmp_tap = os.path.join(td, "tmp.tap")
        p1_md = os.path.join(td, "pass1_md")
        p2_md = os.path.join(td, "pass2_md")

        sections = []

        def add_section(num, title, expected_oct, blocks):
            exp = int(expected_oct, 8)
            assert len(blocks) == exp, (
                f"Section {num} ({title}): got {len(blocks)} blocks ({len(blocks):o} oct), "
                f"expected {exp} ({expected_oct} oct)"
            )
            sections.append((num, title, expected_oct, blocks))

        # Sec 1: UNICODE Sentinel Blocks (2 oct, 7230-7607)
        s1_w = assemble_slice(["./stpaulasm examples/use/sentinel_blocks_1103a.use -b 7230"], 0o7230, 0o7610, tmp_lst)
        s1_blks = pad_blocks(s1_w, 0o2)
        s1_blks[0][2:6] = [0o675034265127, 0o307765736566, 0o304777662452, 0o307777777777]
        add_section(1, "UNICODE Sentinel Blocks", "2", s1_blks)

        # Sec 2: Merge (16 oct, 35-3134) including Uniprint (UP/UQ/US/UW/FC) at 02653-03070
        s2_mem = [0] * 0o10000
        run(f"./stpaulasm examples/use/tape_merge_1103a.use -b 35 -o {tmp_lst}")
        load_lst_into_mem(tmp_lst, s2_mem, 0o35, 0o3135)
        pt_src = open("examples/use/print_text_1103a.use").read()
        for old, new in [
            ("UP421", "UP2653"),
            ("UQ443", "UQ2675"),
            ("US453", "US2705"),
            ("UW513", "UW2745"),
            ("FC40001", "FC2771"),
        ]:
            pt_src = pt_src.replace(old, new)
        pt_tmp = os.path.join(td, "print_text_merge.use")
        open(pt_tmp, "w").write(pt_src)
        run(f"./stpaulasm {pt_tmp} -b 2653 -o {tmp_lst}")
        load_lst_into_mem(tmp_lst, s2_mem, 0o2653, 0o3071)
        add_section(2, "Merge", "16", pad_blocks(s2_mem[0o35:0o3135], 0o16))

        # Sec 3: Set-up Translation (2 oct, 7230-7607)
        run(f"./stpaulasm examples/use/trans_setup_1103a.use -b 7230 -t {tmp_tap} -o {tmp_lst}")
        s3_w = read_tap_words(tmp_tap)
        add_section(3, "Set-up Translation", "2", pad_blocks(s3_w, 0o2))

        # Sec 4: Translation Sub Prints & Translators (133 oct, 50333-75600)
        run(f"./stpaulasm examples/use/trans_errors_1103a.use -b 50333 -d {p1_md} -o {tmp_lst}")
        run(f"./stpaulasm examples/use/print_text_1103a.use -d {p1_md} -o {tmp_lst}")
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
            run(f"./stpaulasm examples/use/{src} -b {b_oct} --drum-load {d_oct} -d {p1_md} -o {tmp_lst}")
        drum1 = read_drum(p1_md)
        d_start = 0o50333 - 0o40000
        d_end = 0o75601 - 0o40000
        add_section(4, "Translation Sub Prints & Translators", "133", pad_blocks(drum1[d_start:d_end], 0o133))

        # Sec 5: Region FC (Flex Codes) (1 oct, 40001-40100)
        add_section(5, "Region FC (Flex Codes)", "1", pad_blocks(drum1[1:0o101], 0o1))

        # Sec 6: Translation Subroutines (17 oct, 21-3316)
        core_p1 = [0] * 0o4000
        for cmd in [
            "./stpaulasm examples/use/trans_subs_1103a.use -b 714",
            "./stpaulasm examples/use/tape_handler_1103a.use -b 21 -D IA=00000",
            "./stpaulasm examples/use/print_text_1103a.use -b 421",
            "./stpaulasm examples/use/trans_conv_1103a.use -b 2350",
            "./stpaulasm examples/use/pass1_ln_1103a.use -b 2037",
        ]:
            run(f"{cmd} -o {tmp_lst}")
            load_lst_into_mem(tmp_lst, core_p1, 0, 0o4000)
        add_section(6, "Translation Subroutines", "17", pad_blocks(core_p1[0o21:0o3317], 0o17))

        # Sec 7: Dimension Translators No. 1 and No. 2 (4 oct, 4400-5267)
        dim_w = assemble_slice(
            [
                "./stpaulasm examples/use/dim1_trans_1103a.use -b 4400",
                "./stpaulasm examples/use/dim2_trans_1103a.use -b 5075",
            ],
            0o4400, 0o5270, tmp_lst,
        )
        add_section(7, "Dimension Translators No. 1 and No. 2", "4", pad_blocks(dim_w, 0o4))

        # Sec 8: Fixed Library Catalog (1 oct, 7230-7417)
        run(f"./stpaulasm examples/use/lib_catalog_1103a.use -t {tmp_tap} -o {tmp_lst}")
        add_section(8, "Fixed Library Catalog", "1", pad_blocks(read_tap_words(tmp_tap), 0o1, fill=Z))

        # Sec 9: Set-up Generation (1 oct, 7230-7417)
        run(f"./stpaulasm examples/use/gen_setup_1103a.use -b 7230 -t {tmp_tap} -o {tmp_lst}")
        add_section(9, "Set-up Generation", "1", pad_blocks(read_tap_words(tmp_tap), 0o1))

        # Sec 10: Generators (66 oct, 50212-64731)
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
            run(f"./stpaulasm examples/use/{src} -b {b_oct} --drum-load {d_oct} -d {p2_md} -o {tmp_lst}")
        drum2 = read_drum(p2_md)
        cj_start = 0o50212 - 0o40000
        cj_end = 0o64732 - 0o40000
        add_section(10, "Generators", "66", pad_blocks(drum2[cj_start:cj_end], 0o66))

        # Sec 11: Generation Subroutines (6 oct, 537-2043)
        s11_w = assemble_slice(["./stpaulasm examples/use/gen_subs_1103a.use -b 537"], 0o537, 0o537 + 6 * BLOCK_WORDS, tmp_lst)
        add_section(11, "Generation Subroutines", "6", pad_blocks(s11_w, 0o6))

        # Sec 12: Set-up Segmentation (1 oct, 7230-7417)
        s12_w = assemble_slice(["./stpaulasm examples/use/seg_setup_1103a.use -b 7230"], 0o7230, 0o7230 + BLOCK_WORDS, tmp_lst)
        add_section(12, "Set-up Segmentation", "1", pad_blocks(s12_w, 0o1))

        # Sec 13: Segmentor (11 oct, 674-2726)
        s13_w = assemble_slice(
            [
                "./stpaulasm examples/use/seg1_1103a.use -b 674",
                "./stpaulasm examples/use/seg2_1103a.use -b 1373",
            ],
            0o674, 0o674 + 9 * BLOCK_WORDS, tmp_lst,
        )
        # Per PX 1790 Vol. I p. 199 (PDF p. 208), word 02555 (SO) sets the
        # Object Program core upper threshold: 10000 (1 core), 20000 (2), 30000 (3).
        so_idx = 0o2555 - 0o674
        assert s13_w[so_idx] == 0o000000010000, f"Expected SO=00 00000 10000 at 02555, got {s13_w[so_idx]:012o}"
        if cores > 1:
            s13_w[so_idx] = cores * 0o10000
        add_section(13, "Segmentor", "11", pad_blocks(s13_w, 0o11))

        # Sec 14: Op File I for Fixed Library (1 oct, 7230-7417)
        run(f"./stpaulasm examples/use/lib_opfile1_1103a.use -t {tmp_tap} -o {tmp_lst}")
        add_section(14, "Op File I for Fixed Library", "1", pad_blocks(read_tap_words(tmp_tap)[:36], 0o1, fill=Z))

        # Sec 15: Set-up Allocation (1 oct, 7230-7417)
        s15_w = assemble_slice(["./stpaulasm examples/use/alloc_setup_1103a.use -b 7230"], 0o7230, 0o7230 + BLOCK_WORDS, tmp_lst)
        add_section(15, "Set-up Allocation", "1", pad_blocks(s15_w, 0o1))

        # Sec 16: Allocation (7 oct, 674-2403)
        s16_w = assemble_slice(["./stpaulasm examples/use/alloc_1103a.use -b 674"], 0o674, 0o674 + 7 * BLOCK_WORDS, tmp_lst)
        s16_w[0o2242 - 0o674] = 0o004620200000
        s16_w[0o2243 - 0o674] = 0o000470400000
        add_section(16, "Allocation", "7", pad_blocks(s16_w, 0o7))

        # Sec 17: Set-up Initialization (1 oct, 7230-7417)
        s17_w = assemble_slice(["./stpaulasm examples/use/init_setup_1103a.use -b 7230"], 0o7230, 0o7230 + BLOCK_WORDS, tmp_lst)
        add_section(17, "Set-up Initialization", "1", pad_blocks(s17_w, 0o1))

        # Sec 18: Initialization Generator (16 oct, 2000-5057)
        # Packs IG (2000-2353), IA (2354-3457), ID (3460-3525 DD + 3526-4273 IN..CF53 from 50100),
        # ON (4274-4460), and TG (4461-5050, Tape Handler relocated to 00210).
        s18_mem = [0] * 0o10000
        for cmd in [
            "./stpaulasm examples/use/init_gen_1103a.use",
            "./stpaulasm examples/use/init_sec1_1103a.use",
            "./stpaulasm examples/use/init_sec2_1103a.use",
            "./stpaulasm examples/use/obj_ctrl_1103a.use",
        ]:
            run(f"{cmd} -o {tmp_lst}")
            load_lst_into_mem(tmp_lst, s18_mem, 0o2000, 0o5060)
        # Build ID46..ID613 (03526..04273, 546 oct words): IN..CF52 from lib_inner_read_1103a.use
        ir_lines = open("examples/use/lib_inner_read_1103a.use").read().splitlines()
        id_src = [
            "      RE    ID3460",
            "      RE    IN2016",
            "      RE    DR2030",
            "      RE    BM2117",
            "      RE    ST2147",
            "      RE    PS2164",
            "      RE    SC2251",
            "      RE    MF2261",
            "      RE    TB2270",
            "      RE    EP2302",
            "      RE    GG2321",
            "      RE    CF2511",
            "      RE    NT660",
            "      RE    XX661",
            "      RE    CC666",
            "      RE    FX1000",
            "      RE    BF1",
            "      RE    GT210",
            "      RE    PR77250",
            "      IA    ID46    IN",
        ]
        skip_ir = True
        id_cur = 0o46
        sub_bases = {
            "IN": 0o46, "DR": 0o60, "BM": 0o147, "ST": 0o177, "PS": 0o214,
            "SC": 0o301, "MF": 0o311, "TB": 0o320, "EP": 0o332, "GG": 0o351,
            "CF": 0o541,
        }
        in_cf = False
        for ln in ir_lines:
            if ln.startswith("IN0 "):
                id_src.append("0     " + ln[6:])
                skip_ir = False
                continue
            if skip_ir:
                continue
            s = ln.strip()
            if s.startswith("IA "):
                parts = s.split()
                reg = parts[1]
                if reg in sub_bases:
                    id_src.append(f"      IA    ID{sub_bases[reg]:o}    {reg}")
                    in_cf = (reg == "CF")
                else:
                    break
            elif s.startswith("CA "):
                if in_cf:
                    id_src.append("      CA    ID614")
                    break
                continue
            elif in_cf and s.startswith("53 "):
                # Per PX 1790 Vol. III p. 1656, CF in Sec 2 of Init ends at CF52 (53 oct words)
                id_src.append("      CA    ID614")
                break
            else:
                id_src.append(ln)
        id_use = os.path.join(td, "init_sec2_in_cf.use")
        open(id_use, "w").write("\n".join(id_src) + "\nEND.\n")
        run(f"./stpaulasm {id_use} -o {tmp_lst}")
        load_lst_into_mem(tmp_lst, s18_mem, 0o3526, 0o4274)
        # Relocated Object Program Tape Handler at TG4461 (operating at TH210)
        run(f"./stpaulasm examples/use/tape_handler_1103a.use -b 210 -D IA=00000 -o {tmp_lst}")
        th_mem = [0] * 0o1000
        load_lst_into_mem(tmp_lst, th_mem, 0o210, 0o600)
        for i in range(0o370):
            s18_mem[0o4461 + i] = th_mem[0o210 + i]
        add_section(18, "Initialization Generator", "16", pad_blocks(s18_mem[0o2000:0o5060], 0o16))

        # Sec 19: Set-up Processor (1 oct, 7230-7417)
        s19_w = assemble_slice(["./stpaulasm examples/use/proc_setup_1103a.use -b 7230"], 0o7230, 0o7230 + BLOCK_WORDS, tmp_lst)
        add_section(19, "Set-up Processor", "1", pad_blocks(s19_w, 0o1))

        # Sec 20: Processor (6 oct, 653-2172)
        s20_w = assemble_slice(["./stpaulasm examples/use/proc_1103a.use -b 653"], 0o653, 0o653 + 6 * BLOCK_WORDS, tmp_lst)
        # Match TC0 (# blocks in Sec 21) to actual 20 oct (16 dec) blocks including END OF ENTRY
        tc0_hits = [i for i, w in enumerate(s20_w) if w == 0o000170000000]
        assert len(tc0_hits) == 1, f"Expected unique TC0 (00 01700 00000) in Sec 20, got {len(tc0_hits)}"
        s20_w[tc0_hits[0]] = 0o000200000000
        add_section(20, "Processor", "6", pad_blocks(s20_w, 0o6))

        # Sec 21: Fixed Library Routines (20 oct = 16 dec, 50002-50112 + END OF ENTRY sentinel)
        # Each routine must start on a 120-word block boundary for proc's CR reader (BC1).
        perm_lib_blocks = []
        for name in [
            "flexpt", "genpow", "varexp", "ln", "exp", "sqrt",
            "fpprint", "inner_list", "inner_read", "intprint",
        ]:
            run(f"./stpaulasm examples/use/lib_{name}_1103a.use -t {tmp_tap} -o {tmp_lst}")
            ws = read_tap_words(tmp_tap)
            for i in range(0, len(ws), BLOCK_WORDS):
                perm_lib_blocks.append((ws[i : i + BLOCK_WORDS] + [Z] * BLOCK_WORDS)[:BLOCK_WORDS])
        perm_lib_blocks.append([0o305027015131, 0o013050665473] + [Z] * (BLOCK_WORDS - 2))
        add_section(21, "Fixed Library Routines", "20", perm_lib_blocks)

        # Sec 22: Set-up Listing (1 oct, 7230-7417)
        s22_w = assemble_slice(["./stpaulasm examples/use/list_setup_1103a.use -b 7230"], 0o7230, 0o7230 + BLOCK_WORDS, tmp_lst)
        add_section(22, "Set-up Listing", "1", pad_blocks(s22_w, 0o1))

        # Sec 23: Listing Routine (12 oct, 653-3027)
        s23_w = assemble_slice(["./stpaulasm examples/use/list_phase_1103a.use -b 653"], 0o653, 0o653 + 10 * BLOCK_WORDS, tmp_lst)
        add_section(23, "Listing Routine", "12", pad_blocks(s23_w, 0o12))

    all_blocks = []
    print(f"{'Sec':>3}  {'Title':<40}  {'Blk(oct)':>8}  {'Start(oct)':>10}")
    print("-" * 68)
    for num, title, exp_oct, blks in sections:
        print(f"{num:>3}  {title:<40}  {len(blks):>8o}  {len(all_blocks):>10o}")
        all_blocks.extend(blks)
    print("-" * 68)
    print(f"Total: {len(all_blocks)} decimal ({len(all_blocks):o} octal) blocks, {len(all_blocks)*726} bytes")
    write_tap(out_path, all_blocks)
    print(f"Wrote {out_path}")


def write_empty_library_tape(out_path):
    """Write a minimal WFUA05-formatted empty user Library Tape for Uniservo 2."""
    lib_blk0 = [0] * BLOCK_WORDS
    lib_blk0[20:24] = [0o010146342501, 0o016624523001, 0o463425010101, 0o262466010101]
    lib_blk1 = [0o463425010101, 0o262466010101] + [0] * (BLOCK_WORDS - 2)
    lib_blk2 = [0, 0o313446300104] + [0] * (BLOCK_WORDS - 2)
    lib_blk3 = [0, 0o656725546650] + [0] * (BLOCK_WORDS - 2)
    lib_blk4 = [0o010146342501] + [0] * (BLOCK_WORDS - 1)
    blocks = [
        lib_blk0,
        lib_blk1,
        [0] * BLOCK_WORDS,
        lib_blk2,
        lib_blk3,
        lib_blk4,
        [Z] * BLOCK_WORDS,
    ]
    write_tap(out_path, blocks)
    print(f"Wrote {out_path} ({len(blocks)} blocks, {len(blocks)*726} bytes)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", default="u1.tap", help="Output AWS tape path")
    ap.add_argument("--lib-output", default=None, help="Also write an empty WFUA05 user Library Tape (u2.tap)")
    ap.add_argument("--cores", type=int, choices=[1, 2, 3], default=1,
                    help="Object program core banks (PX 1790 Vol. I p. 199, addr 02555)")
    args = ap.parse_args()
    build_monolithic_u1(args.output, cores=args.cores)
    if args.lib_output:
        write_empty_library_tape(args.lib_output)
