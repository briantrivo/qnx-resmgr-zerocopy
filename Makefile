CC_QNX_AARCH64 ?= qcc -Vgcc_ntoaarch64le
CC_QNX_X86_64  ?= qcc -Vgcc_ntox86_64
CFLAGS          = -std=c11 -O2 -Wall -Wextra -Iinclude
PYTHON         ?= python

.PHONY: all qnx-aarch64 qnx-x86_64 test bench

all: test

qnx-aarch64:
	$(CC_QNX_AARCH64) $(CFLAGS) -D__QNXNTO__ src/qnx_zcbus_resmgr.c -o build/zcbus_resmgr_aarch64
	$(CC_QNX_AARCH64) $(CFLAGS) -D__QNXNTO__ src/zcbus_client.c -c -o build/zcbus_client_aarch64.o

qnx-x86_64:
	$(CC_QNX_X86_64) $(CFLAGS) -D__QNXNTO__ src/qnx_zcbus_resmgr.c -o build/zcbus_resmgr_x86_64
	$(CC_QNX_X86_64) $(CFLAGS) -D__QNXNTO__ src/zcbus_client.c -c -o build/zcbus_client_x86_64.o

test:
	$(PYTHON) -m unittest discover -s tests -v

bench:
	$(PYTHON) src/cli_bench.py --out data/qnx8_ipc_benchmarks.json
