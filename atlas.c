/*
 * Atlas - UNIVAC Scientific 1103A Emulator
 * Copyright (C) 2004-2026 Leif Harcke
 * Uniservo magnetic tape and CLI extensions backported from the 2023 Windows
 * v0.5 release by Stephen W. Boyd.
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
#include <math.h>
#include <readline/readline.h>
#include <readline/history.h>
#include <ctype.h>
#include <signal.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <fcntl.h>

#include "atlas.h"
#include "io.h"
#include "tape.h"
#include "fpu.h"

/* Global CPU registers, memory, switches, and breakpoints */
static char *line_read = (char *)NULL;
unsigned int pak;
unsigned long long pcr;
unsigned int mcr;
unsigned int uak;
unsigned int vak;
unsigned int sar;
unsigned int sk;
unsigned long long al;
unsigned long long ar;
unsigned long long x;
unsigned long long q;
unsigned long long atl;
unsigned long long atr;
unsigned long long mcs[MAX_CORE];
unsigned long long md[MAX_DRUM];
unsigned int j;
unsigned int k;
unsigned int n;
unsigned int w;
unsigned int ms[4];
unsigned int mj[4];
int bp[0100000];
int wp[0100000];
static int wp_any = 0;
static unsigned int last_exec_addr = 0;

#define TRACE_BUF_SIZE 64
typedef struct {
  unsigned int addr;
  unsigned long long word;
  unsigned int op;
  unsigned long long al;
  unsigned long long ar;
  unsigned long long q;
} TraceEntry;
static TraceEntry trace_buf[TRACE_BUF_SIZE];
static unsigned int trace_head = 0;
static unsigned int trace_count = 0;

unsigned int pak_repeat = 0;
unsigned int j_rpt = 0;
unsigned int f1 = 000000;
unsigned int f2 = 000001;
unsigned int f3 = 000002;
int run_flag = 0;
int fault_flag = 0;
int vhigh_flag = 0;
int a71borrow_flag = 0;
int repeat_flag = 0;
int jump_flag = 0;
int skip_flag = 0;
unsigned int skip_addr = 0;
int prog_int_flag = 0;
int pak_flag = 0;

char opc[64][6] = {
  "??", "FPuv", "FIuv", "UPuv", "NPuv", "FRj-", "??",   "??",
  "??", "TPuv", "TMuv", "TNuv", "IPxx", "TUuv", "TVuv", "EF-v",
  "??", "RAuv", "LTjkv", "RSuv", "??", "??", "??", "CCuv",
  "??", "SPuk", "SAuk", "SNuk", "SSuk", "ATuv", "STuv", "RJuv",
  "??", "IJuv", "TJuv", "EJuv", "QJuv", "MJjv", "SJuv", "ZJuv",
  "??", "QTuv", "QAuv", "QSuv", "LAuk", "LQuk", "MSjv", "PS--",
  "??", "PR-v", "??",   "PUjv", "FAuv", "FSuv", "FMuv", "FDuv",
  "??", "MPuv", "MAuv", "DVuv", "SFuv", "RPjnw", "ERjv", "EWjv" };

unsigned char ioa = 0;
unsigned long long iob = 0;
unsigned char twr = 0;
unsigned char hpr = 0;

FILE *a_dev = NULL;
FILE *b_dev = NULL;
FILE *tw;
FILE *ptr;
FILE *ptp;
int twshft_flag = 0;

unsigned char tc[2][64] = {
  { '\0', 't', '\0', 'o', ' ', 'h', 'n', 'm',
    '\0', 'l', 'r', 'g', 'i', 'p', 'c', 'v',
    'e', 'z', 'd', 'b', 's', 'y', 'f', 'x',
    'a', 'w', 'j', '9', 'u', 'q', 'k', '0',
    '\0', '\0', '.', '\004', '=', END_LINE, ',', '\017',
    '|', '\t', '1', '\0', '+', '\0', '-', '\016',
    '8', '\b', '5', '\0', '4', '\0', '6', '\0',
    '3', '\0', '7', '\0', '2', '\0', '\0', '\177' },
  { '\0', 'T', ')', 'O', ' ', 'H', 'N', 'M',
    '\0', 'L', 'R', 'G', 'I', 'P', 'C', 'V',
    'E', 'Z', 'D', 'B', 'S', 'Y', 'F', 'X',
    'A', 'W', 'J', '9', 'U', 'Q', 'K', '0',
    '\0', '\0', ')', '\004', '*', END_LINE, '(', '\017',
    '_', '\t', '1', '\0', '/', '\0', '-', '\016',
    '8', '\b', '5', '\0', '4', '\0', '6', '\0',
    '3', '\0', '7', '\0', '2', '\0', '\0', '\177' } };

static char tape_names[MAX_TAPES][256];
static int no_save_drum = 0;
static int strict_exit = 0;
static unsigned long long max_steps = 0;

// mount Uniservo tape unit (1..10)
void cli_mount(int unit, const char *filename) {
  Uniservo *tmp;
  char base[256];
  if (unit < 1 || unit > 10) {
    printf("\aIllegal unit number\n");
    return;
  }
  snprintf(base, sizeof(base), "%s", filename);
  size_t len = strlen(base);
  if (len > 4 && strcmp(base + len - 4, ".tap") == 0) {
    base[len - 4] = '\0';
  }
  int idx = unit - 1;
  if (tape_units[idx].fp != NULL) {
    fclose(tape_units[idx].fp);
    memset(&tape_units[idx], 0, sizeof(Uniservo));
    tape_names[idx][0] = '\0';
    tape_reset_stats(idx);
  }
  tmp = tape_mount(base, "r+b");
  if (tmp != NULL) {
    tape_units[idx] = *tmp;
    free(tmp);
    tape_reset_stats(idx);
    snprintf(tape_names[idx], sizeof(tape_names[idx]), "%s.tap", base);
    printf("Non-blank tape mounted on unit %d (%s)\n", unit, tape_names[idx]);
    return;
  }
  tmp = tape_mount(base, "w+b");
  if (tmp != NULL) {
    tape_units[idx] = *tmp;
    free(tmp);
    tape_reset_stats(idx);
    snprintf(tape_names[idx], sizeof(tape_names[idx]), "%s.tap", base);
    printf("Blank tape mounted on unit %d (%s)\n", unit, tape_names[idx]);
    return;
  }
  printf("\aError mounting tape file: %s.tap\n", base);
}

// unmount Uniservo tape unit (1..10)
void cli_unmount(int unit) {
  if (unit < 1 || unit > 10) {
    printf("\aIllegal unit number\n");
    return;
  }
  int idx = unit - 1;
  if (tape_units[idx].fp != NULL) {
    fclose(tape_units[idx].fp);
    memset(&tape_units[idx], 0, sizeof(Uniservo));
    tape_names[idx][0] = '\0';
    tape_reset_stats(idx);
  }
}

