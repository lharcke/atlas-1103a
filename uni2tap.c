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

#define XS3_SPACE_WORD 0010101010101ULL
#define Z_SENTINEL_WORD 0747474747474ULL

static void fill_block(uint64_t blk[120], uint64_t val) {
    for (int i = 0; i < 120; i++) blk[i] = val;
}

static void pack_text_slot(uint64_t blk[120], int slot, const char *text) {
    char buf[120];
    memset(buf, ' ', sizeof(buf));
    for (int i = 0; text[i] && i < 120; i++) buf[i] = text[i];
    int base = slot * 20;
    for (int w = 0; w < 20; w++)
        blk[base + w] = pack6(buf + w * 6);
}

static int has_ext(const char *path, const char *ext) {
    size_t pl = strlen(path), el = strlen(ext);
    if (pl < el) return 0;
    const char *s = path + pl - el;
    for (size_t i = 0; i < el; i++)
        if (tolower((unsigned char)s[i]) != tolower((unsigned char)ext[i]))
            return 0;
    return 1;
}

static uint64_t pack_right6(const char *name) {
    char buf[6];
    memset(buf, ' ', 6);
    size_t len = strlen(name);
    if (len > 6) len = 6;
    memcpy(buf + (6 - len), name, len);
    return pack6(buf);
}

static int convert_index(FILE *in, FILE *out) {
    uint64_t zblk[120], blk[120];
    fill_block(zblk, Z_SENTINEL_WORD);
    fill_block(blk, XS3_SPACE_WORD);
    write_block(out, zblk);

    char line[256];
    int slot = 0;
    while (fgets(line, sizeof(line), in)) {
        size_t len = strlen(line);
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = '\0';
        char *p = line;
        while (*p == ' ' || *p == '\t') p++;
        if (!*p || *p == '#') continue;

        char text[121];
        if (p == line)
            snprintf(text, sizeof(text), " %s", p);
        else
            snprintf(text, sizeof(text), "%s", line);
        pack_text_slot(blk, slot++, text);
        if (slot == 6) {
            write_block(out, blk);
            fill_block(blk, XS3_SPACE_WORD);
            slot = 0;
        }
    }
    if (slot > 0) write_block(out, blk);
    write_block(out, zblk);
    return 0;
}

static int convert_data(FILE *in, FILE *out) {
    uint64_t blk[120];
    fill_block(blk, XS3_SPACE_WORD);
    blk[0] = Z_SENTINEL_WORD;
    blk[1] = Z_SENTINEL_WORD;
    blk[2] = 0012724662401ULL; /* " DATA " */
    write_block(out, blk);

    char seen_names[64][8];
    int n_seen = 0;
    int in_dataset = 0;
    int slot = 0;
    char line[256];

    while (fgets(line, sizeof(line), in)) {
        size_t len = strlen(line);
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) line[--len] = '\0';
        char *p = line;
        while (*p == ' ' || *p == '\t') p++;
        if (!*p || *p == '#') continue;

        /* Skip optional explicit DATA / END 0 lines */
        if (strcasecmp(p, "DATA") == 0) continue;
        if (strncasecmp(p, "END", 3) == 0 && (!p[3] || p[3] == ' ' || p[3] == '\t')) continue;

        /* Dataset header: "<VAR> START" or "@<VAR>" */
        char var[32], kw[32];
        int is_hdr = 0;
        if (p[0] == '@' && sscanf(p + 1, "%31s", var) == 1) {
            is_hdr = 1;
        } else if (sscanf(p, "%31s %31s", var, kw) == 2 && strcasecmp(kw, "START") == 0) {
            is_hdr = 1;
        }

        if (is_hdr) {
            if (in_dataset && slot > 0) {
                write_block(out, blk);
                slot = 0;
            }
            for (size_t i = 0; var[i]; i++) var[i] = (char)toupper((unsigned char)var[i]);
            int first = 1;
            for (int i = 0; i < n_seen; i++) {
                if (strcmp(seen_names[i], var) == 0) { first = 0; break; }
            }
            if (first && n_seen < 64) {
                snprintf(seen_names[n_seen++], sizeof(seen_names[0]), "%s", var);
            }
            fill_block(blk, XS3_SPACE_WORD);
            blk[0] = Z_SENTINEL_WORD;
            blk[1] = Z_SENTINEL_WORD;
            blk[2] = pack_right6(var);
            blk[3] = first ? 0016566245466ULL : 0ULL; /* " START" on 1st occurrence */
            in_dataset = 1;
            slot = 1; /* data starts at slot 1 (BF24, word 20 dec) */
            continue;
        }

        if (!in_dataset) {
            fprintf(stderr, "uni2tap: data line before dataset header: %s\n", p);
            return 1;
        }
        pack_text_slot(blk, slot++, line);
        if (slot == 6) {
            write_block(out, blk);
            fill_block(blk, XS3_SPACE_WORD);
            slot = 0;
        }
    }
    if (in_dataset && slot > 0) write_block(out, blk);

    fill_block(blk, XS3_SPACE_WORD);
    blk[0] = Z_SENTINEL_WORD;
    blk[1] = Z_SENTINEL_WORD;
    blk[2] = 0013050270151ULL; /* " END 0" */
    write_block(out, blk);
    return 0;
}

int main(int argc, char **argv) {
    int mode = 0; /* 0 = auto/.uni, 1 = index, 2 = data */
    int argi = 1;
    if (argi < argc && strcmp(argv[argi], "--index") == 0) {
        mode = 1; argi++;
    } else if (argi < argc && strcmp(argv[argi], "--data") == 0) {
        mode = 2; argi++;
    }
    if (argc - argi < 1 || argc - argi > 2) {
        fprintf(stderr, "Usage: uni2tap [--index|--data] <input.{uni,idx,dat}> [output.tap]\n");
        return 1;
    }
    const char *in_path = argv[argi];
    if (mode == 0) {
        if (has_ext(in_path, ".idx")) mode = 1;
        else if (has_ext(in_path, ".dat")) mode = 2;
    }

    char out_path[512];
    if (argc - argi == 2) {
        snprintf(out_path, sizeof(out_path), "%s", argv[argi + 1]);
    } else {
        snprintf(out_path, sizeof(out_path), "%s", in_path);
        char *dot = strrchr(out_path, '.');
        if (dot) *dot = '\0';
        strncat(out_path, ".tap", sizeof(out_path) - strlen(out_path) - 1);
    }
    FILE *in = fopen(in_path, "r");
    if (!in) { perror(in_path); return 1; }
    FILE *out = fopen(out_path, "wb");
    if (!out) { perror(out_path); fclose(in); return 1; }

    if (mode == 1) {
        int rc = convert_index(in, out);
        fclose(in); fclose(out);
        return rc;
    }
    if (mode == 2) {
        int rc = convert_data(in, out);
        fclose(in); fclose(out);
        return rc;
    }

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
