CC ?= cc
CFLAGS = -Wall -O2
LDFLAGS = -lreadline

OBJS = atlas.o tape.o
TOOLS = as2md c2t t2p u1103asm
MANPAGES = atlas.1 c2t.1 t2p.1 u1103asm.1
DOCS = $(patsubst %.1,docs/%.pdf,$(MANPAGES))

.PHONY: all clean test docs

all: atlas $(TOOLS)

atlas: $(OBJS)
	$(CC) $(CFLAGS) $(OBJS) $(LDFLAGS) -o atlas

atlas.o: atlas.c atlas.h io.h tape.h
tape.o: tape.c tape.h atlas.h io.h

as2md: as2md.c
	$(CC) $(CFLAGS) as2md.c -o as2md

c2t: c2t.c
	$(CC) $(CFLAGS) c2t.c -o c2t

t2p: t2p.c
	$(CC) $(CFLAGS) t2p.c -o t2p

u1103asm: u1103asm.c
	$(CC) $(CFLAGS) u1103asm.c -o u1103asm

docs: $(DOCS)

docs/%.pdf: %.1
	mkdir -p docs
	@if command -v mandoc >/dev/null 2>&1 && mandoc -Tpdf $< > $@ 2>/dev/null && [ -s $@ ]; then \
		echo "Built $@ via mandoc -Tpdf"; \
	elif command -v groff >/dev/null 2>&1 && groff -man -Tpdf $< > $@ 2>/dev/null && [ -s $@ ]; then \
		echo "Built $@ via groff -Tpdf"; \
	elif command -v groff >/dev/null 2>&1 && command -v ps2pdf >/dev/null 2>&1; then \
		groff -man -Tps $< | ps2pdf - $@; \
	else \
		rm -f $@; \
		echo "Error: install mandoc or groff to build $@" >&2; \
		exit 1; \
	fi

test: all
	./as2md cpu_diag.txt
	printf "bp 01572\nbp 01606\npak 46000\nstart\nquit\n" | ./atlas | grep -q "breakpoint at addr: 01572"
	rm -f uniservo_test.tap
	./as2md uniservo_test.txt
	printf "mt 1 uniservo_test\npak 40000\nstart\nquit\n" | ./atlas | grep -Eq "ok.?MSjv"
	rm -f uniservo_test.tap
	rm -f multiblock.tap
	./as2md multiblock_test.txt
	printf "mt 1 multiblock\npak 40000\nstart\nquit\n" | ./atlas | grep -Eq "ok.?MSjv"
	rm -f multiblock.tap
	rm -f tapemark.tap
	python3 -c 'import struct; f=open("tapemark.tap","wb"); f.write(struct.pack("<HHBB",720,0,0xa0,0)+b"\x09"*720); f.write(struct.pack("<HHBB",0,720,0x40,0)); f.write(struct.pack("<HHBB",720,0,0xa0,0)+b"\x12"*720); f.close()'
	./as2md tapemark_test.txt
	printf "mt 1 tapemark\npak 40000\nstart\nquit\n" | ./atlas | grep -Eq "ok.?MSjv"
	rm -f tapemark.tap
	rm -f ptr ptp md
	./as2md papertape_diag.txt
	printf "pak 40000\nstart\nquit\n" | ./atlas | grep -q "P T TEST"
	cp ptp ptr
	printf "pak 40000\nbp 00000\nstart\nbp 00000\npak 00100\nstart\nquit\n" | ./atlas | grep -Eq "OK.*MSjv"
	rm -f ptr ptp md
	cp examples/uasm/twtest.uasm twtest_test.uasm
	./c2t twtest_test.uasm
	./t2p twtest_test.aws
	test -s twtest_test.prn
	./u1103asm twtest_test.uasm -d md
	printf "pak 60000\nstart\nquit\n" | ./atlas >/dev/null && grep -q "Welcome to the UNIVAC 1103A." tw
	rm -f twtest_test.uasm twtest_test.aws twtest_test.prn twtest_test.lst md tw
	rm -f md
	for f in examples/uasm/*.uasm; do \
		base=$$(basename "$$f" .uasm); \
		cp "$$f" "$$base.uasm"; \
		./u1103asm "$$base.uasm" -d md || exit 1; \
		rm -f "$$base.uasm" "$$base.lst"; \
	done
	printf "pak 60000\nstart\nquit\n" | ./atlas >/dev/null && grep -q "Welcome to the UNIVAC 1103A." tw
	rm -f md tw
	@echo "All CPU, Paper Tape, Uniservo, and Toolchain regression tests passed!"

clean:
	rm -f $(OBJS) atlas $(TOOLS) md tw ptr ptp uniservo_test.tap multiblock.tap tapemark.tap
