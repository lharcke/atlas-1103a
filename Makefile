CC ?= cc
CFLAGS = -Wall -O2
LDFLAGS = -lreadline -lm

OBJS = atlas.o tape.o fpu.o
TOOLS = as2md c2t t2p tap2hsp u1103asm stpaulasm uni2tap
MANPAGES = atlas.1 c2t.1 t2p.1 tap2hsp.1 u1103asm.1 use2uasm.1 stpaulasm.1 uni2tap.1
DOCS = $(patsubst %.1,docs/%.pdf,$(MANPAGES))

.PHONY: all clean test test-stpaulasm test-slap test-odump test-psl test-dupe test-sl test-readback test-cpu-section4 test-use2uasm test-unicode-th test-unicode-monitor test-unicode-loader test-unicode-systape test-unicode-sentinels test-unicode-merge test-unicode-printtext test-unicode-conv test-unicode-linenum test-unicode-transsubs test-unicode-transsetup test-unicode-transerrors test-unicode-service44600 test-unicode-dim1 test-unicode-dim2 test-unicode-compute test-unicode-read test-unicode-type test-unicode-list test-unicode-printstr test-unicode-if test-unicode-vary test-unicode-ctrl test-unicode-eq test-unicode-pseudoop test-unicode-pass1 test-unicode-pass2 test-unicode-pass34 test-unicode-mathlib test-unicode-matinv test-unicode-fixsub test-unicode-simplex test-unicode-pass5 test-unicode-monolithic test-unicode-librarian test-u1519-ch1 test-u1519-ch2 test-u1519-ch3 test-atlas-cli unicode-sys docs

all: atlas $(TOOLS)

atlas: $(OBJS)
	$(CC) $(CFLAGS) $(OBJS) $(LDFLAGS) -o atlas

atlas.o: atlas.c atlas.h io.h tape.h
tape.o: tape.c tape.h atlas.h io.h
fpu.o: fpu.c fpu.h atlas.h

as2md: as2md.c
	$(CC) $(CFLAGS) as2md.c -o as2md

c2t: c2t.c
	$(CC) $(CFLAGS) c2t.c -o c2t

t2p: t2p.c
	$(CC) $(CFLAGS) t2p.c -o t2p

tap2hsp: tap2hsp.c
	$(CC) $(CFLAGS) tap2hsp.c -o tap2hsp

u1103asm: u1103asm.c
	$(CC) $(CFLAGS) u1103asm.c -lm -o u1103asm

stpaulasm: stpaulasm.c
	$(CC) $(CFLAGS) stpaulasm.c -lm -o stpaulasm

uni2tap: uni2tap.c
	$(CC) $(CFLAGS) uni2tap.c -o uni2tap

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

