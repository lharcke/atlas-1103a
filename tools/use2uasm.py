#!/usr/bin/env python3
"""Convert Remington Rand Univac St. Paul USE source (IA/CA regions, octal U/V)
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
    if re.match(r'^A[0-7]+$', tok):
        return tok[1:] + "B"
    if OCT_RE.match(tok):
        return tok + "B"
    return tok

def convert_use(lines, base_oct=0o40600, ia_oct=0o00000):
    out = [
        f"{'IA':6s}{'EQLS':6s}{ia_oct:05o}B",
        f"{'':6s}{'SETL':6s}{base_oct:05o}B      {base_oct:05o}B",
    ]
    cur_reg = None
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
        if parts[0] == "IA" and len(parts) >= 2:
            cur_reg = parts[1]
            cur_idx = 0
            continue
        if parts[0] == "CA" and len(parts) >= 2:
            end_lbl = parts[1]
            out.append(f"{end_lbl:<6s}{'EQLS':6s}{'L':12s}{'':12s}{comment[:44]}")
            cur_reg = None
            continue
        if cur_reg is not None and OCT_RE.match(parts[0]) and len(parts) >= 2:
            cur_idx = int(parts[0], 8)
            parts = parts[1:]
        tag = f"{cur_reg}{cur_idx:o}" if (cur_reg and cur_idx > 0) else (cur_reg or "")
        op = parts[0]
        if len(op) == 1 and op in "01234567":
            op = "0" + op
        u = conv_operand(parts[1]) if len(parts) >= 2 else ""
        v = conv_operand(parts[2]) if len(parts) >= 3 else ""
        out.append(f"{tag:<6s}{op:<6s}{u:<12s}{v:<12s}{comment[:44]}")
        if cur_reg is not None:
            cur_idx += 1
    return "\n".join(out) + "\n"

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: use2uasm.py input.use [base_octal]")
    base = int(sys.argv[2], 8) if len(sys.argv) >= 3 else 0o40600
    with open(sys.argv[1], "r") as f:
        sys.stdout.write(convert_use(f.readlines(), base_oct=base))
