/*
 * u1103asm - Two-pass SLAP/USE symbolic assembler for UNIVAC Scientific 1103A
 * Part of Atlas - UNIVAC Scientific 1103A Emulator
 * Copyright (C) 2004-2026 Leif Harcke
 * Native POSIX port of the 2023 Windows assembler by Stephen W. Boyd.
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <https://gnu.org>.
 */

#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <ctype.h>
#include <math.h>

#define MAX_LINES      16384
#define MAX_SYMS       16384
#define MAX_LITS       1024
#define DRUM_BASE      040000
#define DRUM_WORDS     (4 * 4096)
#define WORD_MASK      0777777777777ULL
#define ADDR_MASK      077777U

typedef struct {
    char name[16];
    uint32_t exec_val;
    uint32_t stor_val;
    int is_eqls;
} Symbol;

typedef struct {
    char text[64];
    uint64_t val;
    uint32_t addr;
} Literal;

typedef struct {
    char raw[256];
    char tag[8];
    char op[8];
    char u[32];
    char v[32];
    char comment[128];
    int is_comment;
    int is_blank;
    int line_no;
} SrcLine;

typedef struct {
    const char *mnem;
    uint8_t opcode;     /* octal opcode 000..077 */
    int has_j;          /* accepts 0..3 or B/U/V/R suffix */
    int implicit_u;     /* e.g. LT0/LT1 sets j in U */
} OpcodeDef;

/* UNIVAC 1103A instruction table */
static const OpcodeDef op_table[] = {
    { "FP",  001, 0, 0 },
    { "FI",  002, 0, 0 },
    { "UP",  003, 0, 0 },
    { "NP",  004, 0, 0 },
    { "FR",  005, 1, 0 },
    { "NE",  005, 1, 0 },
    { "TP",  011, 0, 0 },
    { "TM",  012, 0, 0 },
    { "TN",  013, 0, 0 },
    { "IP",  014, 0, 0 },
    { "TU",  015, 0, 0 },
    { "TV",  016, 0, 0 },
    { "EF",  017, 0, 0 },
    { "RA",  021, 0, 0 },
    { "LT",  022, 1, 1 },
    { "RS",  023, 0, 0 },
    { "CC",  027, 0, 0 },
    { "SP",  031, 0, 0 },
    { "SA",  032, 0, 0 },
    { "SN",  033, 0, 0 },
    { "SS",  034, 0, 0 },
    { "AT",  035, 0, 0 },
    { "ST",  036, 0, 0 },
    { "RJ",  037, 0, 0 },
    { "IJ",  041, 0, 0 },
    { "TJ",  042, 0, 0 },
    { "EJ",  043, 0, 0 },
    { "QJ",  044, 0, 0 },
    { "MJ",  045, 1, 0 },
    { "SJ",  046, 0, 0 },
    { "ZJ",  047, 0, 0 },
    { "QT",  051, 0, 0 },
    { "QA",  052, 0, 0 },
    { "QS",  053, 0, 0 },
    { "LA",  054, 1, 0 },
    { "LQ",  055, 0, 0 },
    { "MS",  056, 1, 0 },
    { "PS",  057, 0, 0 },
    { "PR",  061, 0, 0 },
    { "PU",  063, 0, 0 },
    { "FA",  064, 0, 0 },
    { "FS",  065, 0, 0 },
    { "FM",  066, 0, 0 },
    { "FD",  067, 0, 0 },
    { "MP",  071, 0, 0 },
    { "MA",  072, 0, 0 },
    { "DV",  073, 0, 0 },
    { "SF",  074, 0, 0 },
    { "RP",  075, 1, 0 },
    { "ER",  076, 1, 0 },
    { "EW",  077, 1, 0 },
    { NULL,  0,   0, 0 }
};

static SrcLine lines[MAX_LINES];
static int num_lines = 0;

static Symbol syms[MAX_SYMS];
static int num_syms = 0;

static Literal lits[MAX_LITS];
static int num_lits = 0;

static uint64_t drum[DRUM_WORDS];
static uint8_t drum_written[DRUM_WORDS];
static int drum_used = 0;

