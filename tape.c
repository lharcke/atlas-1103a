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

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "atlas.h"

#include "io.h"
#include "tape.h"

Uniservo tape_units[MAX_TAPES];
int ef_device = DEV_NONE;
int trace_io = 0;
unsigned long tape_reads[MAX_TAPES];
unsigned long tape_writes[MAX_TAPES];

static int tape_unit_num(const Uniservo *u) {
  if (u >= tape_units && u < tape_units + MAX_TAPES) {
    return (int)(u - tape_units) + 1;
  }
  return -1;
}

void tape_reset_stats(int unit_idx) {
  if (unit_idx >= 0 && unit_idx < MAX_TAPES) {
    tape_reads[unit_idx] = 0;
    tape_writes[unit_idx] = 0;
  }
}

static int tape_unit_idx = 0;          /* 0x4795ea (0..9) */
static uint8_t tape_cmd = 0;           /* 0x4795ec */
static uint8_t tape_sub = 0;           /* 0x4795ed */
static uint8_t tape_mode = 0;          /* 0x4795ee */
static uint16_t tape_count = 0;        /* 0x4795e8 */

static uint8_t tape_buf[TAPE_BUF_SIZE]; /* 0x4795ef */
static int tape_buf_pos = 0;           /* 0x41cd9c */
static int tape_buf_len = 0;           /* 0x41cda0 */
static int tape_need_block = 0;        /* 0x41cda4 */
static int tape_active = 0;            /* 0x41cda8 */
static int tape_write_pending = 0;     /* 0x41cdac */

static uint8_t tape_bias = TAPE_BIAS_NORMAL; /* global across all Uniservos */
static uint8_t tape_cont_mode = 0;           /* 0 = Variable Block, 1 = Continuous Data */
static int tape_interlock_fault = 0;         /* deferred fault per Section V.f.I.G.6 */

/* 0x405da4: check if stream is at byte offset 0 */
int tape_check_bot(Uniservo *u) {
  u->bot = (ftell(u->fp) == 0) ? 1 : 0;
  u->eot = u->bot;
  return u->bot;
}

/* 0x405dd3: check if stream is at physical EOF */
int tape_check_eof(Uniservo *u) {
  long pos = ftell(u->fp);
  fseek(u->fp, 0, SEEK_END);
  long end = ftell(u->fp);
  u->eof = (end <= pos) ? 1 : 0;
  u->eot = u->eof;
  fseek(u->fp, pos, SEEK_SET);
  return u->eof;
}

/* 0x405e3c: open host tape image and allocate Uniservo descriptor */
Uniservo *tape_mount(const char *path, const char *mode) {
  char fullpath[256];
  strncpy(fullpath, path, sizeof(fullpath) - 5);
  fullpath[sizeof(fullpath) - 5] = '\0';
  if (!strchr(fullpath, '.')) {
    strcat(fullpath, ".tap");
  }

  Uniservo *u = (Uniservo *)calloc(1, sizeof(Uniservo));
  if (!u) return NULL;

  u->fp = fopen(fullpath, mode);
  if (!u->fp) {
    free(u);
    return NULL;
  }
  u->block_num = 1;
  u->bot = 1;
  fseek(u->fp, 0, SEEK_END);
  u->eof = (ftell(u->fp) == 0) ? 1 : 0;
  fseek(u->fp, 0, SEEK_SET);
  return u;
}

/* 0x405eff: close tape image and free descriptor */
void tape_unmount(Uniservo *u) {
  if (u) {
    if (u->fp) fclose(u->fp);
    free(u);
  }
}

/* 0x405f1f: read 6-byte block header forward */
void tape_read_hdr(void *dst, Uniservo *u) {
  if (tape_check_eof(u)) return;
  u->bot = 0;
  size_t n = fread(dst, 1, 6, u->fp);
  if (n != 6) {
    u->eof = 1;
    u->eot = 1;
    return;
  }
  if (u->flags & 0x40) {
    u->eot = 1;
    u->block_num++;
  } else {
    u->eot = 0;
  }
}

