/*
 * Atlas - UNIVAC Scientific 1103A Emulator
 * Copyright (C) 2004-2026 Leif Harcke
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

// as2md - convert octal to drum image

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

unsigned long long md[4*4096];

int main(int argc, char *argv[]) {
  FILE *fid;
  const char *infile = (argc > 1) ? argv[1] : "cpu_diag.txt";
  char line[256];
  unsigned int addr, op, u, v;
  unsigned long long word;
  unsigned int baseaddr = 040000;
  char junk[40];
  int addr_delta = 0;
  int addr_delta_prev = 0;

  fid = fopen(infile, "r");
  if (fid == NULL) {
    perror(infile);
    return 1;
  }

  while (fgets(line, sizeof(line), fid) != NULL) {
    if (strncmp("START", line, 5) == 0) {
      sscanf(line, "%39s %o", junk, &baseaddr);
      printf("baseaddr: %05o\n", baseaddr);
    } else if (isdigit((unsigned char)line[0])) {
      sscanf(line, "%o %o %o %o", &addr, &op, &u, &v);
      word = (((unsigned long long) op) << 30)
           | (((unsigned long long) u) << 15)
           | ((unsigned long long) v);
      addr_delta = baseaddr - addr;
      if (addr_delta != addr_delta_prev) {
        printf("WARNING: address jump: %d\n", addr_delta);
      }
      addr_delta_prev = addr_delta;
      printf("%05o %05o %02o %05o %05o ", baseaddr, addr, op, u, v);
      printf("%012llo\n", word);
      if (baseaddr >= 040000 && baseaddr < 040000 + 4*4096) {
        md[baseaddr - 040000] = word;
      } else {
        fprintf(stderr, "ERROR: drum address %05o out of range\n", baseaddr);
      }
      baseaddr++;
    } else {
      printf("%s", line);
    }
  }
  fclose(fid);

  fid = fopen("md", "w");
  if (fid == NULL) {
    perror("md");
    return 1;
  }
  fwrite(md, sizeof(md[0]), 4*4096, fid);
  fclose(fid);
  return 0;
}