static const uint8_t ascii_xs3_map[64] = {
    000, 055, 040, 035, 042, 061, 020, 040, /* 32..39:  !"#$%&' */
    017, 043, 041, 063, 062, 002, 022, 064, /* 40..47: ()*+,-./ */
    003, 004, 005, 006, 007, 010, 011, 012, /* 48..55: 01234567 */
    013, 014, 021, 016, 036, 037, 076, 023, /* 56..63: 89:;<=>? */
    056, 024, 025, 026, 027, 030, 031, 032, /* 64..71: @ABCDEFG */
    033, 034, 044, 045, 046, 047, 050, 051, /* 72..79: HIJKLMNO */
    052, 053, 054, 065, 066, 067, 070, 071, /* 80..87: PQRSTUVW */
    072, 073, 074, 077, 015, 001, 057, 040  /* 88..95: XYZ[\]^_ */
};

static uint8_t ascii_to_xs3(unsigned char c) {
    if (c >= 'a' && c <= 'z') c = (unsigned char)(c - 'a' + 'A');
    if (c >= 32 && c <= 95) return ascii_xs3_map[c - 32];
    return 000;
}

static void trim_right(char *s) {
    size_t n = strlen(s);
    while (n > 0 && (s[n - 1] == ' ' || s[n - 1] == '\t' || s[n - 1] == '\r' || s[n - 1] == '\n')) {
        s[--n] = '\0';
    }
}

static void extract_field(char *dst, size_t dst_sz, const char *src, size_t start, size_t width) {
    size_t slen = strlen(src);
    size_t copied = 0;
    if (start < slen) {
        size_t avail = slen - start;
        copied = (avail < width) ? avail : width;
        if (copied >= dst_sz) copied = dst_sz - 1;
        memcpy(dst, src + start, copied);
    }
    dst[copied] = '\0';
    trim_right(dst);
}

static void str_upper(char *s) {
    for (; *s; s++) *s = (char)toupper((unsigned char)*s);
}

static Symbol *find_sym(const char *name) {
    for (int i = 0; i < num_syms; i++) {
        if (strcmp(syms[i].name, name) == 0) return &syms[i];
    }
    return NULL;
}

static void add_sym(const char *name, uint32_t exec_val, uint32_t stor_val, int is_eqls, int line_no) {
    if (!name[0]) return;
    Symbol *s = find_sym(name);
    if (s) {
        fprintf(stderr, "Warning (line %d): duplicate symbol '%s'\n", line_no, name);
        return;
    }
    if (num_syms >= MAX_SYMS) {
        fprintf(stderr, "Error: symbol table overflow\n");
        exit(1);
    }
    strncpy(syms[num_syms].name, name, sizeof(syms[num_syms].name) - 1);
    syms[num_syms].name[sizeof(syms[num_syms].name) - 1] = '\0';
    syms[num_syms].exec_val = exec_val;
    syms[num_syms].stor_val = stor_val;
    syms[num_syms].is_eqls = is_eqls;
    num_syms++;
}

/* Parse literal constant text inside L(...) -> returns 36-bit value */
static uint64_t parse_literal_val(const char *inner) {
    char buf[32];
    strncpy(buf, inner, sizeof(buf) - 1);
    buf[sizeof(buf) - 1] = '\0';
    trim_right(buf);
    str_upper(buf);
    size_t len = strlen(buf);
    if (len == 0) return 0;

    int neg = 0;
    const char *p = buf;
    if (*p == '-') { neg = 1; p++; }
    else if (*p == '+') { p++; }

    uint64_t val = 0;
    if (len > 0 && buf[len - 1] == 'B') {
        char tmp[32];
        strncpy(tmp, p, sizeof(tmp) - 1);
        tmp[sizeof(tmp) - 1] = '\0';
        size_t tlen = strlen(tmp);
        if (tlen > 0 && tmp[tlen - 1] == 'B') tmp[tlen - 1] = '\0';
        val = strtoull(tmp, NULL, 8);
    } else {
        val = strtoull(p, NULL, 10);
    }
    if (neg) {
        val = (~val) & WORD_MASK; /* 1103A ones' complement */
    }
    return val & WORD_MASK;
}