test-stpaulasm: all
	@rm -f md tw sp_all.lst sp_pt.tap sp_pt_run.use sp_pt_run.lst
	@for f in examples/use/*.use; do case "$$f" in *compute_str*|*eq_gen2*|*init_sec1*) dflag="";; *) dflag="-D IA=77300";; esac; \
		./stpaulasm "$$f" $$dflag -o sp_all.lst > sp_err.txt 2>&1 || exit 1; \
		! grep -E "Error|Warning" sp_err.txt || { cat sp_err.txt; exit 1; }; \
	done
	./stpaulasm examples/use/print_text_1103a.use -b 421 --drum-load 40421 -d md -t sp_pt.tap -o sp_all.lst
	test -s sp_pt.tap
	printf "RE ST40600\nIA ST\n0   RP    30116       ST2\n1   TP    40421       00421\n2   TP    ST5         00424\n3   RJ    00423       00421\n4   MS    0           ST\n5   40    ST6         4\n6   71    30462       65147\n7   30    01665       10167\n10  50    34265       12730\n11  22    77777       77777\nCA ST12\nEND.\n" > sp_pt_run.use
	./stpaulasm sp_pt_run.use -b 40600 -d md -o sp_pt_run.lst
	printf "00000 450000000000\npak 40600\nstart\nquit\n" | ./atlas >/dev/null
	grep -q "WELCOME TO UNICODE." tw
	printf "RE BC10\nRE ZA40\nRE TQ100\nRE RS50000\nSTART BC\nIA BC\nTP TQ10 A42\nIPMP ZA ZA5\nCA BC2\nIA TQ5\nDE 3.14159 5 F\nDE 1.0 10 0\nCA TQ7\nEND.\n" > sp_reco.use
	./stpaulasm sp_reco.use -o sp_reco.lst
	grep -q "00010  11 00110 32042" sp_reco.lst
	grep -q "00011  14 71040 00045" sp_reco.lst
	grep -q "00105  22 34626 27400" sp_reco.lst
	grep -q "00106  11 24027 62000" sp_reco.lst
	@rm -f md tw sp_all.lst sp_pt.tap sp_pt_run.use sp_pt_run.lst sp_err.txt sp_reco.use sp_reco.lst
	@echo "Native St. Paul Regional Assembler (stpaulasm, 13 UNICODE modules + live execution) test passed!"

test-slap: all
	@rm -f md tw slap_roundtrip_test.uasm slap_roundtrip_test.aws slap_roundtrip_test.out slap_in.tap slap_lst.tap slap_lst.prn slap_oct.tap
	cp examples/sys/md .
	printf "      SETL  2000B)      2000B)\nSTART TP    DATA        DATB\n      RA    DATB        DATD\n      MJ                DONE\nDATA  B     000000000012\nDATB  B     000000000000\nDATD  B     000000000005\nDONE  EQLS  40034B)\n      END         START\n" > slap_roundtrip_test.uasm
	./c2t slap_roundtrip_test.uasm
	cp slap_roundtrip_test.aws slap_in.tap
	printf "mt 1 slap_in\nmt 2 slap_lst\nmt 3 slap_oct\nar 000000000003\nq 000000010002\npak 50000\nstart\nquit\n" | ./atlas | grep -q "MSjv: manually selective stop"
	./t2p slap_lst.tap
	! grep -q "   DEF" slap_lst.prn || { cat slap_lst.prn; exit 1; }
	grep -q "02001    21 02004 02005" slap_lst.prn
	test -s slap_oct.tap
	printf "mt 1 slap_lst\nq 000000000001\nbp 40034\nbp 01120\npak 43220\nstart\nshow 02000\nquit\n" | ./atlas | tee slap_roundtrip_test.out | grep -q "breakpoint at addr: 40034"
	grep -q "02000   11 02003 02004" slap_roundtrip_test.out
	@rm -f md tw slap_roundtrip_test.uasm slap_roundtrip_test.aws slap_roundtrip_test.out slap_in.tap slap_lst.tap slap_lst.prn slap_oct.tap
	@echo "1957 SLAP assembly -> read_slap loader round-trip test passed!"

test-odump: all
	@rm -f md tw odump_out.tap odump_out.prn
	cp examples/sys/md .
	printf "mt 2 odump_out\nbp 40034\npak 40010\nstart\nar 000000000002\nq 000000000057\nstart\nquit\n" | ./atlas | grep -q "breakpoint at addr: 40034"
	./t2p odump_out.tap
	grep -q "ACCUMULATOR" odump_out.prn
	grep -q "0000  450000017373" odump_out.prn
	@rm -f md tw odump_out.tap odump_out.prn
	@echo "1957 ODUMP octal dump regression test passed!"

test-psl: all
	@rm -f md tw lib_boot.tap psl_out.tap md_fresh ops_fresh.uasm ops_fresh.lst
	cp examples/sys/md .
	cp examples/sys/lib.aws lib_boot.tap
	printf "mt 1 lib_boot\nq 000000000001\npak 40000\nstart\nq 000000000002\nmt 2 psl_out\npak 40017\nstart\nquit\n" | ./atlas | grep -q "MSjv: manually selective stop"
	test -s psl_out.tap
	cp examples/uasm/ops.uasm ops_fresh.uasm
	./u1103asm ops_fresh.uasm -d md_fresh >/dev/null
	cp md_fresh md
	printf "mt 1 psl_out\nq 000000000001\npak 40000\nstart\nquit\n" | ./atlas | grep -q "MSjv: manually selective stop"
	@rm -f md tw lib_boot.tap psl_out.tap md_fresh ops_fresh.uasm ops_fresh.lst
	@echo "1957 PSL system library boot -> build -> round-trip boot test passed!"

test-dupe: all
	@rm -f md tw dupe_ops.uasm dupe_ops.lst dupe_prog.uasm dupe_prog.lst dupe_src.tap dupe_dst.tap
	cp examples/uasm/ops.uasm dupe_ops.uasm
	cp examples/uasm/dupe.uasm dupe_prog.uasm
	./u1103asm dupe_ops.uasm -d md >/dev/null
	./u1103asm dupe_prog.uasm -d md >/dev/null
	python3 -c 'import struct; d=list(struct.unpack("<16384Q", open("md","rb").read())); b=0o53373-0o40000; d[0o40131-0o40000]=sum(d[b:b+0o304])&0o777777777777; open("md","wb").write(struct.pack("<16384Q",*d))'
	python3 -c 'import struct; f=open("dupe_src.tap","wb"); sym=lambda w:min(w,119-w); word=lambda k:((k+1)<<30)|((k+2)<<24)|((k+3)<<18)|((k+4)<<12)|((k+5)<<6)|(k+6); f.write(struct.pack("<HHBB",720,0,0xa0,0)+bytes((word(sym(w))>>s)&0o77 for w in range(120) for s in (30,24,18,12,6,0))); f.write(struct.pack("<HHBB",720,720,0x20,0)+bytes(0o60 for _ in range(720))); f.close()'
	printf "mt 1 dupe_src\nmt 2 dupe_dst\nq 000000000002\nar 000000000001\npak 40014\nstart\nquit\n" | ./atlas | grep -q "MSjv: manually selective stop"
	python3 -c 'import struct; rd=lambda p:[sum(((b&0x3f)<<(30-6*k)) for k,b in enumerate(rec[i:i+6])) for rec in iter(lambda f=open(p,"rb"):(lambda h:f.read(struct.unpack("<HHBB",h)[0]) if len(h)==6 else b"")(f.read(6)),b"") for i in range(0,len(rec),6)]; s,t=rd("dupe_src.tap"),rd("dupe_dst.tap"); assert len(s)==240 and len(t)==240 and t[:120]==s[120:] and t[120:]==s[:120], (len(s),len(t))'
	@rm -f md tw dupe_ops.uasm dupe_ops.lst dupe_prog.uasm dupe_prog.lst dupe_src.tap dupe_dst.tap
	@echo "1950s Lockheed DUPE magnetic tape duplicate + backward-read compare regression test passed!"

test-sl: all
	@rm -f md tw sl_ops.uasm sl_ops.lst sl_prog.uasm sl_prog.lst sl_dupe.uasm sl_dupe.lst sl_lib.tap
	cp examples/uasm/ops.uasm sl_ops.uasm
	cp examples/uasm/sl.uasm sl_prog.uasm
	cp examples/uasm/dupe.uasm sl_dupe.uasm
	./u1103asm sl_ops.uasm -d md >/dev/null
	./u1103asm sl_prog.uasm -d md >/dev/null
	./u1103asm sl_dupe.uasm -d md >/dev/null
	python3 -c 'import struct; d=list(struct.unpack("<16384Q", open("md","rb").read())); c=lambda a,n:sum(d[a-0o40000:a-0o40000+n])&0o777777777777; d[0o40145-0o40000]=c(0o52200,0o352); open("md","wb").write(struct.pack("<16384Q",*d))'
	printf "mt 2 sl_lib\nq 000000000002\npak 40017\nstart\nshow 40131\nquit\n" | ./atlas | grep -q "40131   15 41512 46721"
	test -s sl_lib.tap
	@rm -f md tw sl_ops.uasm sl_ops.lst sl_prog.uasm sl_prog.lst sl_dupe.uasm sl_dupe.lst sl_lib.tap
	@echo "1957 Lockheed SL Prepare Service Library regression test passed!"

test-readback: all
	@rm -f md tw readback_test.uasm readback_test.lst readback.tap readback_test.out
	printf "      SETL  40000B      40000B\nSTART EF                WRT\n      RP    10170B      L+2\n      EW1               BUF\n      EF                STOP\n      EF                BIASL \n      EF                BIASN \n      EF                RDBK\n      RP    10170B      L+2\n      ER1               RBUF\n      ER0               STAT\n      EF                STOP\n      MS                START\nWRT   B     020000610000\nSTOP  B     020060000000\nBIASL B     020000160000\nBIASN B     020000150000\nRDBK  B     020001210000\nSTAT  B     000000000000\nBUF   RSRV  120         120\nRBUF  RSRV  120         120\n      END         START\n" > readback_test.uasm
	./u1103asm readback_test.uasm -d md >/dev/null
	python3 -c 'import struct; d=list(struct.unpack("<16384Q", open("md","rb").read())); base=0o40022-0o40000; d[base]=0o010203040506; d[base+119]=0o717273747576; open("md","wb").write(struct.pack("<16384Q",*d))'
	printf "mt 1 readback\npak 40000\nstart\nshow 40212\nshow 40401\nshow 40021\nquit\n" | ./atlas > readback_test.out
	grep -q "40212   71 72737 47576" readback_test.out
	grep -q "40401   01 02030 40506" readback_test.out
	grep -q "40021   00 00000 00000" readback_test.out
	@rm -f md tw readback_test.uasm readback_test.lst readback.tap readback_test.out
	@echo "Uniservo II Read Backward (reverse word order, intact 36-bit words) test passed!"

test-cpu-section4: all
	@rm -f md tw sec4_test.uasm sec4_test.lst sec4_test.out
	printf "      SETL  40000B      40000B\nSTART TP    VAL         A\n      LA    A           00030\n      LT    20000B      OUT1\n      MJ    40000B      L+1\n      RP    10004B      FAIL\n      IJ    CNT         EXIT1\nFAIL  PS\nEXIT1 RP    60000B      FAIL\n      EJ    TARG        EXIT2\n      B     000000000000\nEXIT2 TP    Q           QRES\n      MA    ONE         ONE\n      TP    L+4         10000B\n      TP    L+2         07777B\n      MJ                07777B\n      TP    ONE         BANKX\n      MS                START\nVAL   B     123456654321\nOUT1  B     000000000000\nCNT   B     000000000002\nTARG  B     000000000000\nQRES  B     000000000000\nONE   B     000000000001\nBANKX B     000000000000\n      END         START\n" > sec4_test.uasm
	./u1103asm sec4_test.uasm -d md >/dev/null
	printf "pak 40000\nstart\nshow 40022\nshow 40025\nshow 40027\nquit\n" | ./atlas > sec4_test.out
	grep -q "MSjv: manually selective stop j = 0" sec4_test.out
	grep -q "40022   00 12345 66543" sec4_test.out
	grep -q "40025   00 00000 57777" sec4_test.out
	grep -q "40027   00 00000 00001" sec4_test.out
	@rm -f md tw sec4_test.uasm sec4_test.lst sec4_test.out
	@echo "Paprotny Section IV CPU edge-case regression test passed!"

test-use2uasm: all
	@rm -f sb_u2u.uasm sb_u2u.lst
	python3 tools/use2uasm.py examples/use/sentinel_blocks_1103a.use 7230 > sb_u2u.uasm
	echo "      END" >> sb_u2u.uasm
	./u1103asm sb_u2u.uasm 2>&1 | { ! grep -q "Warning"; }
	grep -q "ZZ    MJ    0B          ZZ6                                                            07230  45 00000 07236" sb_u2u.lst
	@rm -f sb_u2u.uasm sb_u2u.lst
	@echo "St. Paul USE -> u1103asm converter (tools/use2uasm.py) regression test passed!"

test-unicode-th: all
	@rm -f md tw th_test.tap th_test.out th_harness.use th_harness.lst th_body.lst
	./stpaulasm examples/use/tape_handler_1103a.use -b 40600 -D IA=00000 -d md -o th_body.lst 2>&1 | { ! grep -E "Error|Warning"; }
	printf "RE ST40000\nIA ST\n0   RP    30170       ST3\n1   TP    ST20        01000\n2   00    00000       00000\n3   TP    ST14        40603\n4   RJ    40602       40600\n5   TP    ST15        40603\n6   RJ    40602       40600\n7   TP    ST16        40603\n10  RJ    40602       40600\n11  TP    ST17        40603\n12  RJ    40602       40600\n13  MS    0           ST\n14  70    00101       01000\n15  10    00001       00000\n16  50    00101       01200\n17  60    00101       01600\nCA ST20\nEND.\n" > th_harness.use
	./stpaulasm th_harness.use -b 40000 -d md -o th_harness.lst 2>&1 | { ! grep -E "Error|Warning"; }
	python3 -c 'import struct; d=list(struct.unpack("<16384Q", open("md","rb").read())); w=0o40020-0o40000; d[w]=0o112233445566; d[w+119]=0o665544332211; open("md","wb").write(struct.pack("<16384Q",*d))'
	printf "mt 1 th_test\npak 40000\nstart\nshow 01200\nshow 01367\nshow 01600\nshow 01411\nquit\n" | ./atlas > th_test.out
	grep -q "MSjv: manually selective stop j = 0" th_test.out
	grep -q "01200   11 22334 45566" th_test.out
	grep -q "01367   66 55443 32211" th_test.out
	grep -q "01600   66 55443 32211" th_test.out
	grep -q "01411   11 22334 45566" th_test.out
	@rm -f md tw th_test.tap th_test.out th_harness.use th_harness.lst th_body.lst
	@echo "1961 UNICODE 1103A Tape Handler (PX 1790 pp. 396-405) regression test passed!"

test-unicode-monitor: all
	@rm -f md tw mon_sys.tap mon_bad.tap mon_out1.txt mon_out2.txt mon_cs.lst
	./stpaulasm examples/use/comp_service_1103a.use -b 77000 -D IA=77000 -d md -o mon_cs.lst 2>&1 | { ! grep -E "Error|Warning"; }
	python3 -c 'import struct; open("mon_bad.tap","wb").write(struct.pack("<HHBB",720,0,0xa0,0)+bytes(720))'
	printf "mt 1 mon_bad\npak 77000\nstart\nquit\n" | ./atlas > mon_out1.txt
	grep -q "MOUNT UNICODE SYSTEM TAPE" tw
	grep -q "START." tw
	@rm -f tw
	python3 -c 'import struct; w=[0]*120; w[0]=0o450000007236; w[1]=0o450000007243; w[2]=0o675034265127; w[3]=0o307765736566; w[4]=0o304777662452; w[5]=0o307777777777; w[6]=0o560000000000; open("mon_sys.tap","wb").write(struct.pack("<HHBB",720,0,0xa0,0)+bytes((x>>s)&0o77 for x in w for s in (30,24,18,12,6,0)))'
	printf "mt 1 mon_sys\npak 77000\nstart\nquit\n" | ./atlas > mon_out2.txt
	grep -q "MSjv: manually selective stop j = 0" mon_out2.txt
	@rm -f md tw mon_sys.tap mon_bad.tap mon_out1.txt mon_out2.txt mon_cs.lst
	@echo "1961 UNICODE Compilation Service Routines (PX 1790 pp. 18-32) boot & sentinel test passed!"

test-unicode-loader: all
	@rm -f md tw obj_bad.tap obj_good.tap obj_out1.txt obj_out2.txt obj_ldr.lst
	./stpaulasm examples/use/obj_loader_1103a.use -b 77300 -D IA=77300 -d md -o obj_ldr.lst 2>&1 | { ! grep -E "Error|Warning"; }
	python3 -c 'import struct; open("obj_bad.tap","wb").write(struct.pack("<HHBB",720,0,0xa0,0)+bytes(720))'
	printf "mt 1 obj_bad\n00000 450000000000\npak 77300\nstart\nquit\n" | ./atlas > obj_out1.txt
	grep -q "MOUNT UNICODE OBJECT PROGRAM" tw
	@rm -f tw
	python3 -c 'import struct; w1=[0]*120; w1[20:24]=[0o675034265127,0o300151254430,0o266601525451,0o325424472201]; w2=[0]*120; w2[0]=0o000000502000; w2[1]=0o110200332000; w2[2]=0o210200402003; w2[3]=0o560000002000; w2[4]=0o000000000012; w2[5]=0o000000000005; w3=[0]*120; w3[0]=0o000000002000; f=open("obj_good.tap","wb"); [f.write(struct.pack("<HHBB",720,0,0xa0,0)+bytes((x>>s)&0o77 for x in blk for s in (30,24,18,12,6,0))) for blk in (w1,w2,w3)]; f.close()'
	printf "mt 1 obj_good\n00000 450000000000\npak 77300\nstart\nshow 02004\nquit\n" | ./atlas > obj_out2.txt
	grep -q "MSjv: manually selective stop j = 0" obj_out2.txt
	grep -q "02004   00 00000 00017" obj_out2.txt
	@rm -f md tw obj_bad.tap obj_good.tap obj_out1.txt obj_out2.txt obj_ldr.lst
	@echo "1961 UNICODE 1103A Object Program Loader (PX 1790 pp. 35-40) test passed!"

test-unicode-systape: all
	@rm -f md tw rw_tape.lst sys_tape.lst sys_rw.tap sys_rw.out sys_master.tap sys_master.out sys_mon.lst sys_boot.out
	./stpaulasm examples/use/rw_tape_1103a.use -b 41000 -D IA=41000 -d md -o rw_tape.lst 2>&1 | { ! grep -E "Error|Warning"; }
	./stpaulasm examples/use/sys_tape_1103a.use -b 40200 -D IA=40200 -d md -o sys_tape.lst 2>&1 | { ! grep -E "Error|Warning"; }
	python3 -c 'import struct; d=list(struct.unpack("<16384Q", open("md","rb").read())); d[0]=0o560000040000; open("md","wb").write(struct.pack("<16384Q",*d))'
	printf "mt 1 sys_rw\n02000 123456654321\n02017 765432123456\nq 400200002017\npak 41000\nstart\nquit\n" | ./atlas >/dev/null
	printf "mt 1 sys_rw\n02000 000000000000\n02017 000000000000\nq 000200002017\npak 41152\nstart\nshow 02000\nshow 02017\nquit\n" | ./atlas > sys_rw.out
	grep -q "02000   12 34566 54321" sys_rw.out
	grep -q "02017   76 54321 23456" sys_rw.out
	printf "mt 1 sys_master\n07230 675034265127\n07231 307765736566\n07232 304777662452\n07233 307777777777\npak 40200\nstart\npak 40000\nstart\nquit\n" | ./atlas > sys_master.out
	grep -q "1" tw && grep -q "2" tw
	./stpaulasm examples/use/comp_service_1103a.use -b 77000 -D IA=77000 -d md -o sys_mon.lst 2>&1 | { ! grep -E "Error|Warning"; }
	printf "mt 1 sys_master\npak 77000\nstart\nquit\n" | ./atlas > sys_boot.out
	grep -q "MSjv: manually selective stop j = 0" sys_boot.out
	@rm -f md tw rw_tape.lst sys_tape.lst sys_rw.tap sys_rw.out sys_master.tap sys_master.out sys_mon.lst sys_boot.out
	@echo "1961 UNICODE System Tape Package (PX 1790 pp. 123-150) test passed!"

test-unicode-sentinels: all
	@rm -f sb_test.lst
	./stpaulasm examples/use/sentinel_blocks_1103a.use -b 7230 -o sb_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "07230  45 00000 07236" sb_test.lst
	grep -q "07267  00 00000 00000" sb_test.lst
	grep -q "07344  00 00000 00000" sb_test.lst
	grep -q "07407  11 07274 00024" sb_test.lst
	grep -q "07437  23 07344 07302" sb_test.lst
	grep -q "07444  45 00000 30000" sb_test.lst
	grep -q "07474  11 07304 00020" sb_test.lst
	grep -q "07534  45 00000 30000" sb_test.lst
	@rm -f sb_test.lst
	@echo "1961 UNICODE System Tape Sentinel Blocks (PX 1790 pp. 203-213) test passed!"

test-unicode-merge: all
	@rm -f tm_test.lst
	./stpaulasm examples/use/tape_merge_1103a.use -b 35 -o tm_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "00035  45 00000 00037" tm_test.lst
	grep -q "00543  17 00000 00530" tm_test.lst
	grep -q "01310  11 00272 02656" tm_test.lst
	grep -q "02005  17 00000 00530" tm_test.lst
	grep -q "02575  00 02576 00004" tm_test.lst
	grep -q "03071  45 20000 00036" tm_test.lst
	@rm -f tm_test.lst
	@echo "1961 UNICODE Tape Merge Routine (PX 1790 pp. 217-287) test passed!"

test-unicode-printtext: all
	@rm -f md tw pt_harness.use pt_harness.lst pt_body.lst
	./stpaulasm examples/use/print_text_1103a.use -b 421 --drum-load 40421 -d md -o pt_body.lst 2>&1 | { ! grep -E "Error|Warning"; }
	printf "RE ST40600\nIA ST\n0   RP    30116       ST2\n1   TP    40421       00421\n2   TP    ST5         00424\n3   RJ    00423       00421\n4   MS    0           ST\n5   40    ST6         4\n6   71    30462       65147\n7   30    01665       10167\n10  50    34265       12730\n11  22    77777       77777\nCA ST12\nEND.\n" > pt_harness.use
	./stpaulasm pt_harness.use -b 40600 -d md -o pt_harness.lst 2>&1 | { ! grep -E "Error|Warning"; }
	printf "00000 450000000000\npak 40600\nstart\nquit\n" | ./atlas >/dev/null
	grep -q "WELCOME TO UNICODE." tw
	@rm -f md tw pt_harness.use pt_harness.lst pt_body.lst
	@echo "1961 UNICODE Print Text (UP/FC, PX 1790 pp. 383-384, 426-427) test passed!"

test-unicode-conv: all
	@rm -f md tw tc_harness.use tc_harness.lst tc_rs.lst
	./stpaulasm examples/use/trans_conv_1103a.use -b 2350 --drum-load 42350 -d md -o tc_rs.lst 2>&1 | { ! grep -E "Error|Warning"; }
	printf "RE ST40600\nIA ST\n0   RP    30055       ST2\n1   TP    42350       02350\n2   RP    30170       ST4\n3   TP    41134       01134\n4   RP    30017       ST6\n5   TP    40657       00657\n6   TP    ST16        02354\n7   RJ    02352       02350\n10  TP    02353       ST21\n11  TP    ST17        01140\n12  TP    ST20        01141\n13  RJ    01136       01134\n14  TP    01137       ST22\n15  MS    0           ST\n16  04    05100       10101\n17  04    05221       00101\n20  01    01010       10101\n21  00    00000       00000\n22  00    00000       00000\nCA ST23\nEND.\n" > tc_harness.use
	./stpaulasm tc_harness.use -b 40600 -d md -o tc_harness.lst 2>&1 | { ! grep -E "Error|Warning"; }
	printf "00000 450000000000\npak 40600\nstart\nshow 40621\nshow 40622\nquit\n" | ./atlas > tc_harness.lst
	grep -q "40621   00 00000 00175" tc_harness.lst
	grep -q "40622   20 46200 00000" tc_harness.lst
	@rm -f md tw tc_harness.use tc_harness.lst tc_rs.lst
	@echo "1961 UNICODE Excess-3 Conversion (RS/GG/GW, PX 1790 pp. 417-422) test passed!"

test-unicode-linenum: all
	@rm -f md tw ln_harness.use ln_harness.lst ln_body.lst
	./stpaulasm examples/use/pass1_ln_1103a.use -b 2037 --drum-load 42037 -d md -o ln_body.lst 2>&1 | { ! grep -E "Error|Warning"; }
	printf "RE ST40600\nIA ST\n0   RP    30107       ST2\n1   TP    42037       02037\n2   RP    30022       ST4\n3   TP    40757       00757\n4   RP    30016       ST6\n5   TP    42221       02221\n6   RP    30025       ST10\n7   TP    43033       03033\n10  RP    30004       ST12\n11  TP    43203       03203\n12  TP    ST21        02043\n13  RJ    02041       02040\n14  TP    02042       ST23\n15  TP    ST22        02043\n16  RJ    02041       02040\n17  TP    02042       ST24\n20  MS    0           ST\n21  03    05062       20703\n22  17    01040       10143\n23  00    00000       00000\n24  00    00000       00000\nCA ST25\nEND.\n" > ln_harness.use
	./stpaulasm ln_harness.use -b 40600 -d md -o ln_harness.lst 2>&1 | { ! grep -E "Error|Warning"; }
	printf "00000 450000000000\npak 40600\nstart\nshow 40623\nshow 40624\nquit\n" | ./atlas > ln_harness.lst
	grep -q "40623   01 05062 20701" ln_harness.lst
	grep -q "40624   01 01042 20101" ln_harness.lst
	@rm -f md tw ln_harness.use ln_harness.lst ln_body.lst
	@echo "1961 UNICODE Line Number Processor (LN, PX 1790 pp. 428-433) test passed!"

test-unicode-transsubs: all
	@rm -f ts_test.lst
	./stpaulasm examples/use/trans_subs_1103a.use -b 714 -o ts_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "00714  11 03511 32000" ts_test.lst
	grep -q "00714  11 03511 32000" ts_test.lst
	grep -q "02466  45 00000 30000" ts_test.lst
	grep -q "02546  45 00000 30000" ts_test.lst
	@rm -f ts_test.lst
	@echo "1961 UNICODE Resident Translation Subroutines (PX 1790 pp. 355-425) test passed!"

test-unicode-transsetup: all
	@rm -f tsu_test.lst
	./stpaulasm examples/use/trans_setup_1103a.use -b 7230 -o tsu_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "07230  45 00000 07236" tsu_test.lst
	grep -q "07337  45 00000 30000" tsu_test.lst
	@rm -f tsu_test.lst
	@echo "1961 UNICODE Setup Translation Phase (PX 1790 pp. 350-354) test passed!"

test-unicode-transerrors: all
	@rm -f te_test.lst
	./stpaulasm examples/use/trans_errors_1103a.use -b 50333 -o te_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "50333  00 50334 00024" te_test.lst
	grep -q "50411  40 50412 00014" te_test.lst
	grep -q "50451  00 50452 00015" te_test.lst
	grep -q "50515  40 50516 00016" te_test.lst
	grep -q "50555  40 50556 00011" te_test.lst
	grep -q "50605  40 50606 00010" te_test.lst
	grep -q "50634  40 50635 00010" te_test.lst
	grep -q "50703  40 50704 00003" te_test.lst
	grep -q "50732  00 50733 00007" te_test.lst
	@rm -f te_test.lst
	@echo "1961 UNICODE Drum Error Text Tables (FA-NO, PX 1790 pp. 406-413) test passed!"

test-unicode-service44600: all
	@rm -f md tw ptr svc_dum.tap svc_dum.prn svc_test.lst svc_err.txt svc_run.use svc_run.lst svc_run.out
	./stpaulasm examples/use/service_44600_1103a.use -d md -o svc_test.lst > svc_err.txt 2>&1
	! grep -E "Error|Warning" svc_err.txt
	python3 -c 'f={"0":0o37,"1":0o52,"2":0o74,".":0o42}; open("ptr","wb").write(bytes([f[c] for c in "000000002002..000000002002...000000000000."]+[0o100]))'
	printf "RE ST40600\nIA ST\n0   TP    ST24        Q\n1   RJ    44636       44625\n2   TP    ST16        A\n3   TP    ST17        Q\n4   RJ    44636       44604\n5   TP    ST16        A\n6   TP    ST20        Q\n7   RJ    44636       44603\n10  TP    Q           ST21\n11  TP    ST22        Q\n12  TP    ST23        A\n13  RJ    44636       44613\n14  RJ    44636       44602\n15  MS    0           ST\n16  00    00000       02000\n17  12    34566       54321\n20  00    00000       00000\n21  00    00000       00000\n22  01    02000       02010\n23  00    00000       00002\n24  00    02000       02004\nCA ST25\nEND.\n" > svc_run.use
	./stpaulasm svc_run.use -b 40600 -d md -o svc_run.lst 2>&1 | { ! grep -E "Error|Warning"; }
	printf "mt 2 svc_dum\n02000 111111111111\n02010 111111111111\n02001 222222222222\n02011 333333333333\n00000 450000000000\npak 40600\nstart\nshow 02000\nshow 40621\nquit\n" | ./atlas > svc_run.out
	grep -q "MSjv: manually selective stop j = 0" svc_run.out
	grep -q "02000   12 34566 54321" svc_run.out
	grep -q "40621   12 34566 54321" svc_run.out
	grep -q "0200102011" tw
	./t2p svc_dum.tap
	test -s svc_dum.prn
	@rm -f md tw ptr svc_dum.tap svc_dum.prn svc_test.lst svc_err.txt svc_run.use svc_run.lst svc_run.out
	@echo "1961 UNICODE Console Service Routines (44600-45741, FRI-0/FLEXIE/RQ/WQ/PM/DUM) test passed!"

test-unicode-dim1: all
	@rm -f d1_test.lst
	./stpaulasm examples/use/dim1_trans_1103a.use -b 4400 -o d1_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04400  45 00000 05075" d1_test.lst
	grep -q "04424  11 05022 32000" d1_test.lst
	grep -q "04502  37 04640 30000" d1_test.lst
	grep -q "04564  75 10007 04566" d1_test.lst
	grep -q "04622  37 02466 02467" d1_test.lst
	grep -q "04643  37 04626 30000" d1_test.lst
	grep -q "04707  00 00000 00000" d1_test.lst
	@rm -f d1_test.lst
	@echo "1961 UNICODE Dimension String-Out No. 1 (PX 1790 pp. 435-449) test passed!"

test-unicode-dim2: all
	@rm -f d2_test.lst
	./stpaulasm examples/use/dim2_trans_1103a.use -b 5075 -o d2_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "05075  11 05205 00024" d2_test.lst
	grep -q "05131  31 05274 00000" d2_test.lst
	grep -q "05151  31 05270 00017" d2_test.lst
	grep -q "05177  00 00000 00000" d2_test.lst
	grep -q "05214  00 05216 00025" d2_test.lst
	@rm -f d2_test.lst
	@echo "1961 UNICODE Dimension No. 2 Translator (PX 1790 pp. 450-457) test passed!"

test-unicode-compute: all
	@rm -f cs_test.lst
	./stpaulasm examples/use/compute_str_1103a.use -b 4400 -o cs_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04400  45 00000 00714" cs_test.lst
	grep -q "04410  11 06004 32000" cs_test.lst
	grep -q "05234  37 02762 02763" cs_test.lst
	grep -q "05770  00 00001 00000" cs_test.lst
	grep -q "06114  00 06115 00000" cs_test.lst
	grep -q "06631  00 06633 00006" cs_test.lst
	@rm -f cs_test.lst
	@echo "1961 UNICODE Compute String-Out Translator (PX 1790 pp. 458-500) test passed!"

test-unicode-read: all
	@rm -f rs_test.lst
	./stpaulasm examples/use/read_str_1103a.use -b 4400 -o rs_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04400  45 00000 00714" rs_test.lst
	grep -q "04474  45 00000 04451" rs_test.lst
	grep -q "04520  45 00000 04430" rs_test.lst
	grep -q "04543  45 00000 04455" rs_test.lst
	grep -q "04564  45 00000 04414" rs_test.lst
	@rm -f rs_test.lst
	@echo "1961 UNICODE Read String-Out Translator (PX 1790 pp. 502-506) test passed!"

test-unicode-type: all
	@rm -f ts_test.lst
	./stpaulasm examples/use/type_str_1103a.use -b 4400 -o ts_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04400  45 00000 00714" ts_test.lst
	grep -q "04512  11 05005 32000" ts_test.lst
	grep -q "04577  11 05000 32000" ts_test.lst
	grep -q "04631  11 05000 32000" ts_test.lst
	grep -q "04713  16 04707 04404" ts_test.lst
	grep -q "05603  00 05605 00007" ts_test.lst
	@rm -f ts_test.lst
	@echo "1961 UNICODE Type String-Out Translator (PX 1790 pp. 507-537) test passed!"

test-unicode-list: all
	@rm -f ls_test.lst
	./stpaulasm examples/use/list_str_1103a.use -b 4000 -o ls_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04000  45 00000 00714" ls_test.lst
	grep -q "04013  37 02466 02467" ls_test.lst
	grep -q "04503  11 01013 07624" ls_test.lst
	grep -q "05011  00 00000 00001" ls_test.lst
	grep -q "05675  40 05676 00016" ls_test.lst
	grep -q "07550  40 07551 00020" ls_test.lst
	@rm -f ls_test.lst
	@echo "1961 UNICODE List String-Out Translator (PX 1790 pp. 538-635) test passed!"

test-unicode-printstr: all
	@rm -f ps_test.lst
	./stpaulasm examples/use/print_str_1103a.use -b 4400 -o ps_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04400  45 00000 00714" ps_test.lst
	grep -q "04445  21 04637 04633" ps_test.lst
	grep -q "04477  21 04636 04606" ps_test.lst
	grep -q "04527  45 00000 30000" ps_test.lst
	grep -q "04551  11 04621 04631" ps_test.lst
	@rm -f ps_test.lst
	@echo "1961 UNICODE Print String-Out Translator (PX 1790 pp. 636-645) test passed!"

test-unicode-if: all
	@rm -f if_test.lst
	./stpaulasm examples/use/if_str_1103a.use -b 4417 -o if_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04417  11 03510 00566" if_test.lst
	grep -q "04565  45 00000 00714" if_test.lst
	grep -q "05617  45 00000 30000" if_test.lst
	grep -q "05676  45 00000 30000" if_test.lst
	grep -q "06042  00 00000 00000" if_test.lst
	grep -q "06702  11 02470 06724" if_test.lst
	@rm -f if_test.lst
	@echo "1961 UNICODE IF String-Out Translator (PX 1790 pp. 646-723) test passed!"

test-unicode-vary: all
	@rm -f vs_test.lst
	./stpaulasm examples/use/vary_str_1103a.use -b 4400 -o vs_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04400  45 00000 00714" vs_test.lst
	grep -q "04566  45 00000 30000" vs_test.lst
	grep -q "05310  45 00000 30000" vs_test.lst
	grep -q "05613  11 02470 05635" vs_test.lst
	grep -q "06573  45 00000 30000" vs_test.lst
	grep -q "06735  11 06743 02702" vs_test.lst
	@rm -f vs_test.lst
	@echo "1961 UNICODE VARY Translation Routine (PX 1790 pp. 724-772) test passed!"

test-unicode-ctrl: all
	@rm -f rt_test.lst sj_test.lst sv_test.lst tv_test.lst sw_test.lst su_test.lst
	./stpaulasm examples/use/resume_str_1103a.use -b 4400 -o rt_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	./stpaulasm examples/use/jump_str_1103a.use -b 4700 -o sj_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	./stpaulasm examples/use/stop_str_1103a.use -b 4400 -o sv_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	./stpaulasm examples/use/eot_str_1103a.use -b 4400 -o tv_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	./stpaulasm examples/use/exit_str_1103a.use -b 4400 -o sw_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	./stpaulasm examples/use/start_str_1103a.use -b 4400 -o su_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04400  45 00000 00714" rt_test.lst
	grep -q "04700  45 00000 00714" sj_test.lst
	grep -q "04400  37 02466 02467" sv_test.lst
	grep -q "04400  45 00000 77010" tv_test.lst
	grep -q "04400  37 02466 02467" sw_test.lst
	grep -q "04400  21 03116 04417" su_test.lst
	@rm -f rt_test.lst sj_test.lst sv_test.lst tv_test.lst sw_test.lst su_test.lst
	@echo "1961 UNICODE Resume/Jump/Stop/End-of-Tape/Exit/Start String-Out (PX 1790 pp. 773-795) test passed!"

test-unicode-eq: all
	@rm -f eq_test.lst
	./stpaulasm examples/use/eq_trans_1103a.use -b 4000 -o eq_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04000  45 00000 00714" eq_test.lst
	grep -q "05067  45 00000 30000" eq_test.lst
	grep -q "05762  45 00000 30000" eq_test.lst
	grep -q "06444  11 03116 32000" eq_test.lst
	grep -q "07364  37 05762 05763" eq_test.lst
	grep -q "73047  40 73050 00015" eq_test.lst
	grep -q "74510  40 74511 00007" eq_test.lst
	@rm -f eq_test.lst
	@echo "1961 UNICODE Equation Translation Routine (PX 1790 pp. 796-920) test passed!"

test-unicode-pseudoop: all
	@rm -f po_test.lst
	./stpaulasm examples/use/pseudo_op_1103a.use -b 4400 -o po_test.lst 2>&1 | { ! grep -E "Error|Warning"; }
	grep -q "04400  45 00000 04741" po_test.lst
	grep -q "04471  45 00000 04442" po_test.lst
	grep -q "04761  45 00000 30000" po_test.lst
	grep -q "05006  45 00000 30000" po_test.lst
	grep -q "05355  43 04454 04407" po_test.lst
	@rm -f po_test.lst
	@echo "1961 UNICODE Pseudo Operation Heading Translator (PX 1790 pp. 921-946) test passed!"

test-u1519-ch1: all
	@rm -f md tw u1519_ch1.uasm u1519_ch1.lst u1519_ch1_1.out u1519_ch1_2.out u1519_ch1_3.out
	printf "      SETL  40000B      40000B\nSTART TP    VAL         37777B\n      TP    37777B      OUTA\n      RP    30002B      L+2\n      TP    27777B      31777B\n      TP    Q           OUTQ\n      RP    10002B      L+2\n      TP    VAL         33777B\n      MS                START\nVAL   B     123456654321\nOUTA  B     000000000000\nOUTQ  B     000000000000\n      END         START\n" > u1519_ch1.uasm
	./u1103asm u1519_ch1.uasm -d md >/dev/null
	printf "00000 765432123456\n27777 111111222222\npak 40000\nstart\nshow 40011\nshow 40012\nquit\n" | ./atlas > u1519_ch1_1.out
	grep -q "MSjv: manually selective stop j = 0" u1519_ch1_1.out
	grep -q "40011   12 34566 54321" u1519_ch1_1.out
	grep -q "40012   76 54321 40004" u1519_ch1_1.out
	printf "40000 450000031777\nq 113100031000\npak 40000\nstart\nquit\n" | ./atlas > u1519_ch1_3.out
	grep -q "SCC-Fault: cannot execute instruction from A (32000)" u1519_ch1_3.out
	@rm -f md tw u1519_ch1.uasm u1519_ch1.lst u1519_ch1_1.out u1519_ch1_2.out u1519_ch1_3.out
	@echo "U-1519 Chapter 1 addressable Q/A registers, wraparound, and SCC fault test passed!"

test-u1519-ch2: all
	@rm -f md tw u1519_ch2.uasm u1519_ch2.lst u1519_ch2_1.out u1519_ch2_2.out u1519_ch2_3.out u1519_ch2_4.out
	printf "      SETL  40000B      40000B\nSTART TP    MASK        Q\n      QS    VALU        A\n      LT    00000B      OUTAL\n      TP    A           OUTAR\n      RP    20010B      L+2\n      IP\n      RP    20010B      L+2\n      RJ    RET         DONE\nRET   MJ                00000B\nDONE  TP    00000B      OUTF1\n      TP    RET         OUTRJ\n      MS                START\nMASK  B     000000000077\nVALU  B     000000000052\nOUTAL B     000000000000\nOUTAR B     000000000000\nOUTF1 B     000000000000\nOUTRJ B     000000000000\n      END         START\n" > u1519_ch2.uasm
	./u1103asm u1519_ch2.uasm -d md >/dev/null
	printf "00001 450000040006\npak 40000\nstart\nshow 40016\nshow 40017\nshow 40020\nshow 40021\nquit\n" | ./atlas > u1519_ch2_1.out
	grep -q "MSjv: manually selective stop j = 0" u1519_ch2_1.out
	grep -q "40016   00 00000 00000" u1519_ch2_1.out
	grep -q "40017   00 00000 00052" u1519_ch2_1.out
	grep -q "40020   00 00000 40010" u1519_ch2_1.out
	grep -q "40021   45 00000 57771" u1519_ch2_1.out
	@rm -f md tw u1519_ch2.uasm u1519_ch2.lst u1519_ch2_1.out u1519_ch2_2.out u1519_ch2_3.out u1519_ch2_4.out
	@echo "U-1519 Chapter 2 QSuv on A and RP+IP/RJ repeat counter test passed!"

test-u1519-ch3: all
	@rm -f md tw u1519_ch3_1.out u1519_ch3_2.out u1519_ch3_3.out
	printf "40000 570000000000\nal 123456654321\nq 765432123456\nmc\nquit\n" | ./atlas > u1519_ch3_1.out
	grep -q "al: 000000000000  ar: 000000000000" u1519_ch3_1.out
	grep -q "q: 000000000000" u1519_ch3_1.out
	grep -q "pak: 40001 sar: 40000" u1519_ch3_1.out
	printf "40000 610000040001\n40001 000000000002\npak 40000\nstart\nquit\n" | ./atlas > u1519_ch3_2.out
	grep -q "Print-Fault: unknown typewriter code: 02" u1519_ch3_2.out
	printf "40000 060000000000\npak 40000\nstart\nquit\n" | ./atlas > u1519_ch3_3.out
	grep -q "MCT-Fault: unknown opcode: 06" u1519_ch3_3.out
	@rm -f md tw u1519_ch3_1.out u1519_ch3_2.out u1519_ch3_3.out
	@echo "U-1519 Chapter 3 Master Clear, Print-Fault, and MCT-Fault test passed!"

test-atlas-cli: atlas
	@rm -f md tw atlas_cli_test.out
	printf "sb 04400\nsb 04400\nsb 77010\nbp\ncb 04400\nbp\ncb all\nbp\nmj 1 1\nmj 1 1\nmj 2 1\nmj 2 0\nms 3 1\nf1 1\nf1 0\nneff 1\nneff 0\nquit\n" | ./atlas -n > atlas_cli_test.out
	test ! -f md
	grep -q "Breakpoint set at addr: 04400" atlas_cli_test.out
	grep -q "Breakpoint already set at addr: 04400" atlas_cli_test.out
	grep -q "No breakpoints set" atlas_cli_test.out
	grep -q "f1: 40001  ms: 0 0 1  mj: 1 0 0  neff: 0" atlas_cli_test.out
	grep -q "f1: 00000  ms: 0 0 1  mj: 1 0 0  neff: 1" atlas_cli_test.out
	grep -q "f1: 00000  ms: 0 0 1  mj: 1 0 0  neff: 0" atlas_cli_test.out
	grep -q "skipping drum save (-n)" atlas_cli_test.out
	printf "40000 450000040000\npak 40000\nrun 5\nmaxsteps 3\nstart\nmaxsteps 0\nquit\n" | ./atlas -n > atlas_cli_test.out
	grep -q "Step limit reached (5 instructions)" atlas_cli_test.out
	grep -q "maxsteps: 3" atlas_cli_test.out
	grep -q "Step limit reached (3 instructions)" atlas_cli_test.out
	grep -q "maxsteps: unlimited" atlas_cli_test.out
	! (printf "40000 060000000000\npak 40000\nstart\nstate\nquit\n" | ./atlas -n -e > atlas_cli_test.out)
	grep -q "MCT-Fault: unknown opcode: 06" atlas_cli_test.out
	printf "07774 201600000000\n07775 202700000000\n07776 202340000000\n07777 202000000000\n10000 000000000000\n10001 777777777777\nshow 07774 07775\ndump 07776 07777\nfshow 07774 10001\nquit\n" | ./atlas -n > atlas_cli_test.out
	grep -q "07774   20 16000 00000" atlas_cli_test.out
	grep -q "07775   20 27000 00000" atlas_cli_test.out
	grep -q "07776   20 23400 00000" atlas_cli_test.out
	grep -q "07774  20 16000 00000    1.5" atlas_cli_test.out
	grep -q "07775  20 27000 00000    3.5" atlas_cli_test.out
	grep -q "07776  20 23400 00000    1.75         (unnorm)" atlas_cli_test.out
	grep -q "07777  20 20000 00000    0            (zero-mant)" atlas_cli_test.out
	grep -q "10000  00 00000 00000    0" atlas_cli_test.out
	grep -q "10001  77 77777 77777    -0" atlas_cli_test.out
	printf "40000 114000240003\n40001 570000000000\n40002 000000000042\n40003 000000000000\nwp 40003\nwp\npak 40000\nstart\nlast 4\ncwp 40003\ncwp all\nquit\n" | ./atlas -n > atlas_cli_test.out
	grep -q "Watchpoint set at addr: 40003" atlas_cli_test.out
	grep -q "watchpoint write at addr: 40003 (val=000000000042, from pak=40000)" atlas_cli_test.out
	grep -q "40000  11 40002 40003   TPuv" atlas_cli_test.out
	grep -q "All watchpoints cleared" atlas_cli_test.out
	printf "trace io 1\nmt 1 atlas_cli_tmp\ntapes\n40000 170000040001\n40001 020020010000\n40002 570000000000\npak 40000\nstart\ntapes\nquit\n" | ./atlas -n > atlas_cli_test.out
	grep -q "trace io: on" atlas_cli_test.out
	grep -q "atlas_cli_tmp.tap" atlas_cli_test.out
	grep -q "\[trace io\] rew   u1 -> BOT" atlas_cli_test.out
	@rm -f md tw atlas_cli_test.out atlas_cli_tmp.tap
	@echo "Atlas CLI control (Groups 1-4) test passed!"


test: all test-stpaulasm test-slap test-odump test-psl test-dupe test-sl test-readback test-cpu-section4 test-use2uasm test-unicode-th test-unicode-monitor test-unicode-loader test-unicode-systape test-unicode-sentinels test-unicode-merge test-unicode-printtext test-unicode-conv test-unicode-linenum test-unicode-transsubs test-unicode-transsetup test-unicode-transerrors test-unicode-service44600 test-unicode-dim1 test-unicode-dim2 test-unicode-compute test-unicode-read test-unicode-type test-unicode-list test-unicode-printstr test-unicode-if test-unicode-vary test-unicode-ctrl test-unicode-eq test-unicode-pseudoop test-unicode-pass1 test-unicode-pass2 test-unicode-pass34 test-unicode-mathlib test-unicode-matinv test-unicode-fixsub test-unicode-simplex test-unicode-pass5 test-unicode-monolithic test-unicode-librarian test-u1519-ch1 test-u1519-ch2 test-u1519-ch3 test-atlas-cli
	./as2md cpu_diag.txt >/dev/null
	printf "bp 01572\nbp 01606\npak 46000\nstart\nquit\n" | ./atlas | grep -q "breakpoint at addr: 01572"
	@echo "CPU diagnostic routine (cpu_diag.txt) test passed!"
	rm -f uniservo_test.tap
	./as2md uniservo_test.txt >/dev/null
	printf "mt 1 uniservo_test\npak 40000\nstart\nquit\n" | ./atlas | grep -Eq "ok.?MSjv"
	rm -f uniservo_test.tap
	rm -f multiblock.tap
	./as2md multiblock_test.txt >/dev/null
	printf "mt 1 multiblock\npak 40000\nstart\nquit\n" | ./atlas | grep -Eq "ok.?MSjv"
	rm -f multiblock.tap
	rm -f tapemark.tap
	@echo "Uniservo II single-block, multi-block, and tape-mark tests passed!"
	python3 -c 'import struct; f=open("tapemark.tap","wb"); f.write(struct.pack("<HHBB",720,0,0xa0,0)+b"\x09"*720); f.write(struct.pack("<HHBB",0,720,0x40,0)); f.write(struct.pack("<HHBB",720,0,0xa0,0)+b"\x12"*720); f.close()'
	./as2md tapemark_test.txt >/dev/null
	printf "mt 1 tapemark\npak 40000\nstart\nquit\n" | ./atlas | grep -Eq "ok.?MSjv"
	rm -f tapemark.tap
	rm -f ptr ptp md
	./as2md papertape_diag.txt >/dev/null
	printf "pak 40000\nstart\nquit\n" | ./atlas | grep -q "P T TEST"
	cp ptp ptr
	printf "pak 40000\nbp 00000\nstart\nbp 00000\npak 00100\nstart\nquit\n" | ./atlas | grep -Eq "OK.*MSjv"
	rm -f ptr ptp md
	@echo "Paper tape punch and reader diagnostic (papertape_diag.txt) test passed!"
	cp examples/uasm/twtest.uasm twtest_test.uasm
	./c2t twtest_test.uasm
	./t2p twtest_test.aws
	test -s twtest_test.prn
	./u1103asm twtest_test.uasm -d md
	printf "pak 60000\nstart\nquit\n" | ./atlas >/dev/null && grep -q "Welcome to the UNIVAC 1103A." tw
	rm -f twtest_test.uasm twtest_test.aws twtest_test.prn twtest_test.lst md tw
	@echo "Card-to-tape (c2t), tape-to-printer (t2p), and Flexowriter tests passed!"
	rm -f md
	for f in examples/uasm/*.uasm; do \
		base=$$(basename "$$f" .uasm); \
		cp "$$f" "$$base.uasm"; \
		./u1103asm "$$base.uasm" -d md || exit 1; \
		rm -f "$$base.uasm" "$$base.lst"; \
	done
	printf "pak 60000\nstart\nquit\n" | ./atlas >/dev/null && grep -q "Welcome to the UNIVAC 1103A." tw
	rm -f md tw
	@echo "u1103asm full examples/uasm/*.uasm assembly test passed!"
	printf "      SETL  40000B      40000B\n      F     1.50        2\n      F     15000       -2\n      S15   1           3\n      S-    150         -1\nSUB   RSRV  3           3\n      CALL  SUB\n      END\n" > slap_const_test.uasm
	./u1103asm slap_const_test.uasm
	grep -q "40000  21 04540 00000" slap_const_test.lst
	grep -q "40001  21 04540 00000" slap_const_test.lst
	grep -q "40002  00 01750 00000" slap_const_test.lst
	grep -q "40003  77 77777 77760" slap_const_test.lst
	grep -q "40007  37 40006 40004" slap_const_test.lst
	rm -f slap_const_test.uasm slap_const_test.lst
	@echo "u1103asm floating-point, scale-factor, and RSRV/CALL pseudo-op test passed!"
	cp examples/uasm/sqroot.uasm sqroot_test.uasm
	./u1103asm sqroot_test.uasm -d md
	printf "pak 40000\nstart\nshow 40011\nquit\n" | ./atlas | grep -q "40011   20 15520 23631"
	rm -f sqroot_test.uasm sqroot_test.lst md tw
	cp examples/uasm/cmplx.uasm cmplx_test.uasm
	./u1103asm cmplx_test.uasm -d md
	printf "f1\npak 40000\nstart\nshow 40020\nquit\n" | ./atlas | grep -q "40020   20 45000"
	rm -f cmplx_test.uasm cmplx_test.lst md tw
	for r in sincos exp lnx arctan arcsin_arcos; do \
		cp examples/uasm/$$r.uasm $${r}_test.uasm; \
		./u1103asm $${r}_test.uasm -d md || exit 1; \
		printf "pak 40000\nstart\nshow 40011\nquit\n" | ./atlas | grep -q "PS--: program stop" || exit 1; \
		rm -f $${r}_test.uasm $${r}_test.lst md tw; \
	done
	./u1103asm fpu_diag.uasm -d md
	printf "pak 40000\nstart\nstate\nquit\n" | ./atlas | grep -q "Characteristic overflow fault"
	rm -f fpu_diag.lst md tw
	@echo "SLAP math library (sqroot/cmplx/trig/exp/log) & hardware FPU (fpu_diag.uasm) tests passed!"
	@echo "All CPU, FPU, Paper Tape, Uniservo, and Toolchain regression tests passed!"

clean:
	rm -f $(OBJS) atlas $(TOOLS) md tw ptr ptp uniservo_test.tap multiblock.tap tapemark.tap

test-unicode-pass1: atlas stpaulasm
	python3 run_pass1_test.py

test-unicode-pass2: atlas stpaulasm
	python3 run_pass2_test.py

test-unicode-pass34: atlas stpaulasm uni2tap
	python3 run_pass34_test.py

test-unicode-mathlib: atlas stpaulasm uni2tap
	python3 run_mathlib_test.py

test-unicode-matinv: atlas stpaulasm uni2tap
	python3 run_matinv_test.py

test-unicode-fixsub: atlas stpaulasm uni2tap
	python3 run_fixsub_test.py

test-unicode-simplex: atlas stpaulasm uni2tap tap2hsp
	python3 run_simplex_test.py

test-unicode-pass5: atlas stpaulasm uni2tap tap2hsp
	python3 run_pass5_test.py

test-unicode-monolithic: atlas stpaulasm uni2tap tap2hsp
	python3 run_monolithic_test.py

test-unicode-librarian: atlas stpaulasm tap2hsp
	python3 run_librarian_test.py

unicode-sys: stpaulasm
	mkdir -p examples/sys/unicode
	rm -f examples/sys/unicode/md
	./stpaulasm examples/use/comp_service_1103a.use -b 77000 -D IA=77000 -d examples/sys/unicode/md -o comp_service.lst
	./stpaulasm examples/use/obj_loader_1103a.use -d examples/sys/unicode/md -o obj_loader.lst
	rm -f comp_service.lst obj_loader.lst
	python3 tools/build_u1_tap.py --cores 3 -o examples/sys/unicode/unicode_sys.tap --lib-output examples/sys/unicode/unicode_lib.tap
