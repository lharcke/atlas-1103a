/*
 * stpaulasm - Native St. Paul RECO / UNICODE Regional Assembler for UNIVAC 1103A
 * Part of Atlas - UNIVAC Scientific 1103A Emulator
 * Copyright (C) 2004-2026 Leif Harcke
 *
 * Implements the Remington Rand Univac St. Paul Regional Coding dialect
 * documented in PX 18 / PX 40 (1956) and PX 1790 (1961):
 *   RE <reg><oct>            Define base octal address of a region
 *   IA <reg>[<oct>] [exec]   Begin emitting words in region (optional exec alias)
 *   CA <reg><oct>            Close region and define closing symbol
 *   <oct> CA <reg><oct>      Reserve words in region up to closing offset
 */

#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <ctype.h>
#include <math.h>

#define MAX_LINES   16384
#define MAX_REGIONS 512
#define MAX_SYMS    16384
#define MEM_WORDS   32768
#define DRUM_BASE   040000U
#define DRUM_WORDS  16384U
#define WORD_MASK   0777777777777ULL
#define ADDR_MASK   077777U

typedef struct {
    char name[16];
    uint32_t base;
    int defined_ia;
} Region;

typedef struct {
    char name[16];
    uint32_t addr;
} Symbol;

typedef struct {
    char raw[256];
    char comment[128];
    char tok[6][64];
    int ntok;
    int line_no;
} SrcLine;

typedef struct {
    const char *mnem;
    uint8_t opcode;
} OpcodeDef;

static const OpcodeDef op_table[] = {
    { "FP", 001 }, { "FI", 002 }, { "UP", 003 }, { "NP", 004 },
    { "FR", 005 }, { "NE", 005 }, { "TP", 011 }, { "TM", 012 },
    { "TN", 013 }, { "IP", 014 }, { "TU", 015 }, { "TV", 016 },
    { "EF", 017 }, { "RA", 021 }, { "LT", 022 }, { "RS", 023 },
    { "CC", 027 }, { "SP", 031 }, { "SA", 032 }, { "SN", 033 },
    { "SS", 034 }, { "AT", 035 }, { "ST", 036 }, { "RJ", 037 },
    { "IJ", 041 }, { "TJ", 042 }, { "EJ", 043 }, { "QJ", 044 },
    { "MJ", 045 }, { "SJ", 046 }, { "ZJ", 047 }, { "QT", 051 },
    { "QA", 052 }, { "QS", 053 }, { "LA", 054 }, { "LQ", 055 },
    { "MS", 056 }, { "PS", 057 }, { "PR", 061 }, { "PU", 063 },
    { "FA", 064 }, { "FS", 065 }, { "FM", 066 }, { "FD", 067 },
    { "MP", 071 }, { "MA", 072 }, { "DV", 073 }, { "SF", 074 },
    { "RP", 075 }, { "ER", 076 }, { "EW", 077 }, { NULL, 0 }
};

static SrcLine lines[MAX_LINES];
static int num_lines = 0;
static Region regions[MAX_REGIONS];
static int num_regions = 0;
static Symbol syms[MAX_SYMS];
static int num_syms = 0;

static uint64_t mem_word[MEM_WORDS];
static uint8_t mem_used[MEM_WORDS];
typedef struct { uint32_t after_addr; uint64_t word; } FlagWord;
static FlagWord flag_words[1024];
static int num_flag_words = 0;
static int err_count = 0;
static int warn_count = 0;
static void trim_right(char *s) {
    size_t n = strlen(s);
    while (n > 0 && (s[n - 1] == ' ' || s[n - 1] == '\t' || s[n - 1] == '\r' || s[n - 1] == '\n'))
        s[--n] = '\0';
}

static void str_upper(char *s) {
    for (; *s; s++) *s = (char)toupper((unsigned char)*s);
}

static int is_octal_str(const char *s) {
    if (!s || !*s) return 0;
    for (; *s; s++) {
        if (*s < '0' || *s > '7') return 0;
    }
    return 1;
}