static int register_literal(const char *field) {
    char f[64];
    strncpy(f, field, sizeof(f) - 1);
    f[sizeof(f) - 1] = '\0';
    trim_right(f);
    str_upper(f);

    if (strncmp(f, "L(", 2) != 0) return -1;
    char inner[64];
    strncpy(inner, f + 2, sizeof(inner) - 1);
    inner[sizeof(inner) - 1] = '\0';
    char *rp = strchr(inner, ')');
    if (rp) *rp = '\0';

    char cand[64];
    snprintf(cand, sizeof(cand), "L(%s)", inner);
    uint64_t val = parse_literal_val(inner);
    for (int i = 0; i < num_lits; i++) {
        if (strcmp(lits[i].text, cand) == 0) return i;
    }
    if (num_lits >= MAX_LITS) {
        fprintf(stderr, "Error: literal pool overflow\n");
        exit(1);
    }
    snprintf(lits[num_lits].text, sizeof(lits[num_lits].text), "L(%s)", inner);
    lits[num_lits].val = val;
    lits[num_lits].addr = 0;
    return num_lits++;
}
static int is_numeric_tok(const char *tok, size_t len) {
    if (len == 0) return 0;
    size_t n = (len > 1 && tok[len - 1] == 'B') ? len - 1 : len;
    for (size_t i = 0; i < n; i++) {
        if (!isdigit((unsigned char)tok[i])) return 0;
    }
    return 1;
}

/* Evaluate an address/constant expression in U or V */
static uint32_t eval_expr(const char *raw_expr, uint32_t exec_lc, uint32_t stor_lc, int pass, int line_no) {
    char expr[64];
    const char *p = raw_expr;
    while (*p == ' ') p++;
    strncpy(expr, p, sizeof(expr) - 1);
    expr[sizeof(expr) - 1] = '\0';
    trim_right(expr);
    str_upper(expr);

    if (expr[0] == '\0') return 0;

    /* Literal reference L(...) */
    if (strncmp(expr, "L(", 2) == 0) {
        int idx = register_literal(expr);
        if (idx >= 0) return lits[idx].addr & ADDR_MASK;
        return 0;
    }

    /* Check for + or - offset */
    char base_tok[64];
    int sign = 0;
    uint32_t offset = 0;
    char *plus = strchr(expr + 1, '+');
    char *minus = strchr(expr + 1, '-');
    char *op_pos = NULL;
    if (plus && (!minus || plus < minus)) { op_pos = plus; sign = 1; }
    else if (minus) { op_pos = minus; sign = -1; }

    if (op_pos) {
        size_t blen = (size_t)(op_pos - expr);
        if (blen >= sizeof(base_tok)) blen = sizeof(base_tok) - 1;
        memcpy(base_tok, expr, blen);
        base_tok[blen] = '\0';
        trim_right(base_tok);

        const char *rhs = op_pos + 1;
        while (*rhs == ' ') rhs++;
        size_t rlen = strlen(rhs);
        if (rlen > 0 && rhs[rlen - 1] == ')') rlen--;
        char rbuf[32];
        if (rlen >= sizeof(rbuf)) rlen = sizeof(rbuf) - 1;
        memcpy(rbuf, rhs, rlen);
        rbuf[rlen] = '\0';
        if (rlen > 0 && rbuf[rlen - 1] == 'B') {
            rbuf[rlen - 1] = '\0';
            offset = (uint32_t)strtoul(rbuf, NULL, 8);
        } else {
            offset = (uint32_t)strtoul(rbuf, NULL, 10);
        }
    } else {
        strncpy(base_tok, expr, sizeof(base_tok) - 1);
        base_tok[sizeof(base_tok) - 1] = '\0';
    }

    /* Strip trailing ')' used in SLAP octal notation e.g. 40000B) or 10B) */
    size_t blen = strlen(base_tok);
    if (blen > 0 && base_tok[blen - 1] == ')') {
        base_tok[--blen] = '\0';
    }

    /* Trailing '/' selects Storage counter instead of Execution counter */
    int use_stor = 0;
    if (blen > 0 && base_tok[blen - 1] == '/') {
        use_stor = 1;
        base_tok[--blen] = '\0';
    }

    uint32_t base_val = 0;
    if (strcmp(base_tok, "L") == 0) {
        base_val = use_stor ? stor_lc : exec_lc;
    } else if (strcmp(base_tok, "A") == 0) {
        base_val = 032000;
    } else if (strcmp(base_tok, "Q") == 0) {
        base_val = 031000;
    } else if (strcmp(base_tok, "FILL") == 0) {
        base_val = 030000;
    } else if (is_numeric_tok(base_tok, blen)) {
        if (blen > 0 && base_tok[blen - 1] == 'B') {
            base_tok[blen - 1] = '\0';
            base_val = (uint32_t)strtoul(base_tok, NULL, 8);
        } else {
            base_val = (uint32_t)strtoul(base_tok, NULL, 10);
        }
    } else {
        Symbol *s = find_sym(base_tok);
        if (s) {
            base_val = use_stor ? s->stor_val : s->exec_val;
        } else if (pass == 2) {
            fprintf(stderr, "Warning (line %d): undefined symbol '%s'\n", line_no, base_tok);
        }
    }

    int32_t res = (int32_t)base_val + sign * (int32_t)offset;
    return ((uint32_t)res) & ADDR_MASK;
}