// console interpreter
int main(int argc, char *argv[]) {
  char *myline;		 // console input line from "readline" library
  char command[80];
  int count;

  for (int i = 1; i < argc; i++) {
    if (strcmp(argv[i], "-n") == 0 || strcmp(argv[i], "--no-save-drum") == 0) {
      no_save_drum = 1;
    } else if (strcmp(argv[i], "-e") == 0 || strcmp(argv[i], "--strict") == 0) {
      strict_exit = 1;
    } else if (strcmp(argv[i], "-h") == 0 || strcmp(argv[i], "--help") == 0) {
      printf("Usage: %s [-n|--no-save-drum] [-e|--strict]\n", argv[0]);
      return 0;
    } else {
      fprintf(stderr, "atlas: unknown option: %s\n", argv[i]);
      fprintf(stderr, "Usage: %s [-n|--no-save-drum] [-e|--strict]\n", argv[0]);
      return 1;
    }
  }

  printf("Atlas 1103A emulator version %s\n",VERSION);
  io_open();			// start up I/O devices
  printf("type \"help\" for command list\n");
  pak = PAK_START;
  nextop();
  signal(SIGINT, catch_int);	// trap Ctrl-C 

  // console interpreter loop, exit with Ctrl-D
  while (1) { 

    myline = rl_gets("1103A> ");
    if (myline == NULL) {	// if user indicates end of input
      io_close(0);
    }
    count = sscanf(myline,"%79s",command);

    if (count > 0) {
      if (isalpha(command[0])) {
	if (strcmp("start",command) == 0) {
	  printf("starting... send SIGINT (Ctrl-C) to stop\n");
	  run_flag = 1;
	  fault_flag = 0;
	  signal(SIGINT, halt); // catch Ctrl-C to halt execution
	  signal(SIGUSR1, prog_int); // catch USR1 for program interrupt
	  run();
	  signal(SIGUSR1, SIG_DFL);
	  signal(SIGINT, catch_int);
	  if (fault_flag && trace_count > 0) {
	    print_last_trace(16);
	  }
	  if (strict_exit && fault_flag) {
	    io_close(1);
	  }
	} else if (strcmp("run",command) == 0) {
	  unsigned long long limit = max_steps;
	  char arg[64] = "";
	  if (sscanf(myline,"%79s %63s",command,arg) == 2) {
	    char *endp = NULL;
	    unsigned long long parsed = strtoull(arg, &endp, 10);
	    if (endp == arg || *endp != '\0' || arg[0] == '-') {
	      printf("\aUsage: run [<max_instructions>]\n");
	      continue;
	    }
	    limit = parsed;
	  }
	  printf("starting... send SIGINT (Ctrl-C) to stop\n");
	  run_flag = 1;
	  fault_flag = 0;
	  signal(SIGINT, halt);
	  signal(SIGUSR1, prog_int);
	  run_steps(limit);
	  signal(SIGUSR1, SIG_DFL);
	  signal(SIGINT, catch_int);
	  if (fault_flag && trace_count > 0) {
	    print_last_trace(16);
	  }
	  if (strict_exit && fault_flag) {
	    io_close(1);
	  }
	} else if (strcmp("maxsteps",command) == 0) {
	  char arg[64] = "";
	  if (sscanf(myline,"%79s %63s",command,arg) == 2) {
	    char *endp = NULL;
	    unsigned long long parsed = strtoull(arg, &endp, 10);
	    if (endp == arg || *endp != '\0' || arg[0] == '-') {
	      printf("\aUsage: maxsteps [<n>]\n");
	    } else {
	      max_steps = parsed;
	      if (max_steps == 0) {
		printf("maxsteps: unlimited\n");
	      } else {
		printf("maxsteps: %llu\n", max_steps);
	      }
	    }
	  } else {
	    if (max_steps == 0) {
	      printf("maxsteps: unlimited\n");
	    } else {
	      printf("maxsteps: %llu\n", max_steps);
	    }
	  }
	} else if ((strcmp("step",command) == 0) ||
		   (strcmp("st",command) == 0) ||
		   (strcmp("s",command) == 0)) {
	  fault_flag = 0;
	  cycle();
	  pstate();
	  if (strict_exit && fault_flag) {
	    io_close(1);
	  }
	} else if (strcmp("state",command) == 0) {
	  pstate();
	} else if (strcmp("f1",command) == 0) { // set or toggle f1
	  char arg[32] = "";
	  if (sscanf(myline,"%79s %31s",command,arg) == 2) {
	    if (strcmp(arg,"0") == 0) {
	      f1 = 00;
	      pstate();
	    } else if (strcmp(arg,"1") == 0) {
	      f1 = 040001;
	      pstate();
	    } else {
	      printf("\aUsage: f1 [0|1]\n");
	    }
	  } else {
	    if (f1 == 00) {
	      f1 = 040001;
	    } else {
	      f1 = 00;
	    }
	    pstate();
	  }
	} else if (strcmp("mj",command) == 0) { // set or toggle manual jump
	  unsigned int i = 0;
	  char arg[32] = "";
	  int nargs = sscanf(myline,"%79s %u %31s",command,&i,arg);
	  if ((i >= 1) && (i <= 3)) {
	    if (nargs == 3) {
	      if (strcmp(arg,"0") == 0) {
		mj[i] = 0;
		pstate();
	      } else if (strcmp(arg,"1") == 0) {
		mj[i] = 1;
		pstate();
	      } else {
		printf("\aUsage: mj <1|2|3> [0|1]\n");
	      }
	    } else {
	      mj[i] = !mj[i];
	      pstate();
	    }
	  } else {
	    printf("\aunknown manual jump number %d\n",i);
	  }
	} else if (strcmp("ms",command) == 0) { // set or toggle manual stop
	  unsigned int i = 0;
	  char arg[32] = "";
	  int nargs = sscanf(myline,"%79s %u %31s",command,&i,arg);
	  if ((i >= 1) && (i <= 3)) {
	    if (nargs == 3) {
	      if (strcmp(arg,"0") == 0) {
		ms[i] = 0;
		pstate();
	      } else if (strcmp(arg,"1") == 0) {
		ms[i] = 1;
		pstate();
	      } else {
		printf("\aUsage: ms <1|2|3> [0|1]\n");
	      }
	    } else {
	      ms[i] = !ms[i];
	      pstate();
	    }
	  } else {
	    printf("\aunknown manual stop number %d\n",i);
	  }
	} else if (strcmp("mc",command) == 0) { // Master Clear (U-1519 Sec. 3-5, 3-10)
	  cleara();
	  q = 0ULL;
	  x = 0ULL;
	  ioa = 0;
	  iob = 0ULL;
	  twr = 0;
	  hpr = 0;
	  twshft_flag = 0;
	  vhigh_flag = 0;
	  a71borrow_flag = 0;
	  repeat_flag = 0;
	  jump_flag = 0;
	  prog_int_flag = 0;
	  pak_flag = 0;
	  s = 0;
	  neff = 0;
	  tape_master_clear();
	  pak = PAK_START;
	  nextop();
	  pstate();
	} else if (strcmp("pak",command) == 0) {
	  sscanf(myline,"%79s %o",command,&pak);
	  vhigh_flag = 0;
	  a71borrow_flag = 0;
	  repeat_flag = 0;
	  prog_int_flag = 0;
	  pak_flag = 0;
	  s = 0;
	  neff = 0;
	  nextop();
	  pstate();
	} else if (strcmp("al",command) == 0) {
	  sscanf(myline,"%79s %llo",command,&al);
	  pstate();
	} else if (strcmp("ar",command) == 0) {
	  sscanf(myline,"%79s %llo",command,&ar);
	  pstate();
	} else if (strcmp("q",command) == 0) {
	  sscanf(myline,"%79s %llo",command,&q);
	  pstate();
	} else if (strcmp("sreg",command) == 0) {
	  unsigned int tmp_s = 0;
	  if (sscanf(myline,"%79s %o",command,&tmp_s) == 2) {
	    s = tmp_s & S_MASK;
	    pstate();
	  }
	} else if (strcmp("neff",command) == 0) {
	  char arg[32] = "";
	  if (sscanf(myline,"%79s %31s",command,arg) == 2) {
	    if (strcmp(arg,"0") == 0) {
	      neff = 0;
	      pstate();
	    } else if (strcmp(arg,"1") == 0) {
	      neff = 1;
	      pstate();
	    } else {
	      printf("\aUsage: neff [0|1]\n");
	    }
	  } else {
	    neff = !neff;
	    pstate();
	  }
	} else if (strcmp("help",command) == 0) {
	  help();
	} else if (strcmp("sb",command) == 0) {
	  char arg[32] = "";
	  if (sscanf(myline,"%79s %31s",command,arg) == 2) {
	    unsigned int addr = 0;
	    if (sscanf(arg, "%o", &addr) == 1 && addr <= 077777) {
	      if (bp[addr]) {
		printf("Breakpoint already set at addr: %05o\n", addr);
	      } else {
		bp[addr] = 1;
		printf("Breakpoint set at addr: %05o\n", addr);
	      }
	    } else {
	      printf("\aInvalid address: %s\n", arg);
	    }
	  } else {
	    printf("Usage: sb <addr>\n");
	  }
	} else if (strcmp("cb",command) == 0) {
	  char arg[32] = "";
	  sscanf(myline,"%79s %31s",command,arg);
	  if (strlen(arg) == 0 || strcmp(arg, "all") == 0) {
	    memset(bp, 0, sizeof(bp));
	    printf("All breakpoints cleared\n");
	  } else {
	    unsigned int addr = 0;
	    if (sscanf(arg, "%o", &addr) == 1 && addr <= 077777) {
	      bp[addr] = 0;
	      printf("Breakpoint cleared at addr: %05o\n", addr);
	    } else {
	      printf("\aInvalid address: %s\n", arg);
	    }
	  }
	} else if ((strcmp("bp",command) == 0) ||
		   (strcmp("b",command) == 0)) {
	  char arg[32] = "";
	  sscanf(myline,"%79s %31s",command,arg);
	  if (strlen(arg) == 0) {
	    int found = 0;
	    for (int i = 0; i <= 077777; i++) {
	      if (bp[i]) {
		printf("breakpoint at addr: %05o\n", i);
		found = 1;
	      }
	    }
	    if (!found) {
	      printf("No breakpoints set\n");
	    }
	  } else {
	    unsigned int addr = 0;
	    if (sscanf(arg, "%o", &addr) == 1 && addr <= 077777) {
	      bp[addr] = !bp[addr];
	      if (bp[addr]) {
		printf("Breakpoint set\n");
	      } else {
		printf("Breakpoint cleared\n");
	      }
	    } else {
	      printf("\aInvalid address: %s\n", arg);
	    }
	  }
	} else if ((strcmp("exit",command) == 0) ||
		   (strcmp("quit",command) == 0)) {
	  io_close(0);
	} else if (strcmp("rew",command) == 0) {
	  if (ptr != NULL) {
	    fseek(ptr,0,SEEK_SET);
	  }
	} else if (strcmp("show",command) == 0) {
	  unsigned int start = 0, end = 0;
	  int n = sscanf(myline,"%79s %o %o",command,&start,&end);
	  if (n == 3) {
	    if (start <= 077777 && end <= 077777 && start <= end) {
	      diss_range(start, end);
	    } else {
	      printf("\aUsage: show <start> [<end>] (octal, start <= end)\n");
	    }
	  } else if (n == 2 && start <= 077777) {
	    diss(start);
	  } else {
	    printf("\aUsage: show <start> [<end>]\n");
	  }
	} else if (strcmp("dump",command) == 0) {
	  unsigned int start = 0, end = 0;
	  int n = sscanf(myline,"%79s %o %o",command,&start,&end);
	  if (n == 3) {
	    if (start <= 077777 && end <= 077777 && start <= end) {
	      diss_range(start, end);
	    } else {
	      printf("\aUsage: dump <start> [<end>] (octal, start <= end)\n");
	    }
	  } else if (n == 2 && start <= 077777) {
	    diss_range(start, start);
	  } else {
	    printf("\aUsage: dump <start> [<end>]\n");
	  }
	} else if (strcmp("fshow",command) == 0) {
	  unsigned int start = 0, end = 0;
	  int n = sscanf(myline,"%79s %o %o",command,&start,&end);
	  if (n == 3) {
	    if (start <= 077777 && end <= 077777 && start <= end) {
	      fshow_range(start, end);
	    } else {
	      printf("\aUsage: fshow <start> [<end>] (octal, start <= end)\n");
	    }
	  } else if (n == 2 && start <= 077777) {
	    fshow_range(start, start);
	  } else {
	    printf("\aUsage: fshow <start> [<end>]\n");
	  }
	} else if (strcmp("tapes",command) == 0) {
	  print_tapes();
	} else if (strcmp("trace",command) == 0) {
	  char sub[32] = "", arg[32] = "";
	  int n = sscanf(myline,"%79s %31s %31s",command,sub,arg);
	  if (n >= 2 && strcmp(sub, "io") == 0) {
	    if (n == 3) {
	      if (strcmp(arg, "0") == 0) {
		trace_io = 0;
	      } else if (strcmp(arg, "1") == 0) {
		trace_io = 1;
	      } else {
		printf("\aUsage: trace io [0|1]\n");
		continue;
	      }
	    } else {
	      trace_io = !trace_io;
	    }
	    printf("trace io: %s\n", trace_io ? "on" : "off");
	  } else {
	    printf("Usage: trace io [0|1]\n");
	  }
	} else if (strcmp("last",command) == 0) {
	  unsigned int cnt = 16;
	  char arg[32] = "";
	  if (sscanf(myline,"%79s %31s",command,arg) == 2) {
	    unsigned int parsed = 0;
	    if (sscanf(arg, "%u", &parsed) != 1 || parsed == 0) {
	      printf("\aUsage: last [<n>]\n");
	      continue;
	    }
	    cnt = parsed;
	  }
	  print_last_trace(cnt);
	} else if (strcmp("wp",command) == 0) {
	  char arg[32] = "";
	  sscanf(myline,"%79s %31s",command,arg);
	  if (strlen(arg) == 0) {
	    int found = 0;
	    for (int i = 0; i <= 077777; i++) {
	      if (wp[i]) {
		printf("watchpoint at addr: %05o\n", i);
		found = 1;
	      }
	    }
	    if (!found) {
	      printf("No watchpoints set\n");
	    }
	  } else {
	    unsigned int addr = 0;
	    if (sscanf(arg, "%o", &addr) == 1 && addr <= 077777) {
	      if (wp[addr]) {
		printf("Watchpoint already set at addr: %05o\n", addr);
	      } else {
		wp[addr] = 1;
		wp_any++;
		printf("Watchpoint set at addr: %05o\n", addr);
	      }
	    } else {
	      printf("\aInvalid address: %s\n", arg);
	    }
	  }
	} else if (strcmp("cwp",command) == 0) {
	  char arg[32] = "";
	  sscanf(myline,"%79s %31s",command,arg);
	  if (strlen(arg) == 0 || strcmp(arg, "all") == 0) {
	    memset(wp, 0, sizeof(wp));
	    wp_any = 0;
	    printf("All watchpoints cleared\n");
	  } else {
	    unsigned int addr = 0;
	    if (sscanf(arg, "%o", &addr) == 1 && addr <= 077777) {
	      if (wp[addr]) {
		wp[addr] = 0;
		if (wp_any > 0) wp_any--;
	      }
	      printf("Watchpoint cleared at addr: %05o\n", addr);
	    } else {
	      printf("\aInvalid address: %s\n", arg);
	    }
	  }
	} else if (strcmp("mt",command) == 0) {
	  int unit = 0;
	  char fname[256] = "";
	  if (sscanf(myline,"%79s %d %255s",command,&unit,fname) == 3) {
	    cli_mount(unit, fname);
	  } else {
	    printf("Usage: mt <unit> <file>\n");
	  }
	} else if (strcmp("ut",command) == 0) {
	  int unit = 0;
	  if (sscanf(myline,"%79s %d",command,&unit) == 2) {
	    cli_unmount(unit);
	  } else {
	    printf("Usage: ut <unit>\n");
	  }
	} else {
	  printf("\aunknown command: %s\n",command);
	}
      } else if (isdigit(command[0])) {	// poke a value into memory
	unsigned int addr;
	unsigned long long val;
	if (sscanf(myline,"%o %llo",&addr,&val) == 2) {
	  writeaddr(addr,val,WORD_MASK);
	  diss(addr);		// disassemble the area written to
	}
      } else {
	printf("\aunknown command: %s\n",command);
      }
    }
  }
}