static int split_reg_oct(const char *tok, char *reg_out, size_t reg_sz, uint32_t *off_out, int *has_digits) {
    size_t i = 0;
    while (tok[i] >= 'A' && tok[i] <= 'Z') i++;
    if (i == 0 || i >= reg_sz) return 0;
    if (tok[i] == '\0') {
        memcpy(reg_out, tok, i);
        reg_out[i] = '\0';
        *off_out = 0;
        *has_digits = 0;
        return 1;
    }
    if (!is_octal_str(tok + i)) return 0;
    memcpy(reg_out, tok, i);
    reg_out[i] = '\0';
    *off_out = (uint32_t)strtoul(tok + i, NULL, 8);
    *has_digits = 1;
    return 1;
}

static Region *find_region(const char *name) {
    for (int i = 0; i < num_regions; i++) {
        if (strcmp(regions[i].name, name) == 0) return &regions[i];
    }
    return NULL;
}

static void add_region(const char *name, uint32_t base, int line_no) {
    Region *r = find_region(name);
    if (r) {
        r->base = base & ADDR_MASK;
        return;
    }
    if (num_regions >= MAX_REGIONS) {
        fprintf(stderr, "Error (line %d): region table overflow\n", line_no);
        exit(1);
    }
    strncpy(regions[num_regions].name, name, sizeof(regions[num_regions].name) - 1);
    regions[num_regions].name[sizeof(regions[num_regions].name) - 1] = '\0';
    regions[num_regions].base = base & ADDR_MASK;
    regions[num_regions].defined_ia = 0;
    num_regions++;
}

static Symbol *find_sym(const char *name) {
    for (int i = 0; i < num_syms; i++) {
        if (strcmp(syms[i].name, name) == 0) return &syms[i];
    }
    return NULL;
}

static void add_sym(const char *name, uint32_t addr, int line_no) {
    if (!name || !name[0]) return;
    Symbol *s = find_sym(name);
    if (s) {
        if (s->addr != (addr & ADDR_MASK)) {
            fprintf(stderr, "Warning (line %d): duplicate symbol '%s' (%05o vs %05o)\n",
                    line_no, name, s->addr, addr & ADDR_MASK);
            warn_count++;
        }
        return;
    }
    if (num_syms >= MAX_SYMS) {
        fprintf(stderr, "Error (line %d): symbol table overflow\n", line_no);
        exit(1);
    }
    strncpy(syms[num_syms].name, name, sizeof(syms[num_syms].name) - 1);
    syms[num_syms].name[sizeof(syms[num_syms].name) - 1] = '\0';
    syms[num_syms].addr = addr & ADDR_MASK;
    num_syms++;
}

static uint32_t eval_operand(const char *raw, uint32_t cur_addr, int pass, int line_no) {
    if (!raw || !raw[0]) return 0;
    char expr[64];
    strncpy(expr, raw, sizeof(expr) - 1);
    expr[sizeof(expr) - 1] = '\0';
    str_upper(expr);

    if (strcmp(expr, "(30000)") == 0) return 030000U;
    if (strcmp(expr, "(0)") == 0) return 0U;

    char base_tok[64];
    int sign = 0;
    uint32_t off = 0;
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
        char rhs[32];
        strncpy(rhs, op_pos + 1, sizeof(rhs) - 1);
        rhs[sizeof(rhs) - 1] = '\0';
        size_t rlen = strlen(rhs);
        if (rlen > 1 && rhs[rlen - 1] == 'B') rhs[--rlen] = '\0';
        if (!is_octal_str(rhs) && pass == 2) {
            fprintf(stderr, "Warning (line %d): non-octal offset '%s'\n", line_no, rhs);
            warn_count++;
        }
        off = (uint32_t)strtoul(rhs, NULL, 8);
    } else {
        strncpy(base_tok, expr, sizeof(base_tok) - 1);
        base_tok[sizeof(base_tok) - 1] = '\0';
    }

    uint32_t bval = 0;
    char rname[16];
    uint32_t roff = 0;
    int has_dig = 0;

    if (strcmp(base_tok, "L") == 0) {
        bval = cur_addr;
    } else if (strcmp(base_tok, "A") == 0) {
        bval = 032000U;
    } else if (strcmp(base_tok, "Q") == 0) {
        bval = 031000U;
    } else if (is_octal_str(base_tok)) {
        bval = (uint32_t)strtoul(base_tok, NULL, 8);
    } else if (base_tok[0] == 'A' && is_octal_str(base_tok + 1) && !find_sym(base_tok)) {
        bval = 032000U + (uint32_t)strtoul(base_tok + 1, NULL, 8);
    } else if (base_tok[0] == 'Q' && is_octal_str(base_tok + 1) && !find_region("Q")) {
        bval = 031000U + (uint32_t)strtoul(base_tok + 1, NULL, 8);
    } else {
        Symbol *s = find_sym(base_tok);
        if (s) {
            bval = s->addr;
        } else if (split_reg_oct(base_tok, rname, sizeof(rname), &roff, &has_dig)) {
            Region *r = find_region(rname);
            if (r) {
                bval = (r->base + roff) & ADDR_MASK;
            } else if (pass == 2) {
                fprintf(stderr, "Warning (line %d): undefined symbol '%s'\n", line_no, base_tok);
                warn_count++;
            }
        } else if (pass == 2) {
            fprintf(stderr, "Warning (line %d): undefined symbol '%s'\n", line_no, base_tok);
            warn_count++;
        }
    }

    int32_t res = (int32_t)bval + sign * (int32_t)off;
    return ((uint32_t)res) & ADDR_MASK;
}

