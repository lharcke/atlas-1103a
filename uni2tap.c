/* uni2tap.c - Convert ASCII UNICODE (.uni) source decks to 1103A .tap Problem Tapes */
#include <ctype.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint8_t xs3_code(int ch) {
    int c = toupper((unsigned char)ch);
    switch (c) {
        case ' ': return 001; case '-': return 002;
        case '0': return 003; case '1': return 004; case '2': return 005;
        case '3': return 006; case '4': return 007; case '5': return 010;
        case '6': return 011; case '7': return 012; case '8': return 013;
        case '9': return 014; case '(': case '$': return 017;
        case ',': return 021; case '.': return 022; case ';': return 023;
        case 'A': return 024; case 'B': return 025; case 'C': return 026;
        case 'D': return 027; case 'E': return 030; case 'F': return 031;
        case 'G': return 032; case 'H': return 033; case 'I': return 034;
        case '^': return 035; case '<': return 037; case '>': return 016;
        case '|': case '!': case ':': return 042;
        case ')': case '%': return 043;
        case 'J': return 044; case 'K': return 045; case 'L': return 046;
        case 'M': return 047; case 'N': return 050; case 'O': return 051;
        case 'P': return 052; case 'Q': return 053; case 'R': return 054;
        case '*': return 056; case '+': case '&': return 063;
        case '/': return 064; case 'S': return 065; case 'T': return 066;
        case 'U': return 067; case 'V': return 070; case 'W': return 071;
        case 'X': return 072; case 'Y': return 073; case 'Z': return 074;
        case '=': case '#': return 076;
        default:  return 001;
    }
}

static void write_block(FILE *fp, const uint64_t w[120]) {
    uint8_t hdr[6] = { 0xd0, 0x02, 0x00, 0x00, 0xa0, 0x00 }; /* 720 bytes */
    uint8_t buf[720];
    for (int i = 0; i < 120; i++)
        for (int k = 0; k < 6; k++)
            buf[i * 6 + k] = (uint8_t)((w[i] >> (30 - 6 * k)) & 077);
    fwrite(hdr, 1, 6, fp);
    fwrite(buf, 1, 720, fp);
}

static uint64_t pack6(const char s[6]) {
    uint64_t v = 0;
    for (int k = 0; k < 6; k++)
        v |= ((uint64_t)xs3_code(s[k])) << (30 - 6 * k);
    return v;
}

static void pack_slot(uint64_t blk[120], int slot, const char lno[7], const char stmt[115]) {
    int base = slot * 20;
    blk[base] = pack6(lno);
    for (int w = 0; w < 19; w++)
        blk[base + 1 + w] = pack6(stmt + w * 6);
}

int main(int argc, char **argv) {
    if (argc < 2 || argc > 3) {
        fprintf(stderr, "Usage: uni2tap <input.uni> [output.tap]\n");
        return 1;
    }
    char out_path[512];
    if (argc == 3) {
        snprintf(out_path, sizeof(out_path), "%s", argv[2]);
    } else {
        snprintf(out_path, sizeof(out_path), "%s", argv[1]);
        char *dot = strrchr(out_path, '.');
        if (dot) *dot = '\0';
        strncat(out_path, ".tap", sizeof(out_path) - strlen(out_path) - 1);
    }
    FILE *in = fopen(argv[1], "r");
    if (!in) { perror(argv[1]); return 1; }
    FILE *out = fopen(out_path, "wb");
    if (!out) { perror(out_path); fclose(in); return 1; }

    uint64_t title_blk[120], blk[120];
    for (int i = 0; i < 120; i++) {
        title_blk[i] = 0010101010101ULL;
        blk[i] = 0010101010101ULL;
    }

    int seen_numbered = 0;
    int title_slot = 0;
    int slot = 0;
    char line[256];

    while (fgets(line, sizeof(line), in)) {
        size_t len = strlen(line);
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = '\0';
        char *p = line;
        while (*p == ' ' || *p == '\t') p++;
        if (!*p) continue;

        char lno[7] = "      ";
        char stmt[115];
        memset(stmt, ' ', 114);
        stmt[114] = '\0';

        int has_num = (isdigit((unsigned char)*p) || *p == '.');
        if (has_num) {
            int n = 0;
            while (*p && *p != ' ' && *p != '\t' && n < 6) lno[n++] = *p++;
            while (*p == ' ' || *p == '\t') p++;
        }
        for (int i = 0; p[i] && i < 114; i++) stmt[i] = p[i];

        if (!seen_numbered && !has_num) {
            if (title_slot < 6) {
                int base = title_slot * 20;
                for (int w = 0; w < 19; w++)
                    title_blk[base + w] = pack6(stmt + w * 6);
                title_slot++;
            }
            continue;
        }
        if (!seen_numbered) {
            if (title_slot == 0) {
                /* Default PX 1790 Vol. I Tape Merge (MG/CX15..CX17) label block: "UNICODE PROGRAM ." */
                title_blk[0] = 0675034265127ULL; /* U N I C O D */
                title_blk[1] = 0300152545132ULL; /* E   P R O G */
                title_blk[2] = 0542447012201ULL; /* R A M   .   */
            }
            write_block(out, title_blk); /* Flush Block 0 title header before Sentence 1 */
            seen_numbered = 1;
        }

        pack_slot(blk, slot++, lno, stmt);
        if (slot == 6) {
            write_block(out, blk);
            for (int i = 0; i < 120; i++) blk[i] = 0010101010101ULL;
            slot = 0;
        }
    }
    if (!seen_numbered) write_block(out, title_blk);
    if (slot > 0) write_block(out, blk);
    for (int i = 0; i < 120; i++) blk[i] = 0747474747474ULL; /* ZZZZZZ EOT sentinel */
    write_block(out, blk);

    fclose(in);
    fclose(out);
    return 0;
}