void help(void) {
  printf("\n");
  printf("state        -- show machine state\n");
  printf("mc           -- master clear registers/flags and reset PAK to 40000\n");
  printf("start        -- start machine (respects maxsteps)\n");
  printf("run [n]      -- start machine, optionally stopping after n instructions\n");
  printf("maxsteps [n] -- show or set instruction limit for start (0 = unlimited)\n");
  printf("step (st, s) -- step machine one instruction\n");
  printf("pak <addr>   -- set program counter to octal address <addr>\n");
  printf("al  <val>    -- set accumulator left half to octal value <val>\n");
  printf("ar  <val>    -- set accumulator right half to octal value <val>\n");
  printf("q   <val>    -- set q register to octal value <val>\n");
  printf("sreg <val>   -- set 10-bit S characteristic register to octal <val>\n");
  printf("neff [0|1]   -- set or toggle normalize exit flip-flop (NEFF)\n");
  printf("mj <n> [0|1] -- set or toggle manual jump switch, <n> = 1|2|3\n");
  printf("ms <n> [0|1] -- set or toggle manual stop switch, <n> = 1|2|3\n");
  printf("<addr> <val> -- set octal address <addr> to octal value <val>\n");
  printf("show <start> [end] -- disassemble at <start>, or dump octal range\n");
  printf("dump <start> [end] -- disassemble octal address range\n");
  printf("fshow <start> [end] -- display 1103AF packed float(s) in octal and decimal\n");
  printf("bp [addr]    -- toggle breakpoint at <addr>, or list breakpoints\n");
  printf("sb <addr>    -- set breakpoint at <addr> (idempotent)\n");
  printf("cb [addr|all] -- clear breakpoint at <addr>, or clear all\n");
  printf("rew          -- rewind the paper tape reader\n");
  printf("f1 [0|1]     -- set or toggle F1 switch: 0=00000 (default), 1=40001\n");
  printf("mt <unit> <file> -- mount a tape file on unit <unit> (1-10)\n");
  printf("ut <unit>        -- unmount a tape file from unit <unit> (1-10)\n");
  printf("tapes            -- list mounted tapes with block, flags, and R/W counts\n");
  printf("trace io [0|1]   -- set or toggle Uniservo I/O operation tracing\n");
  printf("last [n]         -- show last n executed instructions (max 64)\n");
  printf("wp [addr]        -- set write watchpoint at <addr>, or list watchpoints\n");
  printf("cwp [addr|all]   -- clear write watchpoint at <addr>, or clear all\n");
  printf("help         -- print help information\n");
  printf("exit (quit)  -- leave program (also Ctrl-D)\n");
}
  