static int lookup_op(const char *raw_op, uint8_t *op_out, uint32_t *j_out) {
    char op[16];
    strncpy(op, raw_op, sizeof(op) - 1);
    op[sizeof(op) - 1] = '\0';
    str_upper(op);

    if (strlen(op) == 1 && op[0] >= '0' && op[0] <= '7') {
        *op_out = (uint8_t)(op[0] - '0');
        *j_out = 0;
        return 1;
    }
    if (strlen(op) == 2 && op[0] >= '0' && op[0] <= '7' && op[1] >= '0' && op[1] <= '7') {
        *op_out = (uint8_t)strtoul(op, NULL, 8);
        *j_out = 0;
        return 1;
    }
    for (int i = 0; op_table[i].mnem; i++) {
        if (strcmp(op, op_table[i].mnem) == 0) {
            *op_out = op_table[i].opcode;
            *j_out = 0;
            return 1;
        }
    }
    if (strlen(op) == 3) {
        char base[3] = { op[0], op[1], '\0' };
        char mod = op[2];
        for (int i = 0; op_table[i].mnem; i++) {
            if (strcmp(base, op_table[i].mnem) == 0) {
                *op_out = op_table[i].opcode;
                if (strcmp(base, "LT") == 0) {
                    if (mod == '0' || mod == 'L') { *j_out = 0; return 1; }
                    if (mod == '1' || mod == 'R') { *j_out = 1; return 1; }
                } else {
                    if (mod == '0') { *j_out = 0; return 1; }
                    if (mod == '1' || mod == 'V') { *j_out = 1; return 1; }
                    if (mod == '2' || mod == 'U') { *j_out = 2; return 1; }
                    if (mod == '3' || mod == 'B' || mod == 'R') { *j_out = 3; return 1; }
                }
            }
        }
    }
    return 0;
}
static int parse_reco_de(SrcLine *sl, int p_idx, uint64_t *word_out) {
    if (strcmp(sl->tok[p_idx], "DE") != 0 || p_idx + 3 >= sl->ntok) return 0;
    const char *m_str = sl->tok[p_idx + 1];
    const char *p_str = sl->tok[p_idx + 2];
    const char *s_str = sl->tok[p_idx + 3];
    int neg = 0;
    if (*m_str == '-') { neg = 1; m_str++; }
    else if (*m_str == '+') { m_str++; }
    double mant = strtod(m_str, NULL);
    int exp10 = atoi(p_str);
    double val = mant * pow(10.0, (double)exp10);
    if (strcmp(s_str, "F") == 0) {
        if (val == 0.0) { *word_out = 0ULL; return 1; }
        int bexp = 0;
        double norm = frexp(val, &bexp);
        uint64_t m27 = (uint64_t)llround(norm * (double)(1ULL << 27));
        if (m27 >= (1ULL << 27)) { m27 >>= 1; bexp++; }
        int biased = bexp + 128;
        if (biased < 0 || biased > 255) { *word_out = 0ULL; return 1; }
        uint64_t w = (((uint64_t)(biased & 0377)) << 27) | (m27 & 0777777777ULL);
        if (neg) w ^= WORD_MASK;
        *word_out = w & WORD_MASK;
        return 1;
    }
    int s_bits = atoi(s_str);
    double scaled = ldexp(val, s_bits);
    uint64_t mag = (uint64_t)llround(fabs(scaled)) & WORD_MASK;
    if (neg && mag != 0) mag ^= WORD_MASK;
    *word_out = mag & WORD_MASK;
    return 1;
}

