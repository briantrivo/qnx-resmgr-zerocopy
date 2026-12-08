import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.zcbus_engine import (
    BENCHMARK_PAYLOADS,
    PERM_READ,
    PERM_WRITE,
    ProcMgrAbilitySandbox,
    ShmHandleAuthority,
    ZeroCopyRingBuffer,
    crc32c_sw,
    run_deterministic_benchmarks,
    verify_c11_qnx_contracts,
)


class TestZeroCopyRingBuffer(unittest.TestCase):
    def test_requires_power_of_two_capacity(self):
        with self.assertRaises(ValueError):
            ZeroCopyRingBuffer(capacity=12, slot_bytes=1024)

    def test_enqueue_dequeue_wrap_around_and_crc(self):
        ring = ZeroCopyRingBuffer(capacity=4, slot_bytes=256)
        for i in range(12):
            payload = f"frame-{i:03d}".encode("utf-8")
            slot = ring.enqueue(payload, timestamp_ns=1000 + i)
            self.assertEqual(slot.crc32c, crc32c_sw(payload))
            out = ring.dequeue()
            self.assertEqual(out.payload, payload)
        self.assertEqual(ring.enqueued, 12)
        self.assertEqual(ring.dequeued, 12)
        self.assertEqual(ring.depth, 0)

    def test_high_watermark_and_backpressure_drop(self):
        ring = ZeroCopyRingBuffer(capacity=8, slot_bytes=128, high_watermark_ratio=0.75)
        for i in range(6):
            ring.enqueue(f"p-{i}".encode())
        self.assertTrue(ring.above_high_watermark)
        ring.enqueue(b"p-6")
        ring.enqueue(b"p-7")
        with self.assertRaises(BufferError):
            ring.enqueue(b"overflow")
        self.assertEqual(ring.backpressure_drops, 1)

    def test_rejects_oversized_payload(self):
        ring = ZeroCopyRingBuffer(capacity=4, slot_bytes=16)
        with self.assertRaises(ValueError):
            ring.enqueue(b"X" * 17)

    def test_crc32c_bitflip_detection(self):
        ring = ZeroCopyRingBuffer(capacity=4, slot_bytes=64)
        slot = ring.enqueue(b"LIDAR-FRAME-OK")
        ring.inject_bitflip_for_test(slot.seq)
        with self.assertRaises(ValueError):
            ring.dequeue(verify_crc=True)
        self.assertEqual(ring.crc_failures, 1)

    def test_empty_dequeue_raises(self):
        ring = ZeroCopyRingBuffer(capacity=4, slot_bytes=64)
        with self.assertRaises(IndexError):
            ring.dequeue()


class TestShmHandleAuthority(unittest.TestCase):
    def test_mint_and_open_by_authorized_pid(self):
        auth = ShmHandleAuthority()
        tok = auth.create_handle(ring_id=1, target_pid=4201, perms=PERM_READ)
        rec = auth.open_handle(tok, caller_pid=4201, requested_perms=PERM_READ)
        self.assertEqual(rec.ring_id, 1)
        self.assertTrue(rec.consumed)

    def test_rogue_pid_rejected_eacces(self):
        auth = ShmHandleAuthority()
        tok = auth.create_handle(ring_id=1, target_pid=4201, perms=PERM_READ)
        with self.assertRaises(PermissionError):
            auth.open_handle(tok, caller_pid=9999, requested_perms=PERM_READ)
        self.assertEqual(auth.denied_attempts, 1)

    def test_single_use_handle_cannot_be_replayed(self):
        auth = ShmHandleAuthority()
        tok = auth.create_handle(ring_id=2, target_pid=5001, perms=PERM_READ | PERM_WRITE)
        auth.open_handle(tok, caller_pid=5001, requested_perms=PERM_READ)
        with self.assertRaises(PermissionError):
            auth.open_handle(tok, caller_pid=5001, requested_perms=PERM_READ)

    def test_revoked_handle_rejected(self):
        auth = ShmHandleAuthority()
        tok = auth.create_handle(ring_id=3, target_pid=5002, perms=PERM_READ)
        auth.revoke_handle(tok)
        with self.assertRaises(PermissionError):
            auth.open_handle(tok, caller_pid=5002, requested_perms=PERM_READ)

    def test_readonly_handle_rejects_write_mapping(self):
        auth = ShmHandleAuthority()
        tok = auth.create_handle(ring_id=4, target_pid=5003, perms=PERM_READ)
        with self.assertRaises(PermissionError):
            auth.open_handle(tok, caller_pid=5003, requested_perms=PERM_READ | PERM_WRITE)


class TestProcMgrSandboxAndBenchmarks(unittest.TestCase):
    def test_procmgr_ability_drop_and_lock_immutability(self):
        sb = ProcMgrAbilitySandbox()
        abilities = sb.apply_zcbus_least_privilege_lock()
        self.assertTrue(sb.locked)
        self.assertTrue(abilities["PROCMGR_AID_MEM_LOCK"])
        self.assertTrue(abilities["PROCMGR_AID_PATHSPACE"])
        self.assertFalse(abilities["PROCMGR_AID_SPAWN_SETUID"])
        self.assertFalse(abilities["PROCMGR_AID_FORK"])
        with self.assertRaises(PermissionError):
            sb.set_ability("PROCMGR_AID_REBOOT", True)

    def test_benchmark_payloads_and_p99_reduction(self):
        rows = run_deterministic_benchmarks()
        self.assertEqual(len(rows), len(BENCHMARK_PAYLOADS))
        last_4mb = rows[-1]
        self.assertEqual(last_4mb["label"], "4 MB")
        self.assertGreaterEqual(last_4mb["p99_reduction_vs_copy_pct"], 98.0)
        self.assertEqual(last_4mb["qnxresmgr_zerocopy"]["copies"], 0)
        self.assertEqual(last_4mb["copy_msgsend"]["copies"], 2)

    def test_zerocopy_beats_copy_and_mutex_at_4mb(self):
        rows = run_deterministic_benchmarks()
        row = rows[-1]
        self.assertLess(row["qnxresmgr_zerocopy"]["p99_us"], row["named_shm_mutex"]["p99_us"])
        self.assertLess(row["qnxresmgr_zerocopy"]["p99_us"], row["copy_msgsend"]["p99_us"])

    def test_c11_qnx_api_contract_complete(self):
        ok, missing = verify_c11_qnx_contracts(ROOT)
        self.assertTrue(ok, f"Missing QNX 8.0 primitives: {missing}")

    def test_cli_bench_writes_valid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_file = Path(tmp) / "bench.json"
            proc = subprocess.run(
                [sys.executable, str(ROOT / "src" / "cli_bench.py"), "--out", str(out_file)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertIn("C11=True", proc.stdout)
            data = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(data["device"], "/dev/zcbus0")
            self.assertTrue(data["sandbox_locked"])
            self.assertEqual(len(data["benchmarks"]), 5)


if __name__ == "__main__":
    unittest.main()
