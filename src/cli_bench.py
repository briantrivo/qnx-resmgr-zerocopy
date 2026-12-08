"""CLI benchmark & QNX 8.0 zero-copy verification runner."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.zcbus_engine import (
    PERM_READ,
    PERM_WRITE,
    ProcMgrAbilitySandbox,
    ShmHandleAuthority,
    ZeroCopyRingBuffer,
    run_deterministic_benchmarks,
    verify_c11_qnx_contracts,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="QNXResMgr-ZeroCopy CLI Benchmark")
    parser.add_argument("--out", default="data/qnx8_ipc_benchmarks.json", help="Output JSON path")
    args = parser.parse_args()

    benchmarks = run_deterministic_benchmarks()
    ring = ZeroCopyRingBuffer(capacity=64, slot_bytes=4096)
    for i in range(16):
        ring.enqueue(f"QNX8-ZCBUS-FRAME-{i:04d}".encode("utf-8"))
    for _ in range(16):
        ring.dequeue()

    auth = ShmHandleAuthority()
    tok = auth.create_handle(ring_id=1, target_pid=2048, perms=PERM_READ | PERM_WRITE)
    auth.open_handle(tok, caller_pid=2048, requested_perms=PERM_READ | PERM_WRITE)

    sandbox = ProcMgrAbilitySandbox()
    abilities = sandbox.apply_zcbus_least_privilege_lock()
    c_ok, missing = verify_c11_qnx_contracts()

    report = {
        "device": "/dev/zcbus0",
        "qnx_target": "QNX Neutrino 8.0 (aarch64le / x86_64)",
        "c11_contract_verified": c_ok,
        "missing_primitives": missing,
        "sandbox_locked": sandbox.locked,
        "sandbox_abilities": abilities,
        "ring_smoke": {
            "enqueued": ring.enqueued,
            "dequeued": ring.dequeued,
            "crc_failures": ring.crc_failures,
            "backpressure_drops": ring.backpressure_drops,
        },
        "benchmarks": benchmarks,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"WROTE {out_path} | 4MB P99 reduction={benchmarks[-1]['p99_reduction_vs_copy_pct']}% | C11={c_ok}")
    return 0 if c_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