/* 0x405f99: read 6-byte block header backward */
void tape_backspace_hdr(void *dst, Uniservo *u) {
  if (tape_check_bot(u)) return;
  fseek(u->fp, -6, SEEK_CUR);
  size_t n = fread(dst, 1, 6, u->fp);
  if (n != 6) {
    u->eof = 1;
    u->eot = 1;
    return;
  }
  fseek(u->fp, -6, SEEK_CUR);
  if (u->flags & 0x40) {
    u->eot = 1;
    u->block_num--;
  } else {
    u->eot = 0;
  }
}
/* 0x40615d: read one block forward into buf */
uint16_t tape_read_block(void *buf, uint16_t max_len, Uniservo *u) {
  int un = tape_unit_num(u);
  tape_read_hdr(&u->cur_len, u);
  if (u->eot) {
    if (trace_io) {
      printf("[trace io] read  u%d blk=%d %s\n", un, u->block_num,
             (u->flags & 0x40) ? "TM" : (u->eof ? "EOF" : "EOT"));
    }
    return 0;
  }
  uint8_t *tmp = (uint8_t *)malloc(u->cur_len);
  uint16_t got = (uint16_t)fread(tmp, 1, u->cur_len, u->fp);
  uint16_t copy_len = (max_len < got) ? max_len : got;
  memcpy(buf, tmp, copy_len);
  free(tmp);
  if (un >= 1 && un <= MAX_TAPES) tape_reads[un - 1]++;
  if (trace_io) {
    printf("[trace io] read  u%d blk=%d bytes=%u\n", un, u->block_num, copy_len);
  }
  return copy_len;
}

/* 0x406035: read one block backward into buf */
uint16_t tape_read_block_back(void *buf, uint16_t max_len, Uniservo *u) {
  uint16_t len;
  uint16_t copy_len = 0;
  if (!tape_check_bot(u)) {
    tape_backspace_hdr(&u->cur_len, u);
    len = u->prev_len;
    fseek(u->fp, -6, SEEK_CUR);
  } else {
    len = u->cur_len;
  }
  if (len != 0) {
    uint8_t *tmp = (uint8_t *)malloc(len);
    fseek(u->fp, -(long)len, SEEK_CUR);
    uint16_t got = (uint16_t)fread(tmp, 1, len, u->fp);
    copy_len = (max_len < got) ? max_len : got;
    memcpy(buf, tmp, copy_len);
    free(tmp);
    fseek(u->fp, -(long)len, SEEK_CUR);
  }
  tape_backspace_hdr(&u->cur_len, u);
  return copy_len;
}

/* Step backward across one 720-byte logical block group (1x720 or 6x120) */
static void tape_skip_group_back(Uniservo *u) {
  int skipped = 0;
  while (skipped < TAPE_BLOCK_BYTES && !tape_check_bot(u)) {
    uint16_t len = u->cur_len;
    long pos = ftell(u->fp);
    if (pos < (long)(6 + len)) {
      tape_rewind(u);
      break;
    }
    fseek(u->fp, -(long)(6 + len), SEEK_CUR);
    long rec_start = ftell(u->fp);
    uint16_t hdr[3];
    if (fread(hdr, 1, 6, u->fp) != 6) {
      tape_rewind(u);
      break;
    }
    fseek(u->fp, rec_start, SEEK_SET);
    u->cur_len = hdr[1]; /* prev_len becomes length of record before rec_start */
    u->prev_len = 0;
    if (len == 0) {
      if (rec_start == 0) tape_rewind(u);
      break;
    }
    skipped += len;
    if (rec_start == 0) {
      tape_rewind(u);
      break;
    }
  }
}

/* Read forward one logical block into buf.
 * In Fixed Block mode (mode == 0), collects one 720-byte group (1x720 or 6x120).
 * In Variable Block mode (mode != 0), collects one physical record.
 */
static uint16_t tape_read_group(uint8_t *buf, Uniservo *u) {
  int target = (tape_mode == 0) ? TAPE_BLOCK_BYTES : TAPE_BUF_SIZE;
  int collected = 0;

  while (collected < target && !tape_check_eof(u)) {
    int rem = TAPE_BUF_SIZE - collected;
    if (rem > 0xffff) rem = 0xffff;
    uint16_t got = tape_read_block(buf + collected, (uint16_t)rem, u);
    if (got == 0) break;
    collected += got;
    if (tape_mode != 0) break;
  }
  return (uint16_t)collected;
}