static int lookup_mnemonic(const char *raw_op, uint8_t *op_out, uint32_t *j_out) {
    char op[16];
    strncpy(op, raw_op, sizeof(op) - 1);
    op[sizeof(op) - 1] = '\0';
    str_upper(op);

    /* Blank op -> opcode 00 */
    if (op[0] == '\0') {
        *op_out = 0;
        *j_out = 0;
        return 1;
    }

    /* Two-digit octal opcode e.g. "02", "15" */
    if (strlen(op) == 2 && op[0] >= '0' && op[0] <= '7' && op[1] >= '0' && op[1] <= '7') {
        *op_out = (uint8_t)strtoul(op, NULL, 8);
        *j_out = 0;
        return 1;
    }

    /* Exact match first */
    for (int i = 0; op_table[i].mnem; i++) {
        if (strcmp(op, op_table[i].mnem) == 0) {
            *op_out = op_table[i].opcode;
            *j_out = 0;
            return 1;
        }
    }

    /* 2-char mnemonic + 1-char j-modifier (0..3, B, U, V, R) */
    if (strlen(op) == 3) {
        char base[3] = { op[0], op[1], '\0' };
        char mod = op[2];
        for (int i = 0; op_table[i].mnem; i++) {
            if (strcmp(base, op_table[i].mnem) == 0) {
                *op_out = op_table[i].opcode;
                if (strcmp(base, "LT") == 0) {
                    switch (mod) {
                        case '0': case 'L': *j_out = 0; return 1;
                        case '1': case 'R': *j_out = 1; return 1;
                        default: break;
                    }
                } else {
                    switch (mod) {
                        case '0': *j_out = 0; return 1;
                        case '1': case 'V': *j_out = 1; return 1;
                        case '2': case 'U': *j_out = 2; return 1;
                        case '3': case 'B': case 'R': *j_out = 3; return 1;
                        default: break;
                    }
                }
            }
        }
    }

    return 0;
}

/* Parse B / B9..B33 octal constant */
static int parse_b_const(const char *raw_op, const char *raw_u, uint64_t *val_out) {
    char op[16];
    strncpy(op, raw_op, sizeof(op) - 1);
    op[sizeof(op) - 1] = '\0';
    str_upper(op);

    if (op[0] != 'B') return 0;
    int shift = 0;
    if (op[1] != '\0') {
        for (const char *p = op + 1; *p; p++) {
            if (!isdigit((unsigned char)*p)) return 0;
        }
        shift = atoi(op + 1);
    }

    char u[32];
    const char *p = raw_u;
    while (*p == ' ') p++;
    strncpy(u, p, sizeof(u) - 1);
    u[sizeof(u) - 1] = '\0';
    trim_right(u);
    str_upper(u);
    size_t ulen = strlen(u);
    if (ulen > 0 && u[ulen - 1] == ')') u[--ulen] = '\0';
    if (ulen > 0 && u[ulen - 1] == 'B') u[--ulen] = '\0';

    uint64_t val = (ulen > 0) ? strtoull(u, NULL, 8) : 0;
    if (shift > 0 && shift < 36) {
        val <<= shift;
    }
    *val_out = val & WORD_MASK;
    return 1;
}

