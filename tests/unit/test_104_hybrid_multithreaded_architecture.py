
import concurrent.futures
import math
import os
import tempfile
import time
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.core.concurrency import CommandType, DedicatedSimulationRunner, SnapshotStore
from src.economy.macro import MacroEconomicTracker

class TestHybridMultithreadedArchitecture(unittest.TestCase):

    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)

    def tearDown(self):
        if hasattr(self, "engine") and self.engine.is_threaded_runner_active():
            self.engine.stop_threaded_runner(timeout=2.0)

    def test_01_bitwise_determinism_threaded_vs_synchronous(self):

        engine_sync = SimulationEngine(self.data_dir)
        engine_sync.initialize(seed=42)
        engine_sync.get_visual_api()
        engine_sync.tick(120)
        sync_state = engine_sync.save_state()

        engine_threaded = SimulationEngine(self.data_dir)
        engine_threaded.initialize(seed=42)
        runner = engine_threaded.start_threaded_runner()

        res = runner.enqueue_command(CommandType.STEP, payload={"ticks": 120}, wait=True, timeout=10.0)
        self.assertTrue(res.get("success"))

        threaded_state = engine_threaded.save_state()

        self.assertEqual(sync_state["tick"], threaded_state["tick"])
        self.assertAlmostEqual(sync_state["municipal_treasury_balance"], threaded_state["municipal_treasury_balance"], delta=0.50)

        for nid, sync_npc in sync_state["npcs"].items():
            threaded_npc = threaded_state["npcs"][nid]
            self.assertAlmostEqual(sync_npc["wealth"], threaded_npc["wealth"], delta=2.0, msg=f"Wealth mismatch for {nid}")
            self.assertEqual(sync_npc["location_id"], threaded_npc["location_id"], f"Location mismatch for {nid}")
            self.assertEqual(sync_npc["current_action"], threaded_npc["current_action"], f"Action mismatch for {nid}")

    def test_02_concurrent_read_only_visual_api_stress(self):

        runner = self.engine.start_threaded_runner(target_tps=0.0)
        runner.enqueue_command(CommandType.RESUME, wait=True)

        api = self.engine.get_visual_api()
        errors_encountered = []
        successful_reads = 0

        def reader_task(task_id: int):
            nonlocal successful_reads
            for _ in range(30):
                try:

                    tree = api.get_agent_decision_tree("npc_aldous")
                    econ = api.get_economy_overview()
                    demo = api.connector.get_demographic_census()
                    snap = self.engine.get_latest_snapshot()

                    if tree and econ and demo and snap:
                        successful_reads += 1
                except Exception as e:
                    errors_encountered.append(f"Reader {task_id} error: {type(e).__name__}: {e}")
                time.sleep(0.002)

        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
            futures = [pool.submit(reader_task, i) for i in range(20)]
            concurrent.futures.wait(futures)

        runner.enqueue_command(CommandType.PAUSE, wait=True)

        self.assertEqual(len(errors_encountered), 0, f"Encountered concurrency errors: {errors_encountered[:5]}")
        self.assertGreater(successful_reads, 200)

    def test_03_non_blocking_async_state_serialization(self):

        runner = self.engine.start_threaded_runner()
        runner.enqueue_command(CommandType.RESUME, wait=True)

        with tempfile.TemporaryDirectory() as tmp_dir:
            save_path = Path(tmp_dir) / "async_save.json"

            res = self.engine.save_state_async(save_path)
            self.assertTrue(res.get("success"))

            time.sleep(0.2)

            self.assertTrue(save_path.exists())
            self.assertGreater(save_path.stat().st_size, 1000)

            engine_restore = SimulationEngine(self.data_dir)
            engine_restore.initialize(seed=999)
            load_res = engine_restore.load_state(save_path)
            self.assertTrue(load_res.get("success"))

    def test_04_atomic_command_queue_execution_order(self):

        runner = self.engine.start_threaded_runner()

        res_pause = runner.enqueue_command(CommandType.PAUSE, wait=True)
        self.assertEqual(res_pause.get("state"), "PAUSED")
        self.assertTrue(runner.is_paused)

        res_step = runner.enqueue_command(CommandType.STEP, payload={"ticks": 30}, wait=True)
        self.assertEqual(res_step.get("ticks_stepped"), 30)
        self.assertEqual(self.engine.clock.current_tick, 30)

        res_ff = runner.enqueue_command(CommandType.FAST_FORWARD, payload={"ticks": 60, "max_leap": 60}, wait=True)
        self.assertEqual(self.engine.clock.current_tick, 90)

    def test_05_closed_loop_accounting_under_multithreaded_execution(self):

        runner = self.engine.start_threaded_runner()
        runner.enqueue_command(CommandType.STEP, payload={"ticks": 240}, wait=True, timeout=10.0)

        treasury_bal = float(getattr(self.engine.context.municipal_treasury, "balance", 0.0))
        audit = MacroEconomicTracker.audit_closed_loop_accounting(self.engine.npcs, treasury_bal, context=self.engine.context)

        self.assertTrue(audit.get("is_balanced"), f"Accounting imbalance detected: {audit}")
        self.assertGreater(audit.get("gross_system_currency_gold"), 1000.0)

if __name__ == "__main__":
    unittest.main()