/* Read backward one logical block into buf in physical reverse byte order
 * (last line on tape -> buf[0], ..., first line on tape -> buf[collected-1]).
 * In Fixed Block mode (mode == 0), collects one 720-byte group (1x720 or 6x120).
 * In Variable Block mode (mode == 3), collects one physical record.
 */
static uint16_t tape_read_group_back(uint8_t *buf, Uniservo *u) {
  int target = (tape_mode == 0) ? TAPE_BLOCK_BYTES : TAPE_BUF_SIZE;
  int collected = 0;
  uint8_t fwd[TAPE_BUF_SIZE];

  while (collected < target && !tape_check_bot(u)) {
    uint16_t len = u->cur_len;
    long pos = ftell(u->fp);
    if (pos < (long)(6 + len)) {
      tape_rewind(u);
      break;
    }
    if (len == 0) {
      /* Tape mark encountered while reading backward */
      fseek(u->fp, -6, SEEK_CUR);
      uint16_t hdr[3];
      if (fread(hdr, 1, 6, u->fp) == 6) {
        u->cur_len = hdr[1];
      }
      fseek(u->fp, -6, SEEK_CUR);
      u->eot = 1;
      break;
    }
    if (collected + len > target) {
      tape_rewind(u);
      break;
    }
    fseek(u->fp, -(long)(6 + len), SEEK_CUR);
    long rec_start = ftell(u->fp);
    uint16_t hdr[3];
    if (fread(hdr, 1, 6, u->fp) != 6) {
      tape_rewind(u);
      break;
    }
    size_t got = fread(fwd + (target - collected - len), 1, len, u->fp);
    (void)got;
    fseek(u->fp, rec_start, SEEK_SET);
    u->cur_len = hdr[1]; /* prev_len for next record backward */
    u->prev_len = 0;
    collected += len;
    if (rec_start == 0) {
      u->bot = 1;
      break;
    }
    if (tape_mode != 0) {
      /* Variable block mode reads a single physical block */
      break;
    }
  }

  /* Reverse byte stream so physical last tape line is at buf[0] */
  if (collected > 0) {
    uint8_t *src = fwd + (target - collected);
    for (int i = 0; i < collected; i++) {
      buf[i] = src[collected - 1 - i];
    }
  }
  return (uint16_t)collected;
}

/* 0x406213: write 6-byte header + len bytes to tape */
uint16_t tape_write_block(void *buf, uint16_t len, Uniservo *u) {
  int un = tape_unit_num(u);
  fseek(u->fp, 0, SEEK_CUR); /* ISO C: synchronize stream before switching read -> write */
  u->prev_len = u->cur_len;
  u->cur_len = len;
  u->flags = 0xa0; /* data block + written bit */
  fwrite(&u->cur_len, 1, 6, u->fp);
  uint16_t written = (uint16_t)fwrite(buf, 1, len, u->fp);
  fflush(u->fp);
  u->bot = 0;
  u->eof = 1;
  if (un >= 1 && un <= MAX_TAPES) tape_writes[un - 1]++;
  if (trace_io) {
    printf("[trace io] write u%d blk=%d bytes=%u\n", un, u->block_num, written);
  }
  return written;
}

/* 0x40628b: skip one block forward */
void tape_skip_forward(Uniservo *u) {
  tape_read_hdr(&u->cur_len, u);
  if (!u->eot) {
    fseek(u->fp, u->cur_len, SEEK_CUR);
  } else {
    tape_check_eof(u);
  }
}

/* 0x4062ce: skip one block backward */
void tape_skip_backward(Uniservo *u) {
  if (ftell(u->fp) > 0) {
    uint16_t back_len = u->prev_len ? u->prev_len : u->cur_len;
    fseek(u->fp, -(long)back_len, SEEK_CUR);
    tape_backspace_hdr(&u->cur_len, u);
  } else {
    tape_check_bot(u);
  }
}
/* 0x40631a: rewind tape to BOT */
void tape_rewind(Uniservo *u) {
  int un = tape_unit_num(u);
  fseek(u->fp, 0, SEEK_SET);
  u->bot = 1;
  u->eot = 0;
  u->eof = 0;
  u->block_num = 1;
  u->cur_len = 0;
  u->prev_len = 0;
  if (trace_io) {
    printf("[trace io] rew   u%d -> BOT\n", un);
  }
}

