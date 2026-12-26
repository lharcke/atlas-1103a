/*
 * c2t - Convert ASCII card text file to Excess-3 AWS virtual tape
 * Part of Atlas - UNIVAC Scientific 1103A Emulator
 * Copyright (C) 2004-2026 Leif Harcke
 * Native POSIX port of the 2023 Windows utility by Stephen W. Boyd.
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

#define CARD_BYTES 120
#define MAX_CARDS_PER_BLOCK 6

/* ASCII to 6-bit Excess-3 character code (verified against Boyd's c2t/t2p) */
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

static void write_aws_hdr(FILE *out, uint16_t cur_len, uint16_t prev_len, uint8_t flags) {
    uint8_t hdr[6];
    hdr[0] = (uint8_t)(cur_len & 0xff);
    hdr[1] = (uint8_t)((cur_len >> 8) & 0xff);
    hdr[2] = (uint8_t)(prev_len & 0xff);
    hdr[3] = (uint8_t)((prev_len >> 8) & 0xff);
    hdr[4] = flags;
    hdr[5] = 0x00;
    fwrite(hdr, 1, 6, out);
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
    fprintf(stderr, "Usage: c2t <text_file> [ -b <cards_per_block> ]\n");
    fprintf(stderr, "       <cards_per_block> must be >= 1 and <= 6\n");
    exit(1);
}

int main(int argc, char *argv[]) {
    const char *in_path = NULL;
    int cards_per_block = 1;
    char out_path[1024];

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-b") == 0) {
            if (i + 1 >= argc) usage();
            cards_per_block = atoi(argv[++i]);
            if (cards_per_block < 1 || cards_per_block > MAX_CARDS_PER_BLOCK) {
                fprintf(stderr, "c2t: cards_per_block must be 1..%d\n", MAX_CARDS_PER_BLOCK);
                return 1;
            }
        } else if (argv[i][0] == '-') {
            usage();
        } else if (!in_path) {
            in_path = argv[i];
        } else {
            usage();
        }
    }

    if (!in_path) usage();

    FILE *in = fopen(in_path, "r");
    if (!in) {
        perror(in_path);
        return 1;
    }

    make_out_path(out_path, sizeof(out_path), in_path, ".aws");
    FILE *out = fopen(out_path, "wb");
    if (!out) {
        perror(out_path);
        fclose(in);
        return 1;
    }

    uint8_t blk[CARD_BYTES * MAX_CARDS_PER_BLOCK];
    int cards_in_blk = 0;
    uint16_t prev_len = 0;
    char line[512];

    while (fgets(line, sizeof(line), in) != NULL) {
        size_t len = strlen(line);
        while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) {
            line[--len] = '\0';
        }
        if (len > CARD_BYTES) len = CARD_BYTES;

        uint8_t *card = blk + cards_in_blk * CARD_BYTES;
        memset(card, 0x00, CARD_BYTES);
        for (size_t i = 0; i < len; i++) {
            card[i] = ascii_to_xs3((unsigned char)line[i]);
        }
        cards_in_blk++;

        if (cards_in_blk == cards_per_block) {
            uint16_t cur_len = (uint16_t)(cards_in_blk * CARD_BYTES);
            write_aws_hdr(out, cur_len, prev_len, 0xa0);
            fwrite(blk, 1, cur_len, out);
            prev_len = cur_len;
            cards_in_blk = 0;
        }
    }

    if (cards_in_blk > 0) {
        uint16_t cur_len = (uint16_t)(cards_per_block * CARD_BYTES);
        memset(blk + cards_in_blk * CARD_BYTES, 0x00,
               (size_t)(cards_per_block - cards_in_blk) * CARD_BYTES);
        write_aws_hdr(out, cur_len, prev_len, 0xa0);
        fwrite(blk, 1, cur_len, out);
        prev_len = cur_len;
    }

    /* End-of-file tape mark */
    write_aws_hdr(out, 0, prev_len, 0x40);

    fclose(out);
    fclose(in);
    return 0;
}
