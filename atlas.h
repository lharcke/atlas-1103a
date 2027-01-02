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

#define VERSION "0.7.7" // see ChangeLog

// This prototype is straight out of the GNU Readline Library manual
char * rl_gets (char * p);

// bitmasks for manipulating parts of words (unsigned int int)
#define WORD_MASK       0777777777777ULL // entire 36 bit word
#define OP_MASK         0770000000000ULL // opcode
#define U_MASK          0007777700000ULL // U address
#define V_MASK          0000000077777ULL // V address
#define BIT34           0200000000000ULL // bit 34
#define BIT35           0400000000000ULL // sign bit
#define BIT36          01000000000000ULL // carry bit
#define BIT63 01000000000000000000000ULL // borrow bit

// bitmasks for manipulating address counter registers
// (which are all of type unsigned int)
#define J_MASK                 070000    // bits u_15 to u_12
#define N_MASK                 007777    // bits u_11 to u_0
#define VHIGH_MASK             077600    // bits v_14 to v_7

// function prototpyes
void halt(int sig_num);
void catch_int(int sig_num);
void run(void);
void run_steps(unsigned long long limit);
void pstate(void);
void cycle(void);
void decode(void);
void io_close(int sig_num);
unsigned long long readaddr(unsigned int addr);
void writeaddr(unsigned int addr, unsigned long long val,
	       unsigned long long bitflag);
void io_open(void);
void nextop(void);
void add(void);
void sub(void);
int is_a(unsigned int addr);
int is_q(unsigned int addr);
void dx(void);
void sx(void);
void cleara(void);
void shifta1(void);
void shifta(unsigned int count);
void shiftq1(void);
void shiftq(unsigned int count);
void mul(void);
void atlas_div(void);
void repeat_cycle(void);
void inc_uavak(unsigned int *addr);
void inc_pak(unsigned int *pak);
void dec_pak(unsigned int *pak);
void split_pcr(void);
void help(void);
void prog_int(int sig_num);
void paddr(unsigned int addr);
void diss(unsigned int addr);
void diss_range(unsigned int start, unsigned int end);
void fshow_range(unsigned int start, unsigned int end);
void print_last_trace(unsigned int count);
void print_tapes(void);
void cli_mount(int unit, const char *filename);
void cli_unmount(int unit);

// control registers
extern unsigned int pak;        // program address counter (15 bits)
#define PAK_START 040000 // starting address at power on
extern unsigned long long pcr;  // program control register (36 bits, curr. instr.)
extern unsigned int mcr;        // main control register (6 most sig. bits of pcr)
extern unsigned int uak;        // "u" operand, (15 next most sig. bits of pcr)
extern unsigned int vak;        // "v" operand, (15 least sig. bits of pcr)
extern unsigned int sar;        // storage address register (15 bits)
extern unsigned int sk;         // shift counter (7 bits)

// This is not part of architecture, but is used by emulator 
// stepwise debugger during RPjnw repeated instructions.
// we need this because the real machine's microcoded operation 
// for RPjnw hijacks the PAK to use it to count the repeats, so
// it is impossible for the stepwise debugger to rely on PAK to point
// to (current instruction + 1) as it should
extern unsigned int pak_repeat;
extern unsigned int j_rpt;

// arithmetic registers
extern unsigned long long al; // accumulator left half (most sig. 36 bits)
extern unsigned long long ar; // accumulator right half (least sig. 36 bits)
extern unsigned long long x;  // 36 bit exchange register
extern unsigned long long q;  // quotient register

// 72 bit register to hold double length extensions of X register this
// is temp storage for emulator, not part of architecture mnemonic:
// atl/r -- accumulator temporary left/right.  We need this temp
// register to ease the adding of 72 bit quantities, since C99 does
// not support unsigned int > 64 bits.
extern unsigned long long atl;	
extern unsigned long long atr;

// storage registers
#define MAX_CORE 3*4096 // 3 banks of 4096 words
#define MAX_DRUM 4*4096 // 4 banks of 4096 words
extern unsigned long long mcs[MAX_CORE]; // core
extern unsigned long long md[MAX_DRUM]; // drum

// parts of words.  Again, these aren't part of the architecture, but
// it is easier to split up the PCR into parts when the instruction is
// fetched via nextop() rather than form them as needed in each case:
// case statement in decode()
extern unsigned int j;
extern unsigned int k;
extern unsigned int n;
extern unsigned int w;

// manually selectable switches, 1 = on, 0 = off
// ms[0] and mj[0] are unused
extern unsigned int ms[4]; // stops
extern unsigned int mj[4]; // jumps

// special addresses for jumps, subroutine calls,
// and program interrupt
extern unsigned int f1;
extern unsigned int f2;
extern unsigned int f3;

extern int run_flag;
extern int fault_flag;
extern int vhigh_flag;
extern int a71borrow_flag;
extern int repeat_flag;
extern int jump_flag;
extern int skip_flag;
extern unsigned int skip_addr;
extern int prog_int_flag;
extern int pak_flag;

// emulator breakpoint array:  bp[i] = 1 if an emulator breakpoint
// is set at octal address i
extern int bp[0100000];
extern int wp[0100000];

// instruction encoding table used in disassembly
extern char opc[64][6];