// catch_int -- catch SIGINT
void catch_int(int sig_num) {
  printf("type Ctrl-D to exit\n");
}

// prog_int -- Program Interrupt
void prog_int(int sig_num) {
  prog_int_flag = 1;
}

// run the machine
void run(void) {
  run_steps(max_steps);
}

// run the machine for at most limit instructions (0 = unlimited)
void run_steps(unsigned long long limit) {
  unsigned long long steps = 0;
  while (run_flag) {
    cycle();
    steps++;
    if (limit > 0 && steps >= limit && run_flag) {
      printf("Step limit reached (%llu instructions)\n", steps);
      run_flag = 0;
      pstate();
    }
  }
}

// print machine state
void pstate(void) {
  unsigned int pak_tmp;
  int i, mounted = 0;

  // registers
  printf("%17s   q: %012llo\n","",q);
  printf(" al: %012llo  ar: %012llo\n",al,ar);
  printf("%17s   x: %012llo\n","",x);
  printf("%5s mcr: %02o uak: %05o vak: %05o\n","",mcr,uak,vak);
  printf("%13s pak: %05o sar: %05o   s: %04o\n","",pak,sar,s & S_MASK);
  printf("%3s f1: %05o  ms: %1d %1d %1d  mj: %1d %1d %1d  neff: %1d\n",
	 "",f1,ms[1],ms[2],ms[3],mj[1],mj[2],mj[3],neff);

  // mounted Uniservo tape units
  printf(" tapes:");
  for (i = 0; i < 10; i++) {
    if (tape_units[i].fp != NULL) {
      printf(" [%d:%s (blk %d%s)]", i + 1, tape_names[i],
             tape_units[i].block_num, tape_units[i].bot ? ",BOT" : "");
      mounted = 1;
    }
  }
  if (!mounted) {
    printf(" none");
  }
  printf("\n");

  // disassemble address space
  if (pak_flag) {	       // special program counter for debugger
    pak_tmp = pak_repeat;
  } else {		      // otherwise use machine program counter
    pak_tmp = pak;
    dec_pak(&pak_tmp);
  }
  diss(pak_tmp);
}

// disassemble and print a range of memory around addr
void diss(unsigned int addr) {
  int i;
  for (i = 0; i < 3; i++) {	// print 3 addresses before addr
    dec_pak(&addr);
  }
  printf("\naddr    value           op\n");
  for (i = 0; i < 8; i++) {	// print 8 addresses total
    paddr(addr);
    printf("\n");
    inc_pak(&addr);
  }
}

// disassemble and print an explicit octal range [start, end]
void diss_range(unsigned int start, unsigned int end) {
  unsigned int addr;
  printf("\naddr    value           op\n");
  for (addr = start; addr <= end; addr++) {
    paddr(addr);
    printf("\n");
  }
}

// display memory words decoded as 1103AF packed floating-point values
void fshow_range(unsigned int start, unsigned int end) {
  unsigned int addr;
  printf("\naddr   octal             float        note\n");
  for (addr = start; addr <= end; addr++) {
    unsigned long long w = readaddr(addr) & WORD_MASK;
    unsigned int op = (unsigned int)((w & OP_MASK) >> 30);
    unsigned int u = (unsigned int)((w & U_MASK) >> 15);
    unsigned int v = (unsigned int)(w & V_MASK);
    if (w == 0ULL) {
      printf("%05o  %02o %05o %05o    0\n", addr, op, u, v);
    } else if (w == WORD_MASK) {
      printf("%05o  %02o %05o %05o    -0\n", addr, op, u, v);
    } else {
      int neg = (w & BIT35) ? 1 : 0;
      unsigned long long mag = neg ? (w ^ WORD_MASK) : w;
      int exp = (int)((mag >> 27) & 0377ULL);
      unsigned long long mant = mag & MANT_MASK;
      if (mant == 0ULL) {
        printf("%05o  %02o %05o %05o    %-12s (zero-mant)\n",
               addr, op, u, v, neg ? "-0" : "0");
      } else {
        double val = ldexp((double)mant / (double)(1ULL << 27), exp - 128);
        if (neg) val = -val;
        if ((mant & (1ULL << 26)) == 0ULL) {
          printf("%05o  %02o %05o %05o    %-12.9g (unnorm)\n",
                 addr, op, u, v, val);
        } else {
          printf("%05o  %02o %05o %05o    %.9g\n", addr, op, u, v, val);
        }
      }
    }
  }
}
  

