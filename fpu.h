#ifndef FPU_H
#define FPU_H

#define S_MASK    01777
#define MANT_MASK 0777777777ULL

extern unsigned int s;
extern int neff;

void fpu_exec(unsigned int op);

#endif