/* Parse Lockheed SLAP F / F- floating-point constant: U = decimal, V = power-of-10 scale */
static int parse_f_const(const char *raw_op, const char *raw_u, const char *raw_v, uint64_t *val_out) {
    char op[16];
    strncpy(op, raw_op, sizeof(op) - 1);
    op[sizeof(op) - 1] = '\0';
    str_upper(op);

    int neg = 0;
    if (strcmp(op, "F") == 0) {
        neg = 0;
    } else if (strcmp(op, "F-") == 0) {
        neg = 1;
    } else {
        return 0;
    }

    char u[64], v[64];
    const char *pu = raw_u;
    while (*pu == ' ') pu++;
    strncpy(u, pu, sizeof(u) - 1);
    u[sizeof(u) - 1] = '\0';
    trim_right(u);
    if (u[0] == '-') { neg = !neg; memmove(u, u + 1, strlen(u)); }
    else if (u[0] == '+') { memmove(u, u + 1, strlen(u)); }

    const char *pv = raw_v;
    while (*pv == ' ') pv++;
    strncpy(v, pv, sizeof(v) - 1);
    v[sizeof(v) - 1] = '\0';
    trim_right(v);

    double mant_dec = (u[0] != '\0') ? strtod(u, NULL) : 0.0;
    int exp10 = (v[0] != '\0') ? atoi(v) : 0;
    double val = mant_dec * pow(10.0, (double)exp10);

    if (val == 0.0) {
        *val_out = 0ULL;
        return 1;
    }

    int bin_exp = 0;
    double norm = frexp(val, &bin_exp); /* 0.5 <= norm < 1.0, val = norm * 2^bin_exp */
    uint64_t mant27 = (uint64_t)llround(norm * (double)(1ULL << 27));
    if (mant27 >= (1ULL << 27)) {
        mant27 >>= 1;
        bin_exp++;
    }
    int biased = bin_exp + 128;
    if (biased < 0 || biased > 255) {
        *val_out = 0ULL;
        return 1;
    }
    uint64_t word = (((uint64_t)(biased & 0377)) << 27) | (mant27 & 0777777777ULL);
    if (neg) {
        word ^= WORD_MASK;
    }
    *val_out = word & WORD_MASK;
    return 1;
}

/* Parse Lockheed SLAP S[k] / S[k]- stated-point decimal constant:
 * U = decimal, V = power-of-10 scale, k = bit position of binary point from LSB (default 0) */
static int parse_s_const(const char *raw_op, const char *raw_u, const char *raw_v, uint64_t *val_out) {
    char op[16];
    strncpy(op, raw_op, sizeof(op) - 1);
    op[sizeof(op) - 1] = '\0';
    str_upper(op);

    if (op[0] != 'S') return 0;
    size_t olen = strlen(op);
    int neg = 0;
    if (olen > 1 && op[olen - 1] == '-') {
        neg = 1;
        op[--olen] = '\0';
    }
    int scale_bits = 0;
    if (olen > 1) {
        for (size_t i = 1; i < olen; i++) {
            if (!isdigit((unsigned char)op[i])) return 0;
        }
        scale_bits = atoi(op + 1);
    }

    char u[64], v[64];
    const char *pu = raw_u;
    while (*pu == ' ') pu++;
    strncpy(u, pu, sizeof(u) - 1);
    u[sizeof(u) - 1] = '\0';
    trim_right(u);
    if (u[0] == '-') { neg = !neg; memmove(u, u + 1, strlen(u)); }
    else if (u[0] == '+') { memmove(u, u + 1, strlen(u)); }

    const char *pv = raw_v;
    while (*pv == ' ') pv++;
    strncpy(v, pv, sizeof(v) - 1);
    v[sizeof(v) - 1] = '\0';
    trim_right(v);

    double mant_dec = (u[0] != '\0') ? strtod(u, NULL) : 0.0;
    int exp10 = (v[0] != '\0') ? atoi(v) : 0;
    double val = mant_dec * pow(10.0, (double)exp10);
    double scaled = ldexp(val, scale_bits);

    uint64_t mag = (uint64_t)llround(fabs(scaled)) & WORD_MASK;
    if (neg && mag != 0) {
        mag ^= WORD_MASK;
    }
    *val_out = mag & WORD_MASK;
    return 1;
}

/* Pack up to 6 XS-3 characters from raw line columns 12..17 */
static uint64_t encode_xs3_word(const char *raw_line) {
    size_t slen = strlen(raw_line);
    uint64_t word = 0;
    for (int i = 0; i < 6; i++) {
        char ch = (12 + (size_t)i < slen) ? raw_line[12 + i] : ' ';
        uint8_t code = ascii_to_xs3((unsigned char)ch);
        word = (word << 6) | (code & 0x3f);
    }
    return word & WORD_MASK;
}

static void store_drum(uint32_t stor_addr, uint64_t word) {
    if (stor_addr >= DRUM_BASE && stor_addr < DRUM_BASE + DRUM_WORDS) {
        uint32_t idx = stor_addr - DRUM_BASE;
        drum[idx] = word & WORD_MASK;
        drum_written[idx] = 1;
        drum_used = 1;
    }
}

