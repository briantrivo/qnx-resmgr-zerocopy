# QNXResMgr-ZeroCopy (`/dev/zcbus0`)

Built for the **QNX Global Hackathon** (`Low-level Software` + `Best Use of QNX-Specific Technologies`, `$50,000 USD`).

`QNXResMgr-ZeroCopy` is a C11 QNX Neutrino 8.0 Resource Manager and lock-free zero-copy shared-memory IPC bus backed by:
- **Capability-Scoped Shared Memory:** `shm_create_handle()` / `shm_open_handle()` binding single-use handles to explicit `target_pid` + permission bitmasks (`O_RDONLY` / `O_RDWR`), blocking unauthorized cross-PID mappings (`EACCES`).
- **True Zero-Copy IOV & Pulse Doorbells:** Fixed-priority private channels (`ChannelCreate(_NTO_CHF_FIXED_PRIORITY | _NTO_CHF_PRIVATE)`), `resmgr_attach("/dev/zcbus0")`, `MsgSendv()` / `MsgReplyv()` scatter-gather descriptors, and `MsgSendPulse()` wait/notify without extra `memcpy`.
- **Locked Process Sandbox:** Least-privilege `procmgr_ability()` drop (`PROCMGR_AOP_LOCK` after initialization) removing fork, spawn-setuid, I/O, and reboot abilities while keeping only `PROCMGR_AID_MEM_LOCK` and `PROCMGR_AID_PATHSPACE`.
- **Cache-Line-Aligned SPSC Ring + CRC32C Integrity:** 64-byte aligned ring headers, high-watermark backpressure signaling, and deterministic Castagnoli CRC32C payload verification.

## Live Demo & Verification
- **Interactive QNX 8.0 Systems Console:** https://briantrivo.github.io/qnx-resmgr-zerocopy/
- **Public 1080p Demo Video (YouTube):** https://youtu.be/ypv76dxYIIM
- **Automated Test Suite:** `python -m unittest discover -s tests -v` -> **16/16 PASS** (SPSC wrap-around, high-watermark backpressure, CRC32C corruption rejection, rogue-PID `shm_open_handle()` rejection, single-use handle replay prevention, `procmgr_ability` `PROCMGR_AOP_LOCK` immutability, P99 latency reduction `-99.29%` at `4 MB`, and C11 QNX primitive contract audit).

## Repository Layout
- `include/zcbus_protocol.h` — `_IO_DEVCTL` commands, `_Alignas(64)` ring descriptor, and capability handle structs
- `src/qnx_zcbus_resmgr.c` — QNX Neutrino 8.0 C11 Resource Manager (`/dev/zcbus0`)
- `src/zcbus_client.c` — QNX producer/consumer client (`shm_open_handle`, `mmap`, `MsgSendv`, `MsgReceivePulse`)
- `src/zcbus_engine.py` & `src/cli_bench.py` — Deterministic IPC latency simulator, security model, & C11 contract auditor
- `web/index.html` & `docs/index.html` — Live interactive browser systems console
- `tests/test_qnxresmgr.py` — 16 automated unit & integration tests
