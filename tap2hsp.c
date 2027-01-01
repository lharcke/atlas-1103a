/*
 * tap2hsp - Simulate UNIVAC off-line High-Speed Printer (HSP) from .tap/.aws
 * Part of Atlas - UNIVAC Scientific 1103A Emulator
 * Copyright (C) 2004-2026 Leif Harcke
 *
 * Reads AWS-format 1103A virtual magnetic tape images (such as Pass V
 * Program Listing tapes or Routine 50077 LIST output tapes) containing
 * 6-bit UNICODE Excess-3 characters arranged in 120-character blockettes
 * (20 words x 6 chars/word, 6 lines per 120-word Uniservo block), decodes
 * them to plain ASCII with LF (\n) line endings, and interprets HSP control
 * symbols documented in PX 1790 Vol. I (WFUA05) and Vol. III (Pass V):
 *
 *   37 <60>        Printer stop (HSPK6 / XT37) — halt listing this tape
 *   37 <01..>      Fast feed to top of next page (\f)
 *   37 <text>      Fast feed to top of next page, then print <text>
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

#define LINE_BYTES 120
#define MAX_BLOCK_BYTES 65536

/* UNICODE / 1103A 6-bit Excess-3 to ASCII table (matches uni2tap.c & PX 1790) */
static const char hsp_xs3_table[64] = {
    ' ', ' ', '-', '0', '1', '2', '3', '4',  /* 00..07 (01 = space delta) */
    '5', '6', '7', '8', '9', '\\', '>', '(', /* 10..17 */
    '&', ',', '.', ';', 'A', 'B', 'C', 'D',  /* 20..27 */
    'E', 'F', 'G', 'H', 'I', '^', '#', '@',  /* 30..37 (37 = HSP fast-feed) */
    '"', '*', ':', ')', 'J', 'K', 'L', 'M',  /* 40..47 */
    'N', 'O', 'P', 'Q', 'R', '!', '*', '$',  /* 50..57 */
    ' ', '%', '[', '+', '/', 'S', 'T', 'U',  /* 60..67 (60 = printer stop w/37) */
    'V', 'W', 'X', 'Y', 'Z', ']', '=', ' '   /* 70..77 (77 = fill) */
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

static int is_xs3_blank(uint8_t code) {
    return code == 000 || code == 001 || code == 077;
}

static void emit_line(FILE *out, const uint8_t *raw, size_t len, int trim) {
    char line[LINE_BYTES + 1];
    size_t out_len = 0;

    for (size_t i = 0; i < len && i < LINE_BYTES; i++) {
        uint8_t code = raw[i] & 077;
        if (code == 060 || code == 077) {
            line[out_len++] = ' ';
        } else {
            line[out_len++] = hsp_xs3_table[code];
        }
    }
    if (trim) {
        while (out_len > 0 && line[out_len - 1] == ' ') {
            out_len--;
        }
    }
    line[out_len] = '\0';
    fprintf(out, "%s\n", line);
}

static void usage(void) {
    fprintf(stderr,
        "Usage: tap2hsp [-o <out.hsp>|-] [-t] [-p] [-q] <virtual_tape_file>\n"
        "  -o <file>  Write output to <file> (use '-' for stdout; default: <stem>.hsp)\n"
        "  -t         Trim trailing spaces from each output line\n"
        "  -p         Render fast-feed page breaks as ASCII separator lines\n"
        "  -q         Suppress printer-stop notice on stderr\n");
}

int main(int argc, char *argv[]) {
    const char *out_arg = NULL;
    const char *in_path = NULL;
    int trim = 0;
    int ascii_pages = 0;
    int quiet = 0;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-o") == 0) {
            if (i + 1 >= argc) {
                usage();
                return 1;
            }
            out_arg = argv[++i];
        } else if (strcmp(argv[i], "-t") == 0) {
            trim = 1;
        } else if (strcmp(argv[i], "-p") == 0) {
            ascii_pages = 1;
        } else if (strcmp(argv[i], "-q") == 0) {
            quiet = 1;
        } else if (strcmp(argv[i], "-h") == 0 || strcmp(argv[i], "--help") == 0) {
            usage();
            return 0;
        } else if (argv[i][0] == '-') {
            fprintf(stderr, "tap2hsp: unknown option: %s\n", argv[i]);
            usage();
            return 1;
        } else if (!in_path) {
            in_path = argv[i];
        } else {
            fprintf(stderr, "tap2hsp: unexpected argument: %s\n", argv[i]);
            usage();
            return 1;
        }
    }

    if (!in_path) {
        usage();
        return 1;
    }

    FILE *in = fopen(in_path, "rb");
    if (!in) {
        perror(in_path);
        return 1;
    }

    FILE *out = NULL;
    int close_out = 0;
    char out_path[1024];

    if (out_arg && strcmp(out_arg, "-") == 0) {
        out = stdout;
    } else {
        if (out_arg) {
            snprintf(out_path, sizeof(out_path), "%s", out_arg);
        } else {
            make_out_path(out_path, sizeof(out_path), in_path, ".hsp");
        }
        out = fopen(out_path, "w");
        if (!out) {
            perror(out_path);
            fclose(in);
            return 1;
        }
        close_out = 1;
    }

    uint8_t hdr[6];
    uint8_t buf[MAX_BLOCK_BYTES];
    int first_page = 1;
    int stopped = 0;

    while (!stopped && fread(hdr, 1, 6, in) == 6) {
        uint16_t cur_len = (uint16_t)hdr[0] | ((uint16_t)hdr[1] << 8);
        uint8_t flags = hdr[4];

        /* Tape mark (0x40) or zero-length block terminates file */
        if ((flags & 0x40) || cur_len == 0) {
            break;
        }

        if (fread(buf, 1, cur_len, in) != cur_len) {
            fprintf(stderr, "tap2hsp: truncated block in %s\n", in_path);
            break;
        }

        for (uint16_t off = 0; off < cur_len; off += LINE_BYTES) {
            size_t line_len = (cur_len - off >= LINE_BYTES) ? LINE_BYTES : (cur_len - off);
            const uint8_t *raw = buf + off;
            uint8_t c0 = raw[0] & 077;

            if (c0 == 037) {
                /* 37 60... is HSP Printer Stop (WFUA05 HSPK6 / Pass V XT37) */
                if (line_len > 1 && (raw[1] & 077) == 060) {
                    if (!quiet) {
                        fprintf(stderr, "tap2hsp: printer stop encountered in %s\n", in_path);
                    }
                    stopped = 1;
                    break;
                }

                /* Otherwise 37 is fast-feed (top of next page) */
                if (!first_page) {
                    if (ascii_pages) {
                        fprintf(out, "\n--- PAGE BREAK ---\n\n");
                    } else {
                        fputc('\f', out);
                    }
                }
                first_page = 0;

                int all_blank = 1;
                for (size_t i = 1; i < line_len; i++) {
                    if (!is_xs3_blank(raw[i] & 077)) {
                        all_blank = 0;
                        break;
                    }
                }
                if (!all_blank) {
                    emit_line(out, raw + 1, line_len - 1, trim);
                }
            } else {
                first_page = 0;
                emit_line(out, raw, line_len, trim);
            }
        }
    }

    if (close_out) {
        fclose(out);
    }
    fclose(in);
    return 0;
}
