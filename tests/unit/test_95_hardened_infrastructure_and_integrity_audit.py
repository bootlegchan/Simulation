
import io
import json
import sys
import unittest
from pathlib import Path
from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.core.events import EventBus, DomainEvent
from src.core.logging_config import SimulationLogManager, LogMode, LogChannel
from src.configuration.settings import SettingsRegistry
from src.society.arbitration_disputes import ArbitrationDisputeEngine, LawsuitRecord, LawsuitStatus
from src.core.tiered_storage import TieredHistoryBuffer

class TestHardenedInfrastructureAndIntegrityAudit(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)

    def test_01_courtroom_canonical_docket_history_and_connector_resolution(self):

        court = self.engine.context.get_service("arbitration_dispute_engine")
        self.assertIsNotNone(court)
        self.assertTrue(hasattr(court, "docket_history"))
        self.assertIsInstance(court.docket_history, TieredHistoryBuffer)

        rec = LawsuitRecord(
            suit_id="suit_test_01",
            lawsuit_type="commercial_fraud",
            plaintiff_id="npc_aldous",
            defendant_id="npc_tobias",
            evidence_score=65.0,
            filing_fee_paid=5.0,
            status=LawsuitStatus.CONVICTED,
            created_tick=100,
            resolved_tick=120,
            verdict_summary="Defendant found guilty of commercial fraud; fined 15.0g"
        )
        court.docket_history.append(rec)

        conn = self.engine.get_connector()
        resolved = conn.get_resolved_lawsuits()
        self.assertEqual(len(resolved), 1)
        self.assertEqual(resolved[0]["suit_id"], "suit_test_01")
        self.assertEqual(resolved[0]["status"], "CONVICTED")

        docket = conn.get_justice_docket_detailed()
        self.assertEqual(len(docket), 1)
        self.assertEqual(docket[0]["plaintiff_name"], "Aldous Miller")

    def test_02_event_bus_teardown_and_subscriber_resilience(self):

        bus = EventBus()
        calls = []

        def failing_sub(e):
            raise RuntimeError("Subscriber explosion!")

        def healthy_sub(e):
            calls.append(e.event_type)

        bus.subscribe("test_event", failing_sub)
        bus.subscribe("test_event", healthy_sub)

        bus.publish(DomainEvent("test_event", tick=1, source_id="src"))
        self.assertEqual(len(calls), 1)

        bus.clear(clear_subscribers=True)
        bus.publish(DomainEvent("test_event", tick=2, source_id="src"))
        self.assertEqual(len(calls), 1)

    def test_03_tiered_history_buffer_disk_spooling_and_bounded_ram(self):

        info_eng = self.engine.context.get_service("unified_information_engine")
        self.assertIsNotNone(info_eng)
        self.assertIsInstance(info_eng.item_history, TieredHistoryBuffer)
        info_eng.item_history.clear()

        for i in range(600):
            item = info_eng.publish_item(
                channel=info_eng.get_channel_config("GOSSIP_AND_RUMORS") or "GOSSIP_AND_RUMORS",
                topic="TEST",
                headline=f"Rumor {i}",
                content="test content",
                current_tick=i,
                custom_duration=1
            )
            item.expires_tick = i

        info_eng.process_lifecycle_and_ambient_diffusion(self.engine.context, current_tick=1000)

        self.assertLessEqual(len(info_eng.item_history), 400)

        self.assertEqual(info_eng.item_history.total_count, 600)

        self.assertTrue(info_eng.item_history.file_path.exists())
        self.assertGreater(info_eng.item_history.total_flushed_to_disk, 0)

        early_items = info_eng.item_history.query(min_tick=0, max_tick=50, limit=10)
        self.assertGreaterEqual(len(early_items), 1)
        self.assertIn("Rumor", early_items[0]["headline"])

        sc_eng = self.engine.context.get_service("supply_chain_engine")
        self.assertIsNotNone(sc_eng)
        self.assertIsInstance(sc_eng.production_history, TieredHistoryBuffer)
        sc_eng.production_history.clear()

        from src.economy.supply_chain import ProductionRecord
        for i in range(800):
            sc_eng.production_history.append(ProductionRecord(
                recipe_id="test_bake", artisan_id="npc1", artisan_name="Greta",
                location_id="room_bakery", inputs_consumed={"flour": 1.0}, outputs_produced={"food_bread": 1.0},
                quality_score=60.0, tick=i
            ))

        self.assertLessEqual(len(sc_eng.production_history), 500)
        self.assertEqual(sc_eng.production_history.total_count, 800)
        self.assertTrue(sc_eng.production_history.file_path.exists())
        self.assertGreater(sc_eng.production_history.total_flushed_to_disk, 0)

    def test_04_settings_registry_thread_safety_and_sorted_files(self):

        import threading
        instances = []

        def get_inst():
            instances.append(SettingsRegistry.get_instance())

        threads = [threading.Thread(target=get_inst) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(len(instances), 10)
        first = instances[0]
        for inst in instances[1:]:
            self.assertIs(inst, first)

        reg = SettingsRegistry.get_instance()
        reg.reload_all()
        files = [f.stem for f in sorted(reg.settings_dir.glob("*.json"))]
        manifest_names = list(reg.get_all_manifests().keys())
        self.assertEqual(manifest_names, files)

    def test_05_declarative_social_opinion_weights_override(self):

        aldous = self.engine.npcs["npc_aldous"]
        greta = self.engine.npcs["npc_greta"]

        op_eng = self.engine.context.get_service("directional_opinion_engine")
        self.assertIsNotNone(op_eng)

        init_aff = op_eng.calculate_baseline_affinity(aldous.id, greta.id, context=self.engine.context)

        orig_cfg = SettingsRegistry.get_instance().get("social_opinions")
        new_cfg = json.loads(json.dumps(orig_cfg))
        new_cfg["social_opinions"]["affinity_weights"]["base_constant"] = 45.0
        SettingsRegistry.get_instance().set_override("social_opinions", new_cfg)

        try:
            overridden_aff = op_eng.calculate_baseline_affinity(aldous.id, greta.id, context=self.engine.context)
            self.assertGreater(overridden_aff, init_aff)
        finally:
            SettingsRegistry.get_instance().set_override("social_opinions", orig_cfg)

    def test_06_structured_json_console_logging(self):

        log_mgr = SimulationLogManager.get_global_instance()
        log_mgr.configure(mode=LogMode.CONSOLE, channels=[LogChannel.CONSOLE])

        captured = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = captured
        try:
            log_mgr.log_console("Test structured message")
        finally:
            sys.stdout = old_stdout

        output = captured.getvalue().strip()
        self.assertTrue(output.startswith("{"))
        data = json.loads(output)
        self.assertEqual(data["channel"], "CONSOLE")
        self.assertEqual(data["message"], "Test structured message")
        self.assertIn("timestamp", data)

if __name__ == "__main__":
    unittest.main()