/* 0x406331: advance tape to EOT */
void tape_to_eot(Uniservo *u) {
  do {
    tape_skip_forward(u);
  } while (!u->eot);
}

/* 0x405290: unpack 6 x 6-bit bytes (MSB first, left shifts) into 36-bit word */
unsigned long long tape_unpack_word(void) {
  if (tape_buf_pos < tape_buf_len && (tape_buf_len - tape_buf_pos) < 6) {
    return 0ULL;
  }
  unsigned long long w = 0ULL;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 0] & 0x3f)) << 30;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 1] & 0x3f)) << 24;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 2] & 0x3f)) << 18;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 3] & 0x3f)) << 12;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 4] & 0x3f)) << 6;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 5] & 0x3f));
  tape_buf_pos += 6;
  return w;
}

/* Unpack 6 x 6-bit bytes on Read Backward (LSB first, 5 right shifts per Paprotny p. 59) */
unsigned long long tape_unpack_word_back(void) {
  if (tape_buf_pos < tape_buf_len && (tape_buf_len - tape_buf_pos) < 6) {
    return 0ULL;
  }
  unsigned long long w = 0ULL;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 0] & 0x3f));
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 1] & 0x3f)) << 6;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 2] & 0x3f)) << 12;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 3] & 0x3f)) << 18;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 4] & 0x3f)) << 24;
  w |= ((unsigned long long)(tape_buf[tape_buf_pos + 5] & 0x3f)) << 30;
  tape_buf_pos += 6;
  return w;
}

/* 0x40539d: pack 36-bit word into 6 x 6-bit bytes (MSB first) */
void tape_pack_word(unsigned long long word) {
  tape_buf[tape_buf_pos++] = (uint8_t)((word >> 30) & 0x3f);
  tape_buf[tape_buf_pos++] = (uint8_t)((word >> 24) & 0x3f);
  tape_buf[tape_buf_pos++] = (uint8_t)((word >> 18) & 0x3f);
  tape_buf[tape_buf_pos++] = (uint8_t)((word >> 12) & 0x3f);
  tape_buf[tape_buf_pos++] = (uint8_t)((word >> 6) & 0x3f);
  tape_buf[tape_buf_pos++] = (uint8_t)(word & 0x3f);
  tape_buf_len += 6;
}

/* 0x405465: flush 720-byte buffer to tape */
static void tape_flush_write(void) {
  Uniservo *u = &tape_units[tape_unit_idx];
  if (tape_mode == 1 || tape_mode == 2) {
    for (int i = 0; i < 6; i++) {
      tape_write_block(&tape_buf[i * 120], 120, u);
    }
  } else {
    tape_write_block(tape_buf, TAPE_BLOCK_BYTES, u);
  }
  tape_buf_len = 0;
  tape_buf_pos = 0;
}

/* 0x404e2a: validate Uniservo unit 0..9 */
static int tape_unit_valid(void) {
  if (tape_unit_idx < 0 || tape_unit_idx >= MAX_TAPES) {
    printf("\aUniservo unit %d out of range\n", tape_unit_idx + 1);
    return 0;
  }
  if (!tape_units[tape_unit_idx].fp) {
    printf("\aUniservo unit %d not mounted\n", tape_unit_idx + 1);
    return 0;
  }
  if (tape_units[tape_unit_idx].interlocked) {
    printf("\aUniservo unit %d interlocked\n", tape_unit_idx + 1);
    return 0;
  }
  return 1;
}