// print disassembly of an address
// flag current instruction with "->"
void paddr(unsigned int addr) {

  unsigned long long word;
  unsigned int opcode, u, v;
  unsigned int pak_test;

  word = readaddr(addr);
  opcode = (unsigned int) ((word & OP_MASK) >> 30);
  u = (unsigned int) ((word & U_MASK) >> 15);
  v = (unsigned int) (word & V_MASK);
  printf("%05o",addr);
  if (pak_flag) {		// use modified program counter
    pak_test = pak_repeat;
  } else {			// standard program counter
    pak_test = pak;
    dec_pak(&pak_test);
  }
  if (pak_test == addr) {	// print an arrow pointing to
    printf(" ->");		// current instruction
  } else {
    printf("   ");
  }
  printf("%02o %05o %05o  %-6s",opcode,u,v,opc[opcode]);
} 

// standard machine cycle
void cycle(void) {
  unsigned int exec_addr;
  if (pak_flag) {
    exec_addr = pak_repeat;
  } else {
    exec_addr = pak;
    dec_pak(&exec_addr);
  }
  last_exec_addr = exec_addr;
  trace_buf[trace_head].addr = exec_addr;
  trace_buf[trace_head].word = pcr;
  trace_buf[trace_head].op = mcr;
  trace_buf[trace_head].al = al;
  trace_buf[trace_head].ar = ar;
  trace_buf[trace_head].q = q;
  trace_head = (trace_head + 1) % TRACE_BUF_SIZE;
  if (trace_count < TRACE_BUF_SIZE) trace_count++;

  decode();		      // stage 1 -- decode current instruction
  if (repeat_flag) {	       // RPjnw (075) instruction is in effect
    repeat_cycle();
  } else {			// otherwise continue as normal
    nextop();			// stage 2 -- fetch next operation
  }
}

// print last count executed instructions from ring buffer (oldest -> newest)
void print_last_trace(unsigned int count) {
  if (trace_count == 0) {
    printf("No instructions executed yet\n");
    return;
  }
  if (count > trace_count) count = trace_count;
  printf("\naddr   value            op      al            ar            q\n");
  for (unsigned int i = 0; i < count; i++) {
    unsigned int idx = (trace_head + TRACE_BUF_SIZE - count + i) % TRACE_BUF_SIZE;
    TraceEntry *e = &trace_buf[idx];
    unsigned int op = (unsigned int)((e->word & OP_MASK) >> 30);
    unsigned int u = (unsigned int)((e->word & U_MASK) >> 15);
    unsigned int v = (unsigned int)(e->word & V_MASK);
    printf("%05o  %02o %05o %05o   %-6s  %012llo  %012llo  %012llo\n",
           e->addr, op, u, v, opc[op], e->al, e->ar, e->q);
  }
}

// print mounted Uniservo tape units with position, flags, and R/W counts
void print_tapes(void) {
  int found = 0;
  printf("\nunit  file                 blk   flags        reads  writes\n");
  for (int i = 0; i < MAX_TAPES; i++) {
    if (tape_units[i].fp != NULL) {
      Uniservo *u = &tape_units[i];
      char flags[32] = "";
      if (u->bot) strcat(flags, "BOT ");
      if (u->eot) strcat(flags, "EOT ");
      if (u->eof) strcat(flags, "EOF ");
      if (u->interlocked) strcat(flags, "INTLK");
      if (flags[0] == '\0') strcpy(flags, "-");
      printf("%-4d  %-20s %-5d %-12s %-6lu %-6lu\n",
             i + 1, tape_names[i], u->block_num, flags,
             tape_reads[i], tape_writes[i]);
      found = 1;
    }
  }
  if (!found) {
    printf("No tapes mounted\n");
  }
}

static unsigned int rpt_count = 0;

// repeated machine sub-cycle for executing RPjnw (075) instr
void repeat_cycle(void) {
  if (repeat_flag == 2) {
    repeat_flag = 1;
    return;
  }
  if (j_rpt >= 4 || rpt_count > 1) {
    if (j_rpt < 4) rpt_count--;
    switch (j_rpt & 3) {
    case 1:
      inc_uavak(&vak);
      break;
    case 2:
      inc_uavak(&uak);
      break;
    case 3:
      inc_uavak(&vak);
      inc_uavak(&uak);
      break;
    default:
      break;
    }
  } else {
    repeat_flag = 0;
    jump_flag = 0;
    pak = (unsigned int)(readaddr(f1) & V_MASK);
    nextop();
  }
}


// 2nd stage of machine cycle
void nextop(void) {
  pak_flag = 0; // clear alternate program counter

  // this ugly conditional provides for address modification for
  // the "split" instructions 031 thru 034
  if (vhigh_flag) {		// if PAK address modification needed
    sar = pak | (vak & VHIGH_MASK);
    vhigh_flag = 0;		// reset flag
  } else {
    sar = pak;			// standard address source
  }

  if (is_a(sar)) {
    printf("\aSCC-Fault: cannot execute instruction from A (%05o)\n", sar);
    fault_flag = 1;
    run_flag = 0;
    return;
  }
  if (prog_int_flag) {	     // take next instruction from f3 if intr.
    sar = f3;
    x = readaddr(sar);
    prog_int_flag = 0;
  } else {
    x = readaddr(sar);		// get instruction
    inc_pak(&pak);		// increment program address counter
  }
  pcr = x;
  split_pcr();			// load instruction

  if (bp[sar]) {		// is emulator breakpoint set here?
    printf("breakpoint at addr: %05o\n",sar);
    run_flag = 0;		// halt machine if breakpoint
  }
}


//   inc_pak -- increment program counter (Paprotny Section II.b)
//   drum (40000-77777) wraps 77777 -> 40000;
//   3-bank core (00000-27777, MCS-Section NORMAL) wraps 27777 -> 00000
void inc_uavak(unsigned int *addr) {
  unsigned int a = *addr & 077777;
  if (a < MAX_CORE) {
    *addr = (a + 1 >= MAX_CORE) ? 000000 : (a + 1);
  } else if (a >= 031000 && a <= 031777) {
    *addr = (a == 031777) ? 031000 : (a + 1);
  } else if (a >= 032000 && a <= 037777) {
    *addr = (a & 077000) | ((a + 1) & 00777);
  } else if (a >= 040000) {
    *addr = 040000 | ((a + 1) & 037777);
  } else {
    *addr = (a + 1) & 077777;
  }
}

void inc_pak(unsigned int *pak) {
  unsigned int a = *pak & 077777;
  if (a & 040000) {		// drum address
    *pak = 040000 | ((a + 1) & 037777);
  } else if (a >= 031000 && a <= 031777) { // Q register advances 31777 -> 32000 (SCC fault)
    *pak = a + 1;
  } else {
    unsigned int next = (a + 1) & 037777;
    *pak = (next >= MAX_CORE) ? 000000 : next;
  }
}

// decrement program counter
void dec_pak(unsigned int *pak) {
  if (*pak & 040000) {		// drum address
    *pak = (*pak & 040000) | ((*pak - 1) & 037777);
  } else {
    unsigned int prev = (*pak - 1) & 037777;
    *pak = (prev >= MAX_CORE) ? (MAX_CORE - 1) : prev;
  }
} 

// separate various parts of PCR
void split_pcr(void) {

  // standard instruction parts
  mcr = (pcr & OP_MASK) >> 30;	// opcode
  uak = (pcr & U_MASK) >> 15;	// address of U
  vak = (pcr & V_MASK);		// address of V

  // various parts of some instructions
  j = (uak & 070000) >> 12;	// j is bits u_14 .. u_12
  n = uak & 007777;		// n is bits u_11 ... u_0
  k = vak & 000177;             // k is usually v_6 .. v_0 
				// except in LTjkv (opcode 022)
}

