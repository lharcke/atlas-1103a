/*
 * t2p - Convert Excess-3 virtual tape (.aws/.tap) to ASCII print file (.prn)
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

#define CARD_BYTES 120
#define MAX_BLOCK_BYTES 65536

/* 6-bit Excess-3 to ASCII lookup table */
static const char xs3_table[64] = {
    ' ', ']', '-', '0', '1', '2', '3', '4',  /* 00..07 */
    '5', '6', '7', '8', '9', '\\', ';', '(', /* 10..17 */
    '&', ':', '.', '?', 'A', 'B', 'C', 'D',  /* 20..27 */
    'E', 'F', 'G', 'H', 'I', '#', '<', '=',  /* 30..37 */
    '"', '*', '$', ')', 'J', 'K', 'L', 'M',  /* 40..47 */
    'N', 'O', 'P', 'Q', 'R', '!', '@', '^',  /* 50..57 */
    ' ', '%', ',', '+', '/', 'S', 'T', 'U',  /* 60..67 */
    'V', 'W', 'X', 'Y', 'Z', ' ', '>', '['   /* 70..77 */
};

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

int main(int argc, char *argv[]) {
    if (argc != 2 || argv[1][0] == '-') {
        fprintf(stderr, "Usage: t2p <virtual_tape_file>\n");
        return 1;
    }

    const char *in_path = argv[1];
    char out_path[1024];

    FILE *in = fopen(in_path, "rb");
    if (!in) {
        perror(in_path);
        return 1;
    }

    make_out_path(out_path, sizeof(out_path), in_path, ".prn");
    FILE *out = fopen(out_path, "w");
    if (!out) {
        perror(out_path);
        fclose(in);
        return 1;
    }

    uint8_t hdr[6];
    uint8_t buf[MAX_BLOCK_BYTES];

    while (fread(hdr, 1, 6, in) == 6) {
        uint16_t cur_len = (uint16_t)hdr[0] | ((uint16_t)hdr[1] << 8);
        uint8_t flags = hdr[4];

        /* Tape mark (0x40) or zero-length record terminates file */
        if ((flags & 0x40) || cur_len == 0) {
            break;
        }

        if (fread(buf, 1, cur_len, in) != cur_len) {
            fprintf(stderr, "t2p: truncated block in %s\n", in_path);
            break;
        }

        for (uint16_t off = 0; off < cur_len; off += CARD_BYTES) {
            uint16_t line_len = (cur_len - off >= CARD_BYTES) ? CARD_BYTES : (cur_len - off);
            char line[CARD_BYTES + 1];
            for (uint16_t i = 0; i < line_len; i++) {
                uint8_t code = buf[off + i] & 0x3f;
                /* 0x30 (octal 60) is SLAP printer stop */
                if (code == 0x30) {
                    line[i] = ' ';
                } else {
                    line[i] = xs3_table[code];
                }
            }
            line[line_len] = '\0';
            fprintf(out, "%s\n", line);
        }
    }

    fclose(out);
    fclose(in);
    return 0;
}