static int tape_flush_pending(int prev_unit, uint8_t prev_cmd, uint8_t prev_mode) {
  if ((prev_cmd == 3 || prev_cmd == 7) && tape_buf_len > 0) {
    int saved_unit = tape_unit_idx;
    tape_unit_idx = prev_unit;
    if (trace_io) {
      printf("[trace io] flush u%d pending=%d mode=%u\n",
             prev_unit + 1, tape_buf_len, prev_mode);
    }
    if (!tape_unit_valid()) {
      tape_unit_idx = saved_unit;
      return 0;
    }
    if (prev_mode == 1 || prev_mode == 2) {
      int nblk = tape_buf_len / 120;
      for (int i = 0; i < nblk; i++) {
        tape_write_block(&tape_buf[i * 120], 120, &tape_units[tape_unit_idx]);
      }
      int rem = tape_buf_len % 120;
      if (rem > 0) {
        tape_write_block(&tape_buf[nblk * 120], (uint16_t)rem, &tape_units[tape_unit_idx]);
      }
    } else {
      tape_write_block(tape_buf, (uint16_t)tape_buf_len, &tape_units[tape_unit_idx]);
    }
    tape_buf_len = 0;
    tape_buf_pos = 0;
    tape_unit_idx = saved_unit;
  }
  return 1;
}