static void make_default_lst(char *dst, size_t dst_sz, const char *src) {
    const char *slash = strrchr(src, '/');
    const char *base = slash ? slash + 1 : src;
    const char *dot = strrchr(base, '.');
    size_t len = dot ? (size_t)(dot - src) : strlen(src);
    if (len + 5 > dst_sz) len = dst_sz - 5;
    memcpy(dst, src, len);
    strcpy(dst + len, ".lst");
}

static void write_tap_blocks(const char *tap_path) {
    FILE *tf = fopen(tap_path, "wb");
    if (!tf) { perror(tap_path); exit(1); }

    uint32_t first = MEM_WORDS, last = 0;
    for (uint32_t a = 0; a < MEM_WORDS; a++) {
        if (mem_used[a]) {
            if (a < first) first = a;
            last = a;
        }
    }
    if (first > last) { fclose(tf); return; }

    /* Flatten memory words with any inline 10 u v relocation flag words attached */
    static uint64_t stream[MEM_WORDS * 2];
    uint32_t total_words = 0;
    for (uint32_t a = first; a <= last; a++) {
        stream[total_words++] = (a < MEM_WORDS) ? mem_word[a] : 0ULL;
        for (int f = 0; f < num_flag_words; f++) {
            if (flag_words[f].after_addr == a) {
                stream[total_words++] = flag_words[f].word;
            }
        }
    }

    uint32_t nblocks = (total_words + 119U) / 120U;
    for (uint32_t b = 0; b < nblocks; b++) {
        uint8_t hdr[6] = { 0xd0, 0x02, 0x00, 0x00, 0xa0, 0x00 };
        fwrite(hdr, 1, 6, tf);
        uint8_t rec[720];
        memset(rec, 0, sizeof(rec));
        for (uint32_t w = 0; w < 120; w++) {
            uint32_t idx = b * 120U + w;
            uint64_t word = (idx < total_words) ? stream[idx] : 0ULL;
            for (int k = 0; k < 6; k++)
                rec[w * 6 + k] = (uint8_t)((word >> (30 - 6 * k)) & 077U);
        }
        fwrite(rec, 1, sizeof(rec), tf);
    }
    fclose(tf);
}

static void usage(void) {
    fprintf(stderr,
        "Usage: stpaulasm src_file [-o lst_file] [-d drum_file] [-t tap_file] [-b base_oct] [--drum-load oct] [-D sym=oct]\n");
    exit(1);
}

