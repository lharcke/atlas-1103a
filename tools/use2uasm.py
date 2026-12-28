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

def convert_use(lines, base_oct=0o40600, ia_oct=0o00000):
    out = [
        f"{'IA':6s}{'EQLS':6s}{ia_oct:05o}B",
        f"{'':6s}{'SETL':6s}{base_oct:05o}B      {base_oct:05o}B",
    ]
    reg_bases = {}
    defined_regs = set()
    ca_labels = set()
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
                b = reg_bases[cur_reg] + cur_idx
                out.append(f"{'':6s}{'SETL':6s}{b:05o}B      {b:05o}B")
            else:
                cur_reg = raw_reg
                cur_idx = 0
                if cur_reg in reg_bases:
                    b = reg_bases[cur_reg]
                    out.append(f"{'':6s}{'SETL':6s}{b:05o}B      {b:05o}B")
                elif re.match(r'^[A-Z]+[0-7]+$', cur_reg):
                    out.append(f"{'':6s}{'SETL':6s}{cur_reg:<12s}{cur_reg:<12s}")
            defined_regs.add(cur_reg)
            if exec_reg and exec_reg in reg_bases:
                defined_regs.add(exec_reg)
            continue
        if parts[0] == "CA" and len(parts) >= 2:
            end_lbl = parts[1]
            ca_labels.add(end_lbl)
            out.append(f"{end_lbl:<6s}{'EQLS':6s}{'L':12s}{'':12s}{comment[:44]}")
            if exec_reg and exec_reg in reg_bases:
                eb = reg_bases[exec_reg] + cur_idx
                em = re.match(r'^([A-Z]+)([0-7]+)$', end_lbl)
                if em:
                    out.append(f"{exec_reg + em.group(2):<6s}{'EQLS':6s}{eb:05o}B")
            cur_reg = None
            exec_reg = None
            continue
        if cur_reg is not None and OCT_RE.match(parts[0]) and len(parts) >= 2:
            cur_idx = int(parts[0], 8)
            parts = parts[1:]
        cand = f"{cur_reg}{cur_idx:o}" if (cur_reg and cur_idx > 0) else (cur_reg or "")
        if cand and cand in ca_labels:
            tag = ""
        else:
            tag = cand
        if exec_reg and exec_reg in reg_bases:
            etag = f"{exec_reg}{cur_idx:o}" if cur_idx > 0 else exec_reg
            eaddr = reg_bases[exec_reg] + cur_idx
            out.append(f"{etag:<6s}{'EQLS':6s}{eaddr:05o}B")
        op = parts[0]
        if len(op) == 1 and op in "01234567":
            op = "0" + op
        u = conv_operand(parts[1]) if len(parts) >= 2 else ""
        v = conv_operand(parts[2]) if len(parts) >= 3 else ""
        out.append(f"{tag:<6s}{op:<6s}{u:<12s}{v:<12s}{comment[:44]}")
        if cur_reg is not None:
            cur_idx += 1
    for rname, raddr in reg_bases.items():
        if rname not in defined_regs:
            for k in range(0o60):
                lbl = rname if k == 0 else f"{rname}{k:o}"
                out.append(f"{lbl:<6s}{'EQLS':6s}{raddr + k:05o}B")
    return "\n".join(out) + "\n"

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: use2uasm.py input.use [base_octal]")
    base = int(sys.argv[2], 8) if len(sys.argv) >= 3 else 0o40600
    with open(sys.argv[1], "r") as f:
        sys.stdout.write(convert_use(f.readlines(), base_oct=base))
