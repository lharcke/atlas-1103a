#!/usr/bin/env python3
"""Convert Remington Rand Univac St. Paul USE source (RE/IA/CA regions, octal U/V)
into 80-column SLAP/USE .uasm format for u1103asm."""
import re
import sys

OCT_RE = re.compile(r'^[0-7]+$')

def conv_operand(tok):
    tok = tok.strip()
    if not tok:
        return ""
    if tok == "(30000)":
        return "30000B"
    if tok == "(0)":
        return "0B"
    if re.match(r'^A[0-7]+$', tok):
        return tok[1:] + "B"
    if re.match(r'^Q[0-7]+$', tok):
        return f"{0o31000 + int(tok[1:], 8):05o}B"
    if re.match(r'^BU[0-7]+$', tok):
        return f"BU+{tok[2:]}B"
    m_off = re.match(r'^(NN|CN|CL|CM|LA)([13]0000)$', tok)
    if m_off:
        return f"{m_off.group(1)}+{m_off.group(2)}B"
    if OCT_RE.match(tok):
        return tok + "B"
    return tok

def convert_use(lines, base_oct=0o40600, ia_oct=0o00000, drum_load_oct=None):
    def stage(addr):
        if drum_load_oct is not None and addr < 0o40000:
            return drum_load_oct + (addr - base_oct)
        return addr

    init_loc = stage(base_oct)
    out = [
        f"{'IA':6s}{'EQLS':6s}{ia_oct:05o}B",
        f"{'':6s}{'SETL':6s}{init_loc:05o}B      {init_loc:05o}B",
    ]
    reg_bases = {}
    defined_regs = set()
    ca_labels = set()
    emitted_syms = {"IA"}
    def emit_eqls(sym, expr, cmt=""):
        sym = sym[:5]
        if sym in emitted_syms:
            return
        emitted_syms.add(sym)
        lhs = f"{sym:<6s}" if len(sym) < 6 else f"{sym} "
        tail = ("                  " + cmt[:44]) if cmt else ""
        out.append(f"{lhs}{'EQLS':6s}{expr}{tail}")
    cur_reg = None
    exec_reg = None
    cur_idx = 0
    for raw in lines:
        line = raw.rstrip("\r\n")
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            out.append(line)
            continue
        comment = ""
        code = line
        if ";" in line:
            code, comment = line.split(";", 1)
            comment = comment.strip()
        parts = code.strip().split()
        if not parts:
            continue
        if parts[0] == "RE" and len(parts) >= 2:
            m = re.match(r'^([A-Z]+)([0-7]+)$', parts[1])
            if m:
                reg_bases[m.group(1)] = int(m.group(2), 8)
            continue
        if parts[0] == "IA" and len(parts) >= 2:
            raw_reg = parts[1]
            exec_reg = parts[2] if len(parts) >= 3 else None
            m_cont = re.match(r'^([A-Z]+)([0-7]+)$', raw_reg)
            if m_cont and m_cont.group(1) in reg_bases:
                cur_reg = m_cont.group(1)
                cur_idx = int(m_cont.group(2), 8)
                sb = stage(reg_bases[cur_reg] + cur_idx)
                out.append(f"{'':6s}{'SETL':6s}{sb:05o}B      {sb:05o}B")
            else:
                cur_reg = raw_reg
                cur_idx = 0
                if cur_reg in reg_bases:
                    sb = stage(reg_bases[cur_reg])
                    out.append(f"{'':6s}{'SETL':6s}{sb:05o}B      {sb:05o}B")
                elif re.match(r'^[A-Z]+[0-7]+$', cur_reg):
                    out.append(f"{'':6s}{'SETL':6s}{cur_reg:<12s}{cur_reg:<12s}")
            defined_regs.add(cur_reg)
            if exec_reg and exec_reg in reg_bases:
                defined_regs.add(exec_reg)
            continue
        if len(parts) >= 3 and OCT_RE.match(parts[0]) and parts[1] == "CA":
            m_res = re.match(r'^([A-Z]+)([0-7]+)$', parts[2])
            if m_res and m_res.group(1) in reg_bases:
                cur_reg = m_res.group(1)
                cur_idx = int(m_res.group(2), 8)
                for k in range(cur_idx, 0o32):
                    raddr_k = reg_bases[cur_reg] + k
                    emit_eqls(f"{cur_reg}{k:o}", f"{raddr_k:05o}B")
            continue
        if parts[0] == "CA" and len(parts) >= 2:
            end_lbl = parts[1]
            if end_lbl != cur_reg:
                ca_labels.add(end_lbl)
            if drum_load_oct is not None and cur_reg in reg_bases and reg_bases[cur_reg] < 0o40000:
                eb = reg_bases[cur_reg] + cur_idx
                emit_eqls(end_lbl, f"{eb:05o}B", comment)
            else:
                emit_eqls(end_lbl, f"{'L':12s}", comment)
            if exec_reg and exec_reg in reg_bases:
                eb = reg_bases[exec_reg] + cur_idx
                em = re.match(r'^([A-Z]+)([0-7]+)$', end_lbl)
                if em:
                    emit_eqls(exec_reg + em.group(2), f"{eb:05o}B")
            cur_reg = None
            exec_reg = None
            continue
        if cur_reg is not None and OCT_RE.match(parts[0]) and len(parts) >= 2:
            cur_idx = int(parts[0], 8)
            parts = parts[1:]
        cand = f"{cur_reg}{cur_idx:o}" if (cur_reg and cur_idx > 0) else (cur_reg or "")
        if cand and (cand in emitted_syms or (cur_idx > 0 and cand in ca_labels)):
            tag = ""
        else:
            tag = cand
            if tag:
                emitted_syms.add(tag)
        if exec_reg and exec_reg in reg_bases:
            etag = f"{exec_reg}{cur_idx:o}" if cur_idx > 0 else exec_reg
            eaddr = reg_bases[exec_reg] + cur_idx
            emit_eqls(etag, f"{eaddr:05o}B")
        op = parts[0]
        if len(op) == 1 and op in "01234567":
            op = "0" + op
        u = conv_operand(parts[1]) if len(parts) >= 2 else ""
        v = conv_operand(parts[2]) if len(parts) >= 3 else ""
        if drum_load_oct is not None and tag and cur_reg in reg_bases and reg_bases[cur_reg] < 0o40000:
            caddr = reg_bases[cur_reg] + cur_idx
            emit_eqls(tag, f"{caddr:05o}B")
            out.append(f"{'':6s}{op:<6s}{u:<12s}{v:<12s}{comment[:44]}")
        else:
            out.append(f"{tag:<6s}{op:<6s}{u:<12s}{v:<12s}{comment[:44]}")
        if cur_reg is not None:
            cur_idx += 1
    ext_refs = {}
    for line_out in out:
        for tok in re.findall(r'\b([A-Z]+)([0-7]+)\b', line_out):
            if tok[0] in reg_bases and tok[0] not in defined_regs:
                ext_refs.setdefault(tok[0], set()).add(int(tok[1], 8))
    for rname, raddr in reg_bases.items():
        if rname not in defined_regs:
            offs = {0} | ext_refs.get(rname, set())
            for k in sorted(offs):
                lbl = rname if k == 0 else f"{rname}{k:o}"
                emit_eqls(lbl, f"{raddr + k:05o}B")
            if 0 in ext_refs.get(rname, set()):
                emit_eqls(f"{rname}0", f"{raddr:05o}B")
    return "\n".join(out) + "\n"

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: use2uasm.py input.use [base_octal] [--drum-load drum_octal]")
    base = 0o40600
    drum_load = None
    args = sys.argv[2:]
    i = 0
    while i < len(args):
        if args[i] == "--drum-load" and i + 1 < len(args):
            drum_load = int(args[i + 1], 8)
            i += 2
        else:
            base = int(args[i], 8)
            i += 1
    with open(sys.argv[1], "r") as f:
        sys.stdout.write(convert_use(f.readlines(), base_oct=base, drum_load_oct=drum_load))