// instruction decoding
void decode(void) {

  switch(mcr) {

  case 011:			// Transmit Positive, TPuv
  case 012:			// Transmit Absolute Magnitude, TMuv
  case 013:			// Transmit Negative, TNuv
    sar = uak;
    x = readaddr(sar);
    if (mcr == 012) {		// if transmit magnitude
      if (x & BIT35) {		// complement if negative
	x = x ^ WORD_MASK;
      }
    }
    if (mcr == 013) {		// if transmit negative
	x = x ^ WORD_MASK;
    }
    sar = vak;
    if (is_a(sar)) {		// if desination is accumulator
      cleara();
      dx();
      add();
    } else {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 014:			// Interpret, IP-- (U-1519 Sec. 2-82)
    x = 00ULL;
    if (repeat_flag) {
      unsigned int jn = ((j_rpt << 12) | (rpt_count & N_MASK)) & V_MASK;
      x = (unsigned long long)((~(jn - 1)) & V_MASK);
    } else {
      x = (unsigned long long) pak;
    }
    sar = f1;
    writeaddr(sar,x,V_MASK);
    pak = f2;			// jump to location f2
    repeat_flag = 0;
    jump_flag = 0;
    break;

  case 015:			// Transmit U Address, TUuv
  case 016:			// Transmit V Address, TVuv
    sar = uak;
    x = readaddr(sar);
    sar = vak;
    if (is_q(sar) || is_a(sar)) { // check for illegal Q/A assignment
      printf("\aTUuv/TVuv: invalid address: %05o\n",sar);
      fault_flag = 1;
      run_flag = 0;
    } else {
      if (mcr == 015) {
	writeaddr(sar,x,U_MASK);
      } else {
	writeaddr(sar,x,V_MASK);
      }
    }
    break;

  case 017:			// External Function, EF-v
    sar = vak;
    x = readaddr(sar);
    iob = x;
    if (!ef_select()) {
      fault_flag = 1;
      run_flag = 0;
    }
    break;

  case 021:			// Replace Add, RAuv
    sar = uak;
    x = readaddr(sar);
    cleara();
    dx();
    add();
    sar = vak;
    x = readaddr(sar);
    dx();
    add();
    x = ar;
    sar = uak;
    if (!is_a(sar)) {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 022:			// Left Transmit, LTjkv
    k = uak & 000177;		// exception to k notation
    shifta(k);
    if ((j & 1) == 0) {
      x = al;
    } else {
      x = ar;
    }
    sar = vak;
    if (is_a(sar)) {
      cleara();
      dx();
      add();
    } else {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 023:			// Replace Subtract, RSuv
    sar = uak;
    x = readaddr(sar);
    cleara();
    dx();
    add();
    sar = vak;
    x = readaddr(sar);
    dx();
    sub();
    x = ar;
    sar = uak;
    if (!is_a(sar)) {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 027:			// Controlled Complement, CCuv
    sar = uak;
    x = readaddr(sar);
    ar = 00ULL;
    x = x ^ WORD_MASK;
    ar = ar ^ (x ^ WORD_MASK);
    sar = vak;
    x = readaddr(sar);
    x = x ^ WORD_MASK;
    ar = ar ^ (x ^ WORD_MASK);
    x = ar;
    sar = uak;
    if (!is_a(sar)) {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 031:			// Split Positive Entry, SPuk
  case 032:			// Split Add, SAuk
  case 033:			// Split Negative Entry, SNuk
  case 034:			// Split Subtract, SSuk
    sar = uak;
    x = readaddr(uak);
    if ((mcr == 031) || (mcr == 033)) {  // if we have SPuk or SNuk
      cleara();			// clear accumulator
    }
    sx();			// zero-extend X
    if ((mcr == 031) || (mcr == 032)) { // if we hve SAuk or SSuk
      add();
    } else {
      sub();
    }
    shifta(k);			// perform shifting of accumulator
    if (vak & VHIGH_MASK) {
      vhigh_flag = 1;	      // flag need to modify next instr. addr.
    }
    break;

  case 035:			// Add and Transmit, ATuv
  case 036:			// Subtract and Transmit, STuv
    sar = uak;
    x = readaddr(sar);

    dx();			// sign extend

    if (mcr == 035) {		// Add
      add();
    } else {			// Subtract
      sub();
    }

    x = ar;
    sar = vak;
    if (!is_a(sar)) {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 037:			// Return Jump, RJuv (U-1519 Sec. 2-83)
    if (is_q(uak) || is_a(uak)) {
      printf("\aRJuv: invalid u address: %05o\n",uak);
      fault_flag = 1;
      run_flag = 0;
    } else {
      x = 00ULL;
      if (repeat_flag) {
        unsigned int jn = ((j_rpt << 12) | (rpt_count & N_MASK)) & V_MASK;
        x = (unsigned long long)((~(jn - 2)) & V_MASK);
      } else {
        x = (unsigned long long) pak;
      }
      pak = vak;
      sar = uak;
      writeaddr(sar,x,V_MASK);
      repeat_flag = 0;
      jump_flag = 0;
    }
    break;

  case 041:			// Index Jump, IJuv
    x = 00ULL;
    sar = uak;
    if (!is_a(sar)) {
      x = readaddr(sar);
      cleara();
    }
    dx();
    add();
    x = 01ULL;
    dx();
    sub();
    x = ar;
    if (!(al & BIT35)) {	// if accumulator bit 71 is 0
      pak = vak;		// set program counter to v
      repeat_flag = 0;
      jump_flag = 0;
      sar = uak;
      if (!is_a(sar)) {		// store if u is not accumulator
	writeaddr(sar,x,WORD_MASK);
      }
    }
    break;

  case 042:			// Threshhold Jump, TJuv
    sar = uak;
    x = readaddr(sar);
    dx();
    sub();
    if (al & BIT35) {		// if accumulator bit 71 is 1
      if (repeat_flag) {
	q = (((j_rpt << 12) | (rpt_count & N_MASK)) - 1) & 077777;
	repeat_flag = 0;	// terminate repeat
	jump_flag = 0;
      }
      pak = vak;		// set program counter to v
    }
    add();			// restore accumulator
    break;

  case 043:			// Equality Jump, EJuv
    sar = uak;
    x = readaddr(sar);
    dx();
    sub();
    atl = 00ULL;		// subtract 1 from accumulator
    atr = 01ULL;
    sub();

    if (a71borrow_flag) {	// jump if end-around borrow from A71
      if (repeat_flag) {	// if RPjnw (075) in effect
	q = (((j_rpt << 12) | (rpt_count & N_MASK)) - 1) & 077777;
	repeat_flag = 0;	// terminate repeat
	jump_flag = 0;
      }
      pak = vak;		// jump to V
    }

    // now restore accumulator
    dx();
    add();
    x = 01ULL;
    dx();
    add();
    break;

  case 044:			// Q-Jump, QJuv
    if (q & BIT35) {
      pak = uak;
    } else {
      pak = vak;
    }
    repeat_flag = 0;
    jump_flag = 0;
    shiftq1();
    break;

  case 045:			// Manually Selective Jump, MJjv (1103A ignores i_29: j & 3)
    {
      unsigned int j_eff = j & 3;
      if ((j_eff == 0) || (mj[j_eff])) {
        pak = vak;
        repeat_flag = 0;
        jump_flag = 0;
      }
    }
    break;

  case 046:			// Sign Jump, SJuv
    if (al & BIT35) {
      pak = uak;
    } else {
      pak = vak;
    }
    repeat_flag = 0;
    jump_flag = 0;
    break;

  case 047:			// Zero Jump, ZJuv
    atl = 00ULL;
    atr = 01ULL;
    sub();
    if (a71borrow_flag) {
      pak = vak;
    } else {
      pak = uak;
    }
    repeat_flag = 0;
    jump_flag = 0;
    x = 01ULL;
    dx();
    add();
    break;

  case 051:			// Q-Controlled Transmit, QTuv
  case 052:			// Q-Controlled Add, QAuv
    sar = uak;
    x = readaddr(sar);
    if (mcr == 051) {
      cleara();
    }
    x = q & x;
    sx();
    add();
    if (mcr == 052) {
      x = ar;
    }
    sar = vak;
    if (!is_a(sar)) {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 053:			// Q-Controlled Substitute, QSuv
    sar = uak;
    x = readaddr(sar);
    cleara();
    x = x & q;
    sx();
    add();
    q = q ^ WORD_MASK;
    sar = vak;
    x = readaddr(sar);
    x = x & q;
    sx();
    add();
    q = q ^ WORD_MASK;
    x = ar;
    if (!is_a(sar)) {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 054:			// Left Shift in A, LAuk
    x = 00ULL;
    sar = uak;
    if (!is_a(sar)) {
      x = readaddr(sar);
      cleara();
    }
    dx();
    add();
    shifta(k);
    x = ar;
    sar = (vak & VHIGH_MASK) | uak;
    if (!is_a(sar)) {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 055:			// Left shift in Q, LQuk
    sar = uak;
    x = readaddr(sar);
    q = x;
    shiftq(k);
    x = q;
    sar = (vak & VHIGH_MASK) | uak;
    if (!is_a(sar)) {		// if U is not A
      writeaddr(sar,x,WORD_MASK);
    } else {		 // if U is A, put double-extended result in A
      cleara();
      dx();
      add();
    }
    break;
   
  case 056:			// Manually Selective Stop, MSjv (1103A ignores i_29: j & 3)
    {
      unsigned int j_eff = j & 3;
      if ((j_eff == 0) || (ms[j_eff])) {
        printf("\aMSjv: manually selective stop j = %d\n", j_eff);
        run_flag = 0;
      }
      pak = vak;
      repeat_flag = 0;
      jump_flag = 0;
    }
    break;

  case 057:			// Program Stop, PS--
    run_flag = 0;
    repeat_flag = 0;
    jump_flag = 0;
    printf("\aPS--: program stop\n");
    break;

  case 061:			// Print, PR-v
    sar = vak;
    x = readaddr(sar);
    twr = (unsigned char) (x & 077ULL);
    //printf("twr: %03o\n",twr);
    if (twr == 047) {		// shift type bars up
      twshft_flag = 1;
    } else if (twr == 057) {	// shift type bars down
      twshft_flag = 0;
    } else {			// output character
      if (tc[twshft_flag][twr] != '\0') {
	fputc(tc[twshft_flag][twr],tw);
	putchar(tc[twshft_flag][twr]);
      } else {
	printf("\aPrint-Fault: unknown typewriter code: %02o (\"A\"-Fault)\n",
	       twr);
	fault_flag = 1;
	run_flag = 0;
      }
    }
    break;

  case 063:			// Punch, PUjv
    sar = vak;
    x = readaddr(sar);
    hpr = (unsigned char) (x & 077ULL);
    if (j & 01) {		// turn on bit 7 on tape if j = 1
      hpr = hpr | '\100';
    }
    fputc(hpr,ptp);
    break;

  case 071:			// Multiply, MPuv
    sar = uak;
    x = readaddr(sar);
    cleara();
    q = x;
    sar = vak;
    x = readaddr(sar);
    mul();
    break;

  case 072:			// Multiply Add, MAuv
    sar = uak;
    x = readaddr(sar);
    q = x;
    shifta(36);
    if (((ar >> 35) & 1ULL) != ((ar >> 34) & 1ULL)) {
      printf("\aMAuv: overflow fault (\"A\"-Fault)\n");
      fault_flag = 1;
      run_flag = 0;
      break;
    }
    sar = vak;
    x = readaddr(sar);
    mul();
    break;

  case 073:			// Divide, DVuv
    sar = uak;
    x = readaddr(sar);
    q = 00ULL;
    atlas_div();
    x = q;
    sar = vak;
    if (is_a(sar)) {
      cleara();
      dx();
      add();
    } else {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 074:			// Scale Factor, SFuv
    x = 00ULL;
    sar = uak;
    if (!is_a(sar)) {
      x = readaddr(sar);
      cleara();
    }
    dx();
    add();
    shifta(36);
    sar = 36; // rightmost 7 bits of SAR is shift counter SK in this case
    while ( ((ar & BIT35) >> 35) == ((ar & BIT34) >> 34)) {
      if (sar == 0) {
	shifta1();
	sar = 71;
	// cycle;
      } else if (sar == 38) {
	shifta1();
	sar = sar - 1;
	break;
      } else {
	shifta1();
	sar = sar - 1;
      }
    }

    x = 00ULL;
    x = sar;
    sar = vak;
    if (is_q(sar) || is_a(sar)) {
      printf("\aSFuv: error: invalid address v: %05o\n",vak);
      fault_flag = 1;
      run_flag = 0;
    } else {
      writeaddr(sar,x,V_MASK);
    }
    break;

  case 075:			// Repeat, RPjnw
    pak_repeat = pak;		// instruction being repeated
    pak_flag = 1;
    jump_flag = 1;
    w = vak;
    sar = f1;
    writeaddr(sar, (unsigned long long)w, V_MASK);
    j_rpt = j;
    rpt_count = n;
    if (rpt_count == 0 && j_rpt < 4) {
      repeat_flag = 0;
      jump_flag = 0;
      pak = w;
    } else {
      sar = pak;
      x = readaddr(sar);
      pcr = x;
      split_pcr();
      repeat_flag = 2;
    }
    break;

  case 076:			// External Read, ERjv
    sar = vak;
    if (!ext_read(j)) {
      fault_flag = 1;
      run_flag = 0;
      break;
    }
    x = 00ULL;
    if (j) {			// j = 1, select iob
      x = iob;
      iob = 00ULL;
    } else {			// j = 0, select ioa
      x = (unsigned long long) ioa;
      ioa = '\0';
    }
    if (is_a(sar)) {
      cleara();
      dx();
      add();
    } else {
      writeaddr(sar,x,WORD_MASK);
    }
    break;

  case 077:			// External Write, EWjv
    sar = vak;
    x = readaddr(sar);
    if (j) {
      iob = x;
    } else {
      ioa = (unsigned char) x;
    }
    if (!ext_write(j)) {
      fault_flag = 1;
      run_flag = 0;
    }
    break;

  case 001: case 002: case 003: case 004: case 005:
  case 064: case 065: case 066: case 067:
    fpu_exec(mcr);
    break;

  default:
    printf("\aMCT-Fault: unknown opcode: %02o (\"B\"-Fault)\n",mcr);
    fault_flag = 1;
    run_flag = 0;
  }
}

// divide (36 stage non-restoring with final restore if necessary)
void atlas_div(void) {
  int i;
  int dividend_sign, divisor_sign;

  divisor_sign = (x >> 35) & 01ULL;
  shifta(36);
  for (i = 0; i < 36; i++) {
    shifta1();
    dx();
    dividend_sign = (al >> i) & 01ULL;
    if ((!dividend_sign && !divisor_sign) || // dividend & divisor have
	(dividend_sign && divisor_sign)) {   // the same sign
      q = q | 01ULL;
      sub();
    } else {		    // dividend & divisor have different signs
      add();
    }
    shiftq1();
  }

  // final restore -- check and correct for negative remainder
  if (al & BIT35) {
    //printf("negative remainder\n");
    dx();
    if (divisor_sign) {
      //printf("negative divisor\n");
      sub();
      q = q + 01ULL;
    } else {
      //printf("positive divisor\n");
      add();
      q = q - 01ULL;
    }
  }
}

// multiply
void mul(void) {
  int i;
  int mult_flag;
  mult_flag = 0;
  // procedure modification if Q negative and X positive or
  // both Q and X negative
  if ( ((q & BIT35) && (!(x & BIT35)) )
      || ((q & BIT35) && (x & BIT35))) { 
    mult_flag = 1; 
    dx();
    sub();
  }
  for (i = 0; i < 36; i++) {
    shifta1();
    if (q & BIT35) {
      dx();
      add();
    }
    shiftq1();
  }
  // cleanup procedure
  if (mult_flag) {
    dx();
    add();
  }
}

// clear accumulator
void cleara(void) {
  ar = 00ULL;
  al = 00ULL;
}

// double length extension of X (with sign extension)
void dx(void) {
  atr = x;
  if (atr & BIT35) { // sign extend
    atl = WORD_MASK;
  } else {
    atl = 00ULL;
  }
}

// split double length extension of X (no sign extension)
void sx(void) {
  atr = x;
  atl = 00ULL;
}

// circular shift A left by count bits
void shifta(unsigned int count) {
  unsigned int i;
  for (i = 0; i < count; i++) {
    shifta1();
  }
}
  
// circular shift A left by 1 bit
void shifta1(void) {
  ar = (ar << 1) | ((al & BIT35) >> 35);
  al = (al << 1) | ((ar & BIT36) >> 36);
  ar = ar & WORD_MASK;
  al = al & WORD_MASK;
}

// circular shift Q left by count bits
void shiftq(unsigned int count) {
  unsigned int i;
  for (i = 0; i < count; i++) {
    shiftq1();
  }
}

// circular shift Q left by 1 bit
void shiftq1(void) {
  q = (q << 1) | ((q & BIT35) >> 35);
  q = q & WORD_MASK;
}

// add
void add(void) {
  atr = atr ^ WORD_MASK;	// form 1's complement
  atl = atl ^ WORD_MASK;
  sub();			// do arithmetic
 }

// subtract (the fundamental machine operation)
void sub(void) {
  a71borrow_flag = 0;
  //al = al | ((ar & 01ULL) << 36); // grab bit for wraparound borrow

  // 1st stage of sub() (do accumulator right half)
  ar = ar - atr;
  if (ar & BIT63) {		// 1st stage borrow
    /// propagate 1st stage borrow to 2nd stage
    al = al - 01ULL;
    ar = ar & WORD_MASK;	// reset ar
  } else if (ar & BIT36) {	// 1st stage carry
    al = al + 01ULL;		// propagate carry to 2nd stage
  } else {
    ;
  }

  // 2nd stage of sub() (do accumulator left half)
  al = al - atl;
  if (al & BIT63) {		// borrow in 2nd stage
    ar = ar - 01ULL;   // propagate 2nd stage borrow back to 1st stage
    a71borrow_flag = 1;
    if (ar & BIT63) {		// another 1st stage borrow
      al = al - 01ULL;		// propagate borrow to 2nd stage
      ar = ar & WORD_MASK;	// reset ar
    }
  } else if (al & BIT36) {	// propagate carry to 1st stage
    ar = ar + 01ULL;
    // propagate carry from 1st to 2nd here??
  } else {
    ;
  }
  ar = ar & WORD_MASK;
  al = al & WORD_MASK;
}

// halt - catch interrupt, set run_flag to halt machine
void halt(int sig_num) {
  run_flag = 0;
}

// test if address is A (accumulator)
int is_a(unsigned int addr) {
  if ((addr >= 032000) && (addr <= 037777)) {
    return 1;
  } else {
    return 0;
  }
}

// test if address is Q
int is_q(unsigned int addr) {
  if ((addr >= 031000) && (addr <= 031777)) {
    return 1;
  } else {
    return 0;
  }
}

// readaddr - read a memory address
unsigned long long readaddr(unsigned int addr) {
  if (addr <= 027777) {		// core
    return mcs[addr];
  } else if (is_q(addr)) {	// Q
    return q;
  } else if (is_a(addr)) {	// A accumulator
    return ar;
  } else if ((addr >= 030000) && (addr <= 037777)) {	// dummy/null address
    return 0ULL;
  } else if ((addr >= 040000) && (addr <= 077777)) { // drum
    return md[addr-040000];
  } else {
    printf("\areadaddr: invalid read address: %05o\n",addr);
    fault_flag = 1;
    run_flag = 0;
    return 0;
  }
}

// writeaddr - write masked bits to an address
void writeaddr(unsigned int addr, unsigned long long val,
	       unsigned long long bitflag) {
  unsigned long long flaginv;
  flaginv = bitflag ^ WORD_MASK;
  if (addr <= 027777) {		// core
    mcs[addr] = (mcs[addr] & flaginv) | (val & bitflag);
  } else if (is_q(addr)) {	// Q
    q = (q & flaginv) | (val & bitflag);
  } else if (is_a(addr)) {	// A accumulator
    ar = (ar & flaginv) | (val & bitflag);
  } else if ((addr >= 030000) && (addr <= 037777)) {	// dummy/null sink address
    return;
  } else if ((addr >= 040000) && (addr <= 077777)) { // drum
    md[addr-040000] = (md[addr-040000] & flaginv) | (val & bitflag);
  } else {
    printf("\awriteaddr: invalid write address: %05o\n",addr);
    fault_flag = 1;
    run_flag = 0;
    return;
  }
  if (wp_any && run_flag && addr <= 077777 && wp[addr]) {
    printf("watchpoint write at addr: %05o (val=%012llo, from pak=%05o)\n",
           addr, val & bitflag, last_exec_addr);
    run_flag = 0;
  }
} 

// disconnect I/O and store drum to disk
void io_close(int sig_num) {
  int i;
  FILE *fid;

  for (i = 0; i < MAX_TAPES; i++) {
    if (tape_units[i].fp != NULL) {
      fclose(tape_units[i].fp);
      tape_units[i].fp = NULL;
    }
  }

  if (ptr != NULL) {
    printf("disconnecting paper tape reader... ");
    fclose(ptr);
  }
  printf("done\n");

  printf("disconnecting paper tape punch... ");
  fclose(ptp);
  printf("done\n");  

  printf("disconnecting typewriter... ");
  fclose(tw);
  printf("done\n");  

  if (no_save_drum) {
    printf("skipping drum save (-n)\n");
  } else {
    printf("storing drum... ");
    fid = fopen("md","w");
    fwrite(md,sizeof(md[0]),MAX_DRUM,fid);
    fclose(fid);
    printf("done\n");
  }
  exit(sig_num);
}

// load drum memory image from disk and connect I/O
void io_open(void) {
  FILE *fid;

  printf("loading drum... ");
  fid = fopen("md","r");
  if (fid != NULL) {
    if (fread(md,sizeof(md[0]),MAX_DRUM,fid) != MAX_DRUM) { /* partial read */ }
    fclose(fid);
    printf("done\n");
  } else {
    printf("none found\n");
  }

  printf("connecting typewriter... ");
  tw = fopen("tw","w");
  printf("done\n");

  printf("connecting paper tape punch... ");
  ptp = fopen("ptp","w");
  printf("done\n");

  printf("connecting paper tape reader... ");
  ptr = fopen("ptr","r");
  if (ptr != NULL) {
    printf("done\n");
  } else {
    printf("none found\n");
  }
}
    
// This is straight out of the GNU Readline Library manual
/* Read a string, and return a pointer to it.
   Returns NULL on EOF. */
char *
rl_gets (char * p)
{
  /* If the buffer has already been allocated,
     return the memory to the free pool. */
  if (line_read)
    {
      free (line_read);
      line_read = (char *)NULL;
    }

  /* Get a line from the user. */
  line_read = readline (p);

  /* If the line has any text in it,
     save it on the history. */
  if (line_read && *line_read)
    add_history (line_read);
  return (line_read);
}