/* 0x404e8d: Uniservo EF-v command decoder */
static int tape_ef(void) {
  if (tape_interlock_fault) {
    printf("\aUniservo unit %d interlocked (MT-Fault)\n", tape_unit_idx + 1);
    tape_interlock_fault = 0;
    return 0;
  }

  int prev_unit = tape_unit_idx;
  uint8_t prev_cmd = tape_cmd;
  uint8_t prev_mode = tape_mode;
  uint16_t unit_field = (uint16_t)((iob >> 12) & 0xfff);
  uint32_t low24 = (uint32_t)(iob & 0xffffff);

  tape_cmd = (uint8_t)((iob >> 16) & 0x7);
  tape_sub = (uint8_t)((iob >> 22) & 0x3);
  tape_mode = (uint8_t)((iob >> 19) & 0x3);
  tape_count = (uint16_t)(iob & 0xfff);

  int interlock_req = (int)((iob >> 24) & 0x1);
  int low = unit_field & 0xf;

  /* Paprotny Table VIII: Change Bias (02 00001 5/6/70000) affects all Uniservos */
  if (tape_cmd == 0 && tape_sub == 0 && !interlock_req && tape_mode == 0 &&
      (low24 == 0000150000 || low24 == 0000160000 || low24 == 0000170000)) {
    if (low24 == 0000150000) tape_bias = TAPE_BIAS_NORMAL;
    else if (low24 == 0000160000) tape_bias = TAPE_BIAS_LOW;
    else tape_bias = TAPE_BIAS_HIGH;
    tape_cmd = prev_cmd;
    tape_mode = prev_mode;
    ef_device = DEV_TAPE;
    return 1;
  }

  /* Paprotny Table VIII: Change Mode (02 00010 00000) toggles Variable vs. Continuous */
  if (tape_cmd == 0 && tape_sub == 0 && !interlock_req && low24 == 0001000000) {
    tape_cont_mode ^= 1;
    tape_cmd = prev_cmd;
    tape_mode = prev_mode;
    ef_device = DEV_TAPE;
    return 1;
  }

  if (low == 0xd || low == 0xe || low == 0xf) {
    tape_cmd = prev_cmd;
    tape_mode = prev_mode;
    return 1;
  }
  if (low != 0) {
    tape_unit_idx = low - 1;
  }

  /* Paprotny Section V.f.I.G.6: EF to an interlocked unit loads TCR without
   * immediate fault; subsequent EF/ER/EW triggers the hang/fault.
   */
  if (tape_unit_idx >= 0 && tape_unit_idx < MAX_TAPES &&
      tape_units[tape_unit_idx].fp && tape_units[tape_unit_idx].interlocked) {
    tape_interlock_fault = 1;
    ef_device = DEV_TAPE;
    return 1;
  }

  if (tape_cmd == 0 && tape_sub == 0 && !interlock_req) {
    printf("\aUniservo unit %d: invalid EF %012llo\n", tape_unit_idx + 1, iob);
    return 0;
  }
  if (tape_cmd != 0) {
    if (trace_io) {
      printf("[trace io] EF    u%d cmd=%u sub=%u mode=%u cnt=%u word=%012llo\n",
             tape_unit_idx + 1, tape_cmd, tape_sub, tape_mode, tape_count, iob);
    }
    switch (tape_cmd) {
    case 1: /* Read forward (02 00002 u0000 fixed, 02 00062 u0000 var) */
      if (!tape_unit_valid()) return 0;
      if (!tape_flush_pending(prev_unit, prev_cmd, prev_mode)) return 0;
      tape_buf_pos = 0;
      tape_buf_len = tape_read_group(tape_buf, &tape_units[tape_unit_idx]);
      tape_need_block = 0;
      tape_active = 1;
      break;
    case 2: /* Move forward / backward (02 00004 uxxxx / 02 00014 uxxxx) */
      if (!tape_unit_valid()) return 0;
      if (!tape_flush_pending(prev_unit, prev_cmd, prev_mode)) return 0;
      if (tape_mode == 3 && ((iob >> 15) & 1)) {
        while (tape_count > 0 && !tape_units[tape_unit_idx].bot) {
          tape_skip_backward(&tape_units[tape_unit_idx]);
          tape_count--;
        }
      } else {
        while (tape_count > 0 && !tape_units[tape_unit_idx].eot) {
          int skipped = 0;
          while (skipped < TAPE_BLOCK_BYTES) {
            uint16_t n = tape_read_block(tape_buf, 0xffff, &tape_units[tape_unit_idx]);
            if (n == 0) break;
            skipped += n;
            if (tape_mode == 3) break; /* variable block mode counts physical blocks */
          }
          if (tape_mode == 0 && skipped > 0 && skipped != TAPE_BLOCK_BYTES) {
            printf("\aUniservo unit %d: block length mismatch\n", tape_unit_idx + 1);
            return 0;
          }
          tape_count--;
        }
      }
      tape_active = 0;
      break;
    case 3:
    case 7: /* Write / prepare buffer (02 00006/00016 fixed, 02 00066 var) */
      if (!tape_unit_valid()) return 0;
      if (!tape_flush_pending(prev_unit, prev_cmd, prev_mode)) return 0;
      tape_buf_len = 0;
      tape_buf_pos = 0;
      tape_write_pending = (tape_mode == 0 && tape_sub == 3) ? 1 : 0;
      tape_active = 1;
      break;
    case 5: /* Read backward (02 00012 u0000 fixed, 02 00072 u0000 var) */
      if (!tape_unit_valid()) return 0;
      if (!tape_flush_pending(prev_unit, prev_cmd, prev_mode)) return 0;
      tape_buf_pos = 0;
      tape_buf_len = tape_read_group_back(tape_buf, &tape_units[tape_unit_idx]);
      if (tape_buf_len > 0) tape_reads[tape_unit_idx]++;
      if (trace_io) {
        printf("[trace io] rdbk  u%d blk=%d bytes=%d\n",
               tape_unit_idx + 1, tape_units[tape_unit_idx].block_num, tape_buf_len);
      }
      tape_need_block = 0;
      tape_active = 1;
      break;
    case 6: /* Backspace block (02 00014 uxxxx) */
      if (!tape_unit_valid()) return 0;
      if (!tape_flush_pending(prev_unit, prev_cmd, prev_mode)) return 0;
      if (tape_count == 0) tape_count = 1;
      while (tape_count > 0 && !tape_units[tape_unit_idx].bot) {
        if (tape_mode == 0) {
          tape_skip_group_back(&tape_units[tape_unit_idx]);
        } else {
          tape_skip_backward(&tape_units[tape_unit_idx]);
        }
        tape_count--;
      }
      tape_active = 0;
      break;
    default:
      printf("\aUniservo unit %d: unknown cmd %d\n", tape_unit_idx + 1, tape_cmd);
      return 0;
    }
  } else {
    /* tape_cmd == 0, subcommand in tape_sub / bit 24 (Table VIII) */
    if (trace_io) {
      printf("[trace io] EF    u%d cmd=0 sub=%u mode=%u word=%012llo\n",
             tape_unit_idx + 1, tape_sub, tape_mode, iob);
    }
    if (tape_sub == 1 || tape_sub == 2) {
      if (!tape_unit_valid()) return 0;
      if (!tape_flush_pending(prev_unit, prev_cmd, prev_mode)) return 0;
      tape_rewind(&tape_units[tape_unit_idx]);
      if (tape_sub == 2) tape_units[tape_unit_idx].interlocked = 1;
      tape_active = 0;
    } else if (tape_sub == 3) {
      if (!tape_flush_pending(prev_unit, prev_cmd, prev_mode)) return 0;
      tape_active = 0;
      tape_buf_len = 0;
      tape_buf_pos = 0;
      tape_cmd = prev_cmd;
      tape_mode = prev_mode;
    }
  }
  ef_device = DEV_TAPE;
  return 1;
}