static void make_out_path(char *dst, size_t dst_sz, const char *src, const char *ext) {
    const char *slash = strrchr(src, '/');
    const char *base = slash ? slash + 1 : src;
    const char *dot = strrchr(base, '.');
    size_t stem_len = dot ? (size_t)(dot - src) : strlen(src);
    if (stem_len + strlen(ext) + 1 > dst_sz) {
        stem_len = dst_sz - strlen(ext) - 1;
    }
    memcpy(dst, src, stem_len);
    strcpy(dst + stem_len, ext);
}

static void usage(void) {
    fprintf(stderr, "Usage: U1103asm src_file [-d drum_file]\n");
    exit(1);
}
int main(int argc, char *argv[]) {
    const char *src_path = NULL;
    const char *drum_path = NULL;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-d") == 0) {
            if (i + 1 >= argc) usage();
            drum_path = argv[++i];
        } else if (argv[i][0] == '-') {
            usage();
        } else if (!src_path) {
            src_path = argv[i];
        } else {
            usage();
        }
    }
    if (!src_path) usage();

    FILE *in = fopen(src_path, "r");
    if (!in) {
        perror(src_path);
        return 1;
    }

    char buf[512];
    int line_no = 0;
    while (fgets(buf, sizeof(buf), in) != NULL) {
        line_no++;
        trim_right(buf);
        if (num_lines >= MAX_LINES) {
            fprintf(stderr, "Error: too many source lines\n");
            fclose(in);
            return 1;
        }
        SrcLine *sl = &lines[num_lines++];
        memset(sl, 0, sizeof(*sl));
        sl->line_no = line_no;
        strncpy(sl->raw, buf, sizeof(sl->raw) - 1);

        if (buf[0] == '#') {
            sl->is_comment = 1;
            continue;
        }


        extract_field(sl->tag, sizeof(sl->tag), buf, 0, 6);
        extract_field(sl->op, sizeof(sl->op), buf, 6, 6);
        extract_field(sl->u, sizeof(sl->u), buf, 12, 12);
        extract_field(sl->v, sizeof(sl->v), buf, 24, 12);
        extract_field(sl->comment, sizeof(sl->comment), buf, 36, 44);
        str_upper(sl->tag);
        str_upper(sl->op);
    }
    fclose(in);

    /* ---------------- PASS 1: Symbol Table & Literal Collection ---------------- */
    uint32_t exec_lc = 010;
    uint32_t stor_lc = 010;

    for (int i = 0; i < num_lines; i++) {
        SrcLine *sl = &lines[i];
        if (sl->is_comment) continue;

        if (strcmp(sl->op, "END") == 0) {
            if (sl->tag[0]) add_sym(sl->tag, exec_lc, stor_lc, 0, sl->line_no);
            break;
        }

        if (strcmp(sl->op, "EQLS") == 0) {
            uint32_t val = eval_expr(sl->u, exec_lc, stor_lc, 1, sl->line_no);
            add_sym(sl->tag, val, val, 1, sl->line_no);
            continue;
        }

        if (strcmp(sl->op, "SETL") == 0) {
            if (sl->u[0]) {
                if (strcasecmp(sl->u, "E") == 0) stor_lc = exec_lc;
                else stor_lc = eval_expr(sl->u, exec_lc, stor_lc, 1, sl->line_no);
            }
            if (sl->v[0]) {
                if (strcasecmp(sl->v, "S") == 0) exec_lc = stor_lc;
                else exec_lc = eval_expr(sl->v, exec_lc, stor_lc, 1, sl->line_no);
            }
            if (sl->tag[0]) add_sym(sl->tag, exec_lc, stor_lc, 0, sl->line_no);
            continue;
        }

        if (sl->tag[0]) {
            add_sym(sl->tag, exec_lc, stor_lc, 0, sl->line_no);
        }

        if (strcmp(sl->op, "RSRV") == 0) {
            uint32_t du = eval_expr(sl->u, exec_lc, stor_lc, 1, sl->line_no);
            uint32_t dv = eval_expr(sl->v, exec_lc, stor_lc, 1, sl->line_no);
            stor_lc = (stor_lc + du) & ADDR_MASK;
            exec_lc = (exec_lc + dv) & ADDR_MASK;
            continue;
        }

        /* Collect literals in U or V for normal instructions */
        uint64_t dummy_const = 0;
        if (!parse_b_const(sl->op, sl->u, &dummy_const) &&
            !parse_f_const(sl->op, sl->u, sl->v, &dummy_const) &&
            !parse_s_const(sl->op, sl->u, sl->v, &dummy_const) &&
            strcmp(sl->op, "CALL") != 0) {
            if (strcmp(sl->op, "XS3") != 0) {
                char u_up[64], v_up[64];
                strncpy(u_up, sl->u, sizeof(u_up) - 1); u_up[63] = '\0'; str_upper(u_up);
                strncpy(v_up, sl->v, sizeof(v_up) - 1); v_up[63] = '\0'; str_upper(v_up);
                if (strncmp(u_up, "L(", 2) == 0) register_literal(u_up);
                if (strncmp(v_up, "L(", 2) == 0) register_literal(v_up);
            }
        }

        exec_lc = (exec_lc + 1) & ADDR_MASK;
        stor_lc = (stor_lc + 1) & ADDR_MASK;
    }

    /* Assign addresses to literal pool entries immediately following END */
    for (int i = 0; i < num_lits; i++) {
        lits[i].addr = (exec_lc + (uint32_t)i) & ADDR_MASK;
    }

    /* ---------------- PASS 2: Code Generation & Listing ---------------- */
    char lst_path[1024];
    make_out_path(lst_path, sizeof(lst_path), src_path, ".lst");
    FILE *lst = fopen(lst_path, "w");
    if (!lst) {
        perror(lst_path);
        return 1;
    }

    exec_lc = 010;
    stor_lc = 010;
    uint32_t start_addr = 0;

    for (int i = 0; i < num_lines; i++) {
        SrcLine *sl = &lines[i];
        if (sl->is_comment) {
            fprintf(lst, "%s\n", sl->raw);
            continue;
        }

        /* Format 80-column card image prefix for listing */
        char card80[81];
        memset(card80, ' ', 80);
        card80[80] = '\0';
        size_t rlen = strlen(sl->raw);
        if (rlen > 80) rlen = 80;
        memcpy(card80, sl->raw, rlen);

        if (strcmp(sl->op, "END") == 0) {
            start_addr = eval_expr(sl->u, exec_lc, stor_lc, 2, sl->line_no);
            uint8_t op_oct = 0;
            uint32_t u_oct = 0;
            uint32_t v_oct = 0;
            if (stor_lc != exec_lc) {
                fprintf(lst, "%s %05o %05o  %02o %05o %05o\n",
                        card80, stor_lc, exec_lc, op_oct, u_oct, v_oct);
            } else {
                fprintf(lst, "%s       %05o  %02o %05o %05o\n",
                        card80, exec_lc, op_oct, u_oct, v_oct);
            }
            break;
        }

        if (strcmp(sl->op, "EQLS") == 0) {
            fprintf(lst, "%s\n", card80);
            continue;
        }

        if (strcmp(sl->op, "SETL") == 0) {
            if (sl->u[0]) {
                if (strcasecmp(sl->u, "E") == 0) stor_lc = exec_lc;
                else stor_lc = eval_expr(sl->u, exec_lc, stor_lc, 2, sl->line_no);
            }
            if (sl->v[0]) {
                if (strcasecmp(sl->v, "S") == 0) exec_lc = stor_lc;
                else exec_lc = eval_expr(sl->v, exec_lc, stor_lc, 2, sl->line_no);
            }
            fprintf(lst, "%s\n", card80);
            continue;
        }

        if (strcmp(sl->op, "RSRV") == 0) {
            uint32_t du = eval_expr(sl->u, exec_lc, stor_lc, 2, sl->line_no);
            uint32_t dv = eval_expr(sl->v, exec_lc, stor_lc, 2, sl->line_no);
            if (stor_lc != exec_lc) {
                fprintf(lst, "%s %05o %05o\n", card80, stor_lc, exec_lc);
            } else {
                fprintf(lst, "%s       %05o\n", card80, exec_lc);
            }
            stor_lc = (stor_lc + du) & ADDR_MASK;
            exec_lc = (exec_lc + dv) & ADDR_MASK;
            continue;
        }

        uint64_t word = 0;
        if (strcmp(sl->op, "XS3") == 0) {
            word = encode_xs3_word(sl->raw);
        } else if (parse_b_const(sl->op, sl->u, &word)) {
            /* B / B9..B33 handled */
        } else if (parse_f_const(sl->op, sl->u, sl->v, &word)) {
            /* F / F- floating-point decimal constant handled */
        } else if (parse_s_const(sl->op, sl->u, sl->v, &word)) {
            /* S[k] / S[k]- stated-point decimal constant handled */
        } else if (strcmp(sl->op, "CALL") == 0) {
            uint32_t sub_addr = eval_expr(sl->u, exec_lc, stor_lc, 2, sl->line_no);
            uint32_t ret_addr = (sub_addr + 2U) & ADDR_MASK;
            word = (((uint64_t)037) << 30)
                 | (((uint64_t)ret_addr) << 15)
                 | ((uint64_t)sub_addr);
        } else {
            uint8_t op_code = 0;
            uint32_t j_val = 0;
            if (!lookup_mnemonic(sl->op, &op_code, &j_val)) {
                fprintf(stderr, "Warning (line %d): unknown mnemonic '%s'\n", sl->line_no, sl->op);
            }
            uint32_t u_val = eval_expr(sl->u, exec_lc, stor_lc, 2, sl->line_no);
            uint32_t v_val = eval_expr(sl->v, exec_lc, stor_lc, 2, sl->line_no);
            if (j_val != 0) {
                u_val = (u_val & 007777U) | ((j_val & 07U) << 12);
            }
            word = (((uint64_t)(op_code & 077)) << 30)
                 | (((uint64_t)(u_val & ADDR_MASK)) << 15)
                 | ((uint64_t)(v_val & ADDR_MASK));
        }

        store_drum(stor_lc, word);

        uint8_t op_oct = (uint8_t)((word >> 30) & 077);
        uint32_t u_oct = (uint32_t)((word >> 15) & 077777);
        uint32_t v_oct = (uint32_t)(word & 077777);

        if (stor_lc != exec_lc) {
            fprintf(lst, "%s %05o %05o  %02o %05o %05o\n",
                    card80, stor_lc, exec_lc, op_oct, u_oct, v_oct);
        } else {
            fprintf(lst, "%s       %05o  %02o %05o %05o\n",
                    card80, exec_lc, op_oct, u_oct, v_oct);
        }

        exec_lc = (exec_lc + 1) & ADDR_MASK;
        stor_lc = (stor_lc + 1) & ADDR_MASK;
    }

    /* Emit Constant Pool after END */
    for (int i = 0; i < num_lits; i++) {
        uint32_t s_addr = (stor_lc + (uint32_t)i) & ADDR_MASK;
        uint32_t e_addr = lits[i].addr;
        uint64_t w = lits[i].val;
        store_drum(s_addr, w);

        uint8_t op_oct = (uint8_t)((w >> 30) & 077);
        uint32_t u_oct = (uint32_t)((w >> 15) & 077777);
        uint32_t v_oct = (uint32_t)(w & 077777);

        char pool_line[96];
        memset(pool_line, ' ', 95);
        if (i == 0) memcpy(pool_line + 45, "CONSTANT POOL", 13);
        size_t tlen = strlen(lits[i].text);
        if (tlen > 12) tlen = 12;
        memcpy(pool_line + 69, lits[i].text, tlen);
        pool_line[(69 + tlen > 80) ? (69 + tlen) : 80] = '\0';

        const char *sep = (69 + tlen > 80) ? "" : " ";
        if (s_addr != e_addr) {
            fprintf(lst, "%s%s%05o %05o  %02o %05o %05o\n",
                    pool_line, sep, s_addr, e_addr, op_oct, u_oct, v_oct);
        } else {
            fprintf(lst, "%s%s      %05o  %02o %05o %05o\n",
                    pool_line, sep, e_addr, op_oct, u_oct, v_oct);
        }
    }

    fclose(lst);

    if (drum_path) {
        uint64_t out_drum[DRUM_WORDS];
        memset(out_drum, 0, sizeof(out_drum));
        FILE *rf = fopen(drum_path, "rb");
        if (rf) {
            size_t n = fread(out_drum, sizeof(out_drum[0]), DRUM_WORDS, rf);
            (void)n;
            fclose(rf);
        }
        for (uint32_t i = 0; i < DRUM_WORDS; i++) {
            if (drum_written[i])
                out_drum[i] = drum[i];
        }
        FILE *df = fopen(drum_path, "wb");
        if (!df) {
            perror(drum_path);
            return 1;
        }
        fwrite(out_drum, sizeof(out_drum[0]), DRUM_WORDS, df);
        fclose(df);
    }

    (void)start_addr;
    (void)drum_used;
    return 0;
}
