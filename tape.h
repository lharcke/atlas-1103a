/*
 * Atlas - UNIVAC Scientific 1103A Emulator
 * Copyright (C) 2004-2026 Leif Harcke
 * Uniservo magnetic tape subsystem backported from the 2023 Windows v0.5
 * release by Stephen W. Boyd, updated per Guenther F. Paprotny (1958),
 * "1103A and 1105 Programming: Special Discussion of Commands and
 * Input-Output Equipment".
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

#ifndef TAPE_H
#define TAPE_H

#include <stdio.h>
#include <stdint.h>

#define MAX_TAPES 10
#define TAPE_BUF_SIZE 65536 /* max variable block buffer (0xffff) */
#define TAPE_BLOCK_BYTES 720 /* standard 120-word (6-blockette) block */

/* External Function device types (0x41cd98) */
#define DEV_NONE 0
#define DEV_TAPE 002
#define DEV_PTR  010
#define DEV_PTP  040

/* Read bias levels (Paprotny Table VIII: 02 00001 5/6/70000) */
#define TAPE_BIAS_NORMAL 0
#define TAPE_BIAS_LOW    1
#define TAPE_BIAS_HIGH   2

#pragma pack(push, 1)
typedef struct {
  unsigned char bot;      /* +0x00: at beginning of tape */
  unsigned char eot;      /* +0x01: end of tape / tape mark / error */
  unsigned char eof;      /* +0x02: physical end of file */
  unsigned char pad0;     /* +0x03: alignment */
  int block_num;          /* +0x04: block counter */
  FILE *fp;               /* +0x08: host file stream */
  uint16_t cur_len;       /* +0x0c: current block byte length */
  uint16_t prev_len;      /* +0x0e: previous block byte length */
  uint8_t flags;          /* +0x10: 0x40 = tape mark, 0x20 = data */
  uint8_t interlocked;    /* +0x11: rewound with interlock (02 00400) */
  uint8_t pad1[2];        /* +0x12..0x13: 20-byte struct size */
} Uniservo;
#pragma pack(pop)

extern Uniservo tape_units[MAX_TAPES];
extern int ef_device;
extern int trace_io;
extern unsigned long tape_reads[MAX_TAPES];
extern unsigned long tape_writes[MAX_TAPES];
void tape_reset_stats(int unit_idx);

/* Tape & I/O functions */
Uniservo *tape_mount(const char *path, const char *mode);
void tape_unmount(Uniservo *u);
int tape_check_bot(Uniservo *u);
int tape_check_eof(Uniservo *u);
void tape_read_hdr(void *dst, Uniservo *u);
void tape_backspace_hdr(void *dst, Uniservo *u);
uint16_t tape_read_block(void *buf, uint16_t max_len, Uniservo *u);
uint16_t tape_write_block(void *buf, uint16_t len, Uniservo *u);
void tape_skip_forward(Uniservo *u);
void tape_skip_backward(Uniservo *u);
void tape_rewind(Uniservo *u);
void tape_to_eot(Uniservo *u);

unsigned long long tape_unpack_word(void);
unsigned long long tape_unpack_word_back(void);
void tape_pack_word(unsigned long long word);

void tape_master_clear(void);
int ef_select(void);
int ext_read(unsigned int j_flag);
int ext_write(unsigned int j_flag);
void print_char(unsigned int v_addr);
void punch_char(unsigned int v_addr, unsigned int j_flag);

#endif