/* 0x404d64: Paper Tape Reader EF-v */
static int ptr_ef(void) {
  ef_device = DEV_NONE;
  int op = (int)((iob >> 15) & 0x7fff);
  switch (op) {
  case 1: /* stop */
    if (!ptr) {
      printf("\aEF-v: paper tape reader not connected\n");
      return 0;
    }
    ef_device = DEV_PTR;
    return 1;
  case 2: /* start */
  case 3: /* step */
    if (!ptr) {
      printf("\aEF-v: paper tape reader not connected\n");
      return 0;
    }
    ef_device = DEV_PTR;
    return 1;
  default:
    printf("\aEF-v: unknown PTR operation %012llo\n", iob);
    return 0;
  }
}

/* Reset tape control state on Master Clear (U-1519 Sec. 5-39, 5-119, 5-254) */
void tape_master_clear(void) {
  ef_device = DEV_NONE;
  tape_cmd = 0;
  tape_sub = 0;
  tape_mode = 0;
  tape_count = 0;
  tape_buf_pos = 0;
  tape_buf_len = 0;
  tape_need_block = 0;
  tape_active = 0;
  tape_write_pending = 0;
  tape_bias = TAPE_BIAS_NORMAL;
  tape_cont_mode = 0;
  tape_interlock_fault = 0;
}

/* 0x405a27: Top-level EF-v dispatcher */
int ef_select(void) {
  int dev = (int)((iob >> 30) & 0x3f);
  switch (dev) {
  case DEV_TAPE:
    return tape_ef();
  case DEV_PTR:
    return ptr_ef();
  case DEV_PTP:
    printf("\aEF-v: PTP external function %012llo\n", iob);
    return 0;
  default:
    printf("\aEF-v: unknown device %012llo\n", iob);
    return 0;
  }
}

static int tape_status_read(void);

/* 0x4055c2: Uniservo ERjv */
static int tape_ext_read(unsigned int j_flag) {
  if (tape_interlock_fault) {
    printf("\aUniservo unit %d interlocked (MT-Fault)\n", tape_unit_idx + 1);
    tape_interlock_fault = 0;
    return 0;
  }
  if (!j_flag) return tape_status_read();
  Uniservo *u = &tape_units[tape_unit_idx];
  if (tape_cmd == 1 || tape_cmd == 5) {
    if (tape_need_block && tape_active) {
      tape_buf_len = (tape_cmd == 5)
        ? tape_read_group_back(tape_buf, u)
        : tape_read_group(tape_buf, u);
      if (tape_buf_len == 0 || (tape_buf_len % 6) != 0) {
        printf("\aUniservo unit %d: invalid block size %d\n", tape_unit_idx + 1, tape_buf_len);
        return 0;
      }
      tape_buf_pos = 0;
      tape_need_block = 0;
    }
    iob = (tape_cmd == 5) ? tape_unpack_word_back() : tape_unpack_word();
    return 1;
  } else if (tape_cmd == 3 || tape_cmd == 7) {
    if (!tape_active) {
      printf("\aUniservo unit %d: not active for read\n", tape_unit_idx + 1);
      return 0;
    }
    tape_pack_word(iob);
    if (tape_buf_pos >= TAPE_BLOCK_BYTES) {
      tape_flush_write();
      if (tape_write_pending) {
        tape_write_pending = 0;
        tape_active = 0;
      }
    }
    return 1;
  }
  printf("\aUniservo unit %d: bad cmd %d in ERjv\n", tape_unit_idx + 1, tape_cmd);
  return 0;
}

/* 0x405241: PTR ERjv */
static int ptr_ext_read(unsigned int j_flag) {
  if (!ptr) {
    printf("\aERjv: paper tape reader not connected\n");
    return 0;
  }
  if (j_flag) {
    iob = 0ULL;
  } else {
    ioa = (unsigned char)fgetc(ptr);
  }
  return 1;
}