int main(int argc, char *argv[]) {
    const char *src_path = NULL, *lst_arg = NULL, *drum_path = NULL, *tap_path = NULL;
    uint32_t default_base = 040600U, drum_load_base = 0;
    int has_drum_load = 0;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-o") == 0 && i + 1 < argc) lst_arg = argv[++i];
        else if (strcmp(argv[i], "-d") == 0 && i + 1 < argc) drum_path = argv[++i];
        else if (strcmp(argv[i], "-t") == 0 && i + 1 < argc) tap_path = argv[++i];
        else if (strcmp(argv[i], "-b") == 0 && i + 1 < argc)
            default_base = (uint32_t)strtoul(argv[++i], NULL, 8) & ADDR_MASK;
        else if (strcmp(argv[i], "--drum-load") == 0 && i + 1 < argc) {
            has_drum_load = 1;
            drum_load_base = (uint32_t)strtoul(argv[++i], NULL, 8) & ADDR_MASK;
        } else if (strcmp(argv[i], "-D") == 0 && i + 1 < argc) {
            char def[64]; strncpy(def, argv[++i], 63); def[63] = 0;
            char *eq = strchr(def, '='); if (!eq) usage(); *eq = 0; str_upper(def);
            add_sym(def, (uint32_t)strtoul(eq + 1, NULL, 8), 0);
        } else if (argv[i][0] == '-') usage();
        else if (!src_path) src_path = argv[i];
        else usage();
    }
    if (!src_path) usage();
    FILE *in = fopen(src_path, "r");
    if (!in) { perror(src_path); return 1; }

    char buf[512];
    int lno = 0;
    while (fgets(buf, sizeof(buf), in) != NULL) {
        lno++;
        trim_right(buf);
        if (num_lines >= MAX_LINES) { fprintf(stderr, "Error: too many lines\n"); fclose(in); return 1; }
        SrcLine *sl = &lines[num_lines++];
        memset(sl, 0, sizeof(*sl));
        sl->line_no = lno;
        strncpy(sl->raw, buf, sizeof(sl->raw) - 1);

        char code[256];
        strncpy(code, buf, sizeof(code) - 1);
        code[sizeof(code) - 1] = '\0';
        char *semi = strchr(code, ';');
        if (semi) {
            *semi = '\0';
            const char *c = semi + 1;
            while (*c == ' ' || *c == '\t') c++;
            strncpy(sl->comment, c, sizeof(sl->comment) - 1);
            trim_right(sl->comment);
        }
        trim_right(code);
        const char *p = code;
        while (*p == ' ' || *p == '\t') p++;
        if (*p == '\0' || *p == '#') continue;

        char *saveptr = NULL;
        char *t = strtok_r(code, " \t", &saveptr);
        while (t && sl->ntok < 6) {
            strncpy(sl->tok[sl->ntok], t, sizeof(sl->tok[0]) - 1);
            str_upper(sl->tok[sl->ntok]);
            sl->ntok++;
            t = strtok_r(NULL, " \t", &saveptr);
        }
    }
    fclose(in);

    char cur_reg[16] = "", exec_reg[16] = "";
    uint32_t cur_base = default_base, cur_idx = 0, ia_off = 0, emit_off = 0;
    int in_region = 0;

    for (int i = 0; i < num_lines; i++) {
        SrcLine *sl = &lines[i];
        if (sl->ntok == 0) continue;

        if (strcmp(sl->tok[0], "RE") == 0 && sl->ntok >= 2) {
            char rname[16]; uint32_t rbase = 0; int has_dig = 0;
            if (sl->ntok >= 3 && is_octal_str(sl->tok[2])) {
                add_region(sl->tok[1], (uint32_t)strtoul(sl->tok[2], NULL, 8), sl->line_no);
            } else if (split_reg_oct(sl->tok[1], rname, sizeof(rname), &rbase, &has_dig) && has_dig) {
                add_region(rname, rbase, sl->line_no);
            }
            continue;
        }
        if (strcmp(sl->tok[0], "IA") == 0 && sl->ntok >= 2) {
            char rname[16]; uint32_t roff = 0; int has_dig = 0;
            if (split_reg_oct(sl->tok[1], rname, sizeof(rname), &roff, &has_dig)) {
                strncpy(cur_reg, rname, sizeof(cur_reg) - 1);
                Region *r = find_region(cur_reg);
                if (!r) { add_region(cur_reg, cur_base, sl->line_no); r = find_region(cur_reg); }
                r->defined_ia = 1;
                cur_base = r->base; ia_off = 0; cur_idx = roff; in_region = 1; exec_reg[0] = '\0';
                if (sl->ntok >= 3 && find_region(sl->tok[2])) {
                    strncpy(exec_reg, sl->tok[2], sizeof(exec_reg) - 1);
                    find_region(exec_reg)->defined_ia = 1;
                    ia_off = roff;
                }
            }
            continue;
        }
        if (sl->ntok >= 3 && is_octal_str(sl->tok[0]) && strcmp(sl->tok[1], "CA") == 0) {
            char rname[16]; uint32_t roff = 0; int has_dig = 0;
            if (split_reg_oct(sl->tok[2], rname, sizeof(rname), &roff, &has_dig)) {
                uint32_t start_i = (uint32_t)strtoul(sl->tok[0], NULL, 8);
                for (uint32_t k = start_i; k < roff; k++) {
                    char lbl[24];
                    if (k == 0) snprintf(lbl, sizeof(lbl), "%s", rname);
                    else snprintf(lbl, sizeof(lbl), "%s%o", rname, k);
                    add_sym(lbl, cur_base + k, sl->line_no);
                }
                cur_idx = roff;
            }
            continue;
        }
        if (strcmp(sl->tok[0], "CA") == 0 && sl->ntok >= 2) {
            char rname[16]; uint32_t roff = 0; int has_dig = 0;
            if (split_reg_oct(sl->tok[1], rname, sizeof(rname), &roff, &has_dig)) {
                Region *cr = find_region(rname);
                uint32_t target = (cr && has_dig) ? ((cr->base + roff) & ADDR_MASK) : ((cur_base + cur_idx) & ADDR_MASK);

                char lbl[24];
                if (!has_dig || roff == 0) snprintf(lbl, sizeof(lbl), "%s", rname);
                else snprintf(lbl, sizeof(lbl), "%s%o", rname, roff);
                add_sym(lbl, target, sl->line_no);
                if (exec_reg[0] && find_region(exec_reg)) {
                    char elbl[24];
                    if (!has_dig || roff == 0) snprintf(elbl, sizeof(elbl), "%s", exec_reg);
                    else snprintf(elbl, sizeof(elbl), "%s%o", exec_reg, roff);
                    add_sym(elbl, find_region(exec_reg)->base + cur_idx, sl->line_no);
                }
            }
            cur_base = (cur_base + cur_idx) & ADDR_MASK; in_region = 0; exec_reg[0] = '\0';
            continue;
        }
        if (strcmp(sl->tok[0], "END") == 0 || strcmp(sl->tok[0], "END.") == 0) break;
        if (strcmp(sl->tok[0], "START") == 0) continue;
        if (in_region && (sl->raw[0] == ' ' || sl->raw[0] == '\t') && strcmp(sl->tok[0], "10") == 0) continue;
        int col1_lbl = (sl->raw[0] != ' ' && sl->raw[0] != '\t');
        if (in_region && col1_lbl && sl->ntok >= 2) {
            char rname[16]; uint32_t roff = 0; int has_dig = 0;
            if (is_octal_str(sl->tok[0])) {
                cur_idx = ia_off + (uint32_t)strtoul(sl->tok[0], NULL, 8);
            } else if (split_reg_oct(sl->tok[0], rname, sizeof(rname), &roff, &has_dig) && has_dig) {
                if (exec_reg[0] && strcmp(rname, exec_reg) == 0 && find_region(exec_reg)) {
                    ia_off = (find_region(exec_reg)->base - cur_base) & ADDR_MASK;
                    cur_idx = ia_off + roff;
                } else if (strcmp(rname, cur_reg) == 0) {
                    cur_idx = roff;
                }
            }
        }
        if (in_region) {
            uint32_t addr = (cur_base + cur_idx) & ADDR_MASK;
            char lbl[24];
            if (cur_idx == 0) snprintf(lbl, sizeof(lbl), "%s", cur_reg);
            else snprintf(lbl, sizeof(lbl), "%s%o", cur_reg, cur_idx);
            add_sym(lbl, addr, sl->line_no);
            if (exec_reg[0] && find_region(exec_reg)) {
                uint32_t eaddr = (find_region(exec_reg)->base + cur_idx) & ADDR_MASK;
                if (cur_idx == 0) snprintf(lbl, sizeof(lbl), "%s", exec_reg);
                else snprintf(lbl, sizeof(lbl), "%s%o", exec_reg, cur_idx);
                add_sym(lbl, eaddr, sl->line_no);
            }
            cur_idx++;
        }
    }
    char lst_path[1024];
    if (lst_arg) { strncpy(lst_path, lst_arg, sizeof(lst_path) - 1); lst_path[1023] = '\0'; }
    else make_default_lst(lst_path, sizeof(lst_path), src_path);

    FILE *lst = fopen(lst_path, "w");
    if (!lst) { perror(lst_path); return 1; }

    cur_reg[0] = '\0'; cur_base = default_base; cur_idx = 0; in_region = 0;

    for (int i = 0; i < num_lines; i++) {
        SrcLine *sl = &lines[i];
        if (sl->ntok == 0) { fprintf(lst, "%s\n", sl->raw); continue; }
        if (strcmp(sl->tok[0], "RE") == 0 || strcmp(sl->tok[0], "END") == 0 || strcmp(sl->tok[0], "END.") == 0) {
            fprintf(lst, "%s\n", sl->raw);
            if (strcmp(sl->tok[0], "END") == 0 || strcmp(sl->tok[0], "END.") == 0) break;
            continue;
        }
        if (strcmp(sl->tok[0], "START") == 0 && sl->ntok >= 2) {
            char st_tok[64];
            strncpy(st_tok, sl->tok[1], sizeof(st_tok) - 1);
            st_tok[sizeof(st_tok) - 1] = '\0';
            size_t slen = strlen(st_tok);
            if (slen > 0 && st_tok[slen - 1] == '.') st_tok[--slen] = '\0';
            uint32_t st_addr = eval_operand(st_tok, cur_base + cur_idx, 2, sl->line_no);
            uint64_t mj_word = (((uint64_t)045U) << 30) | (uint64_t)(st_addr & ADDR_MASK);
            mem_word[000000] = mj_word; mem_used[000000] = 1;
            mem_word[040000] = mj_word; mem_used[040000] = 1;
            fprintf(lst, "%s\n", sl->raw);
            continue;
        }
        if (strcmp(sl->tok[0], "IA") == 0 && sl->ntok >= 2) {
            char rname[16]; uint32_t roff = 0; int has_dig = 0;
            if (split_reg_oct(sl->tok[1], rname, sizeof(rname), &roff, &has_dig)) {
                strncpy(cur_reg, rname, sizeof(cur_reg) - 1);
                Region *r = find_region(cur_reg);
                if (r) cur_base = r->base;
                ia_off = (sl->ntok >= 3 && find_region(sl->tok[2])) ? roff : 0;
                exec_reg[0] = '\0';
                if (sl->ntok >= 3 && find_region(sl->tok[2]))
                    strncpy(exec_reg, sl->tok[2], sizeof(exec_reg) - 1);
                cur_idx = roff; in_region = 1;
            }
            fprintf(lst, "%s\n", sl->raw);
            continue;
        }
        if (sl->ntok >= 3 && is_octal_str(sl->tok[0]) && strcmp(sl->tok[1], "CA") == 0) {
            char rname[16]; uint32_t roff = 0; int has_dig = 0;
            if (split_reg_oct(sl->tok[2], rname, sizeof(rname), &roff, &has_dig)) cur_idx = roff;
            fprintf(lst, "%s\n", sl->raw);
            continue;
        }
        if (strcmp(sl->tok[0], "CA") == 0) {
            in_region = 0;
            fprintf(lst, "%s\n", sl->raw);
            continue;
        }
        if (in_region && (sl->raw[0] == ' ' || sl->raw[0] == '\t') && strcmp(sl->tok[0], "10") == 0) {
            if (sl->ntok >= 3 && num_flag_words < (int)(sizeof(flag_words) / sizeof(flag_words[0]))) {
                uint32_t fu = eval_operand(sl->tok[1], (cur_base + cur_idx) & ADDR_MASK, 2, sl->line_no);
                uint32_t fv = eval_operand(sl->tok[2], (cur_base + cur_idx) & ADDR_MASK, 2, sl->line_no);
                uint64_t fw = (((uint64_t)010U) << 30) | (((uint64_t)(fu & ADDR_MASK)) << 15) | ((uint64_t)(fv & ADDR_MASK));
                uint32_t prev_addr = ((cur_base + cur_idx + emit_off - 1U) & ADDR_MASK);
                if (has_drum_load && prev_addr < DRUM_BASE)
                    prev_addr = (((drum_load_base + (prev_addr - default_base)) & ADDR_MASK)) & ADDR_MASK;
                flag_words[num_flag_words].after_addr = prev_addr;
                flag_words[num_flag_words].word = fw;
                num_flag_words++;
            }
            fprintf(lst, "       %s\n", sl->raw);
            continue;
        }

        int p_idx = 0;
        int col1_lbl = (sl->raw[0] != ' ' && sl->raw[0] != '\t');
        if (in_region && col1_lbl && sl->ntok >= 2) {
            char rname[16]; uint32_t roff = 0; int has_dig = 0;
            if (is_octal_str(sl->tok[0])) {
                cur_idx = ia_off + (uint32_t)strtoul(sl->tok[0], NULL, 8);
                p_idx = 1;
            } else if (split_reg_oct(sl->tok[0], rname, sizeof(rname), &roff, &has_dig) && has_dig) {
                if (exec_reg[0] && strcmp(rname, exec_reg) == 0 && find_region(exec_reg)) {
                    uint32_t ebase = find_region(exec_reg)->base;
                    if (ebase == cur_base && emit_off == 0 && cur_idx > 0) emit_off = cur_idx;
                    ia_off = (ebase - cur_base) & ADDR_MASK;
                    cur_idx = ia_off + roff;
                    p_idx = 1;
                } else if (strcmp(rname, cur_reg) == 0) {
                    cur_idx = roff;
                    emit_off = 0;
                    p_idx = 1;
                }
            }
        }

        uint32_t addr = (cur_base + cur_idx) & ADDR_MASK;
        const char *op_tok = sl->tok[p_idx];
        const char *u_tok = (p_idx + 1 < sl->ntok) ? sl->tok[p_idx + 1] : "";
        const char *v_tok = (p_idx + 2 < sl->ntok) ? sl->tok[p_idx + 2] : "";

        uint64_t word = 0;
        uint8_t op_code = 0;
        uint32_t j_val = 0;
        uint32_t u_val = 0, v_val = 0;
        if (parse_reco_de(sl, p_idx, &word)) {
            op_code = (uint8_t)((word >> 30) & 077U);
            u_val = (uint32_t)((word >> 15) & ADDR_MASK);
            v_val = (uint32_t)(word & ADDR_MASK);
        } else if (strncmp(op_tok, "IP", 2) == 0 && strlen(op_tok) == 4) {
            uint8_t sub_op = 0; uint32_t sub_j = 0;
            if (!lookup_op(op_tok + 2, &sub_op, &sub_j)) {
                fprintf(stderr, "Error (line %d): unknown IP operation '%s'\n", sl->line_no, op_tok);
                err_count++;
            }
            op_code = 014U;
            u_val = (((uint32_t)(sub_op & 077U)) << 9) | (eval_operand(u_tok, addr, 2, sl->line_no) & 0777U);
            v_val = eval_operand(v_tok, addr, 2, sl->line_no);
            word = (((uint64_t)op_code) << 30) | (((uint64_t)u_val) << 15) | (uint64_t)v_val;
        } else {
            if (!lookup_op(op_tok, &op_code, &j_val)) {
                fprintf(stderr, "Error (line %d): unknown operation '%s'\n", sl->line_no, op_tok);
                err_count++;
            }
            u_val = eval_operand(u_tok, addr, 2, sl->line_no);
            v_val = eval_operand(v_tok, addr, 2, sl->line_no);
            if (j_val != 0) u_val = (u_val & 007777U) | ((j_val & 07U) << 12);
            word = (((uint64_t)(op_code & 077U)) << 30)
                 | (((uint64_t)(u_val & ADDR_MASK)) << 15)
                 | ((uint64_t)(v_val & ADDR_MASK));
        }

        uint32_t store_addr = (addr + emit_off) & ADDR_MASK;
        if (has_drum_load && addr < DRUM_BASE)
            store_addr = (((drum_load_base + (addr - default_base)) & ADDR_MASK)) & ADDR_MASK;
        if (store_addr < MEM_WORDS) {
            mem_word[store_addr] = word & WORD_MASK;
            mem_used[store_addr] = 1;
        }

        fprintf(lst, "%05o  %02o %05o %05o  %s\n",
                addr, op_code & 077U, u_val & ADDR_MASK, v_val & ADDR_MASK, sl->raw);
        if (in_region) cur_idx++;
    }
    fclose(lst);

    if (drum_path) {
        uint64_t out_drum[DRUM_WORDS];
        memset(out_drum, 0, sizeof(out_drum));
        FILE *rf = fopen(drum_path, "rb");
        if (rf) { size_t n = fread(out_drum, sizeof(out_drum[0]), DRUM_WORDS, rf); (void)n; fclose(rf); }
        for (uint32_t i = 0; i < DRUM_WORDS; i++)
            if (mem_used[DRUM_BASE + i]) out_drum[i] = mem_word[DRUM_BASE + i];
        FILE *df = fopen(drum_path, "wb");
        if (!df) { perror(drum_path); return 1; }
        fwrite(out_drum, sizeof(out_drum[0]), DRUM_WORDS, df);
        fclose(df);
    }
    if (tap_path) write_tap_blocks(tap_path);
    return (err_count > 0) ? 1 : 0;
}
