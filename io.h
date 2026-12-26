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

#ifndef IO_H
#define IO_H

// I/O registers
extern unsigned char ioa;
extern unsigned long long iob;
extern unsigned char twr; // typewriter
extern unsigned char hpr; // high-speed punch

// pointers to current a and b devices
extern FILE *a_dev;
extern FILE *b_dev;

extern FILE *tw;
extern FILE *ptr;
extern FILE *ptp;

extern int twshft_flag;

#define END_LINE '\n'
extern unsigned char tc[2][64];

#endif