/* 0x405aa4: Top-level ext_read(j) called from atlas.c */
int ext_read(unsigned int j_flag) {
  switch (ef_device) {
  case DEV_TAPE:
    return tape_ext_read(j_flag);
  case DEV_PTR:
    return ptr_ext_read(j_flag);
  default:
    printf("\aERjv: no external device selected\n");
    return 0;
  }
}

/* 0x405744: Uniservo IOA status read (ERjv/EWjv j=0) */
static int tape_status_read(void) {
  if (tape_cmd != 1 && tape_cmd != 5) {
    printf("\aUniservo: invalid status read\n");
    return 0;
  }
  Uniservo *u = &tape_units[tape_unit_idx];
  if (tape_need_block && tape_active) {
    tape_buf_len = (tape_cmd == 5)
      ? tape_read_group_back(tape_buf, u)
      : tape_read_group(tape_buf, u);
    tape_buf_pos = 0;
    tape_need_block = 0;
  }
  ioa = 0;
  if (tape_buf_pos >= tape_buf_len && tape_buf_len > 0) {
    if (tape_mode == 0) {
      /* Paprotny Section V.f.I.F.2 (p. 61): N != 720 -> Sprocket Error (IOA = 10 octal)
       * and automatic stop of tape movement.
       */
      if (tape_buf_len > TAPE_BLOCK_BYTES || (tape_buf_len % 6) != 0) {
        ioa = 010;
        tape_active = 0;
      } else {
        ioa = 0;
        if (tape_sub == 3) tape_active = 0;
        else tape_need_block = 1;
      }
    } else {
      /* Variable Block Length mode (Paprotny Section V.f.II.C, p. 65-66) */
      ioa = 2;
      if (tape_sub == 3) tape_active = 0;
      else tape_need_block = 1;
    }
  } else if (u->eot || u->eof) {
    ioa = 4;
    tape_active = 0;
  } else if ((tape_buf_len - tape_buf_pos) < 6) {
    /* Incomplete final word (1..5 leftover lines) */
    if (tape_mode == 0) {
      ioa = 010;
      tape_active = 0;
    } else {
      ioa = 012;
      if (tape_sub == 3) tape_active = 0;
      else tape_need_block = 1;
    }
  }
  return 1;
}

/* 0x40587b: Uniservo EWjv */
static int tape_ext_write(unsigned int j_flag) {
  (void)j_flag;
  if (tape_interlock_fault) {
    printf("\aUniservo unit %d interlocked (MT-Fault)\n", tape_unit_idx + 1);
    tape_interlock_fault = 0;
    return 0;
  }
  Uniservo *u = &tape_units[tape_unit_idx];
  if (tape_cmd == 1) {
    if (tape_need_block && tape_active) {
      tape_buf_len = tape_read_group(tape_buf, u);
      tape_buf_pos = 0;
      tape_need_block = 0;
    }
    if (u->eot || u->eof || tape_buf_pos >= tape_buf_len) return 0;
    iob = tape_unpack_word();
    return 1;
  } else if (tape_cmd == 3 || tape_cmd == 7) {
    if (!tape_active) {
      printf("\aUniservo unit %d: not active for write\n", tape_unit_idx + 1);
      return 0;
    }
    tape_pack_word(iob);
    if (tape_buf_len == 0) {
      printf("\aUniservo unit %d: empty write buffer\n", tape_unit_idx + 1);
      return 0;
    }
    if ((tape_mode == 0 && tape_buf_len >= TAPE_BLOCK_BYTES) ||
        tape_buf_len + 6 > TAPE_BUF_SIZE) {
      tape_flush_write();
      if (tape_write_pending) {
        tape_write_pending = 0;
        tape_active = 0;
      }
    }
    return 1;
  }
  printf("\aUniservo unit %d: bad cmd %d in EWjv\n", tape_unit_idx + 1, tape_cmd);
  return 0;
}

/* 0x405aff: Top-level ext_write(j) called from atlas.c */
int ext_write(unsigned int j_flag) {
  switch (ef_device) {
  case DEV_TAPE:
    if (!j_flag) return tape_status_read();
    return tape_ext_write(j_flag);
  case DEV_PTR:
    printf("\aEWjv: cannot write to paper tape reader\n");
    return 0;
  default:
    printf("\aEWjv: no external device selected\n");
    return 0;
  }
}
