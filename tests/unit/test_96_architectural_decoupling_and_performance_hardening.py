
import time
import unittest
from pathlib import Path
from typing import Any, Dict

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.core.tiered_storage import TieredHistoryBuffer
from src.society.social_opinions import DirectionalOpinionEngine, OpinionAdjacencyMap
from src.entities.occupations import OccupationRegistry
from src.society.information_networks import UnifiedInformationEngine, InformationChannelType
from src.core.subsystem import SubsystemPipelineManager, ISimulationSubsystem, TickStage

class TestArchitecturalDecouplingAndPerformanceHardening(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)

    def test_01_occupations_dynamic_scenario_fallback(self):

        occ_reg = OccupationRegistry.get_instance()

        loc_oakwood = occ_reg.get_fallback_work_location("farmer", context=self.engine.context)
        self.assertIn("room_", loc_oakwood)
        self.assertTrue(self.engine.context.find_room_by_id(loc_oakwood) is not None)

        class MockIronreachContext:
            def find_room_by_id(self, r_id):
                return r_id == "room_harbor_quay"
            def get_central_public_room(self):
                return "room_harbor_quay"

        iron_ctx = MockIronreachContext()
        loc_iron = occ_reg.get_fallback_work_location("carpenter", context=iron_ctx)
        self.assertEqual(loc_iron, "room_harbor_quay")

    def test_02_async_tiered_storage_spooling_and_query_drain(self):

        buffer = TieredHistoryBuffer[Dict[str, Any]](
            domain_name="test_async_domain",
            hot_limit=10,
            flush_batch_size=5,
            async_spooling=True
        )
        buffer.clear()

        for i in range(25):
            buffer.append({"tick": i, "data": f"record_{i}"})

        self.assertLessEqual(len(buffer), 15)
        self.assertEqual(buffer.total_count, 25)

        results = buffer.query(limit=30)
        self.assertEqual(len(results), 25)
        self.assertEqual(results[0]["tick"], 0)
        self.assertEqual(results[-1]["tick"], 24)

        buffer.clear()

    def test_03_opinion_adjacency_map_o1_queries(self):

        op_eng = DirectionalOpinionEngine()
        op_eng.opinions.clear()

        op_eng.opinions["npc_aldous_npc_greta"] = 75.0
        op_eng.opinions["npc_aldous_npc_tobias"] = -40.0
        op_eng.opinions["npc_greta_npc_aldous"] = 80.0

        aldous_opinions = op_eng.get_opinions_from("npc_aldous")
        self.assertEqual(len(aldous_opinions), 2)
        self.assertEqual(aldous_opinions["npc_greta"], 75.0)
        self.assertEqual(aldous_opinions["npc_tobias"], -40.0)

        greta_opinions = op_eng.get_opinions_from("npc_greta")
        self.assertEqual(len(greta_opinions), 1)
        self.assertEqual(greta_opinions["npc_aldous"], 80.0)

        adj = op_eng.get_adjacency_map()
        self.assertIn("npc_aldous", adj)
        self.assertIn("npc_greta", adj)

    def test_04_staggered_daily_assessment_dispatch(self):

        cog_sub = self.engine.pipeline_manager.subsystems[1]
        self.assertEqual(cog_sub.subsystem_id, "subsystem_cognitive")

        self.engine.tick(60)

        aldous = self.engine.npcs["npc_aldous"]

        cog_sub._assess_agent_daily(aldous, self.engine.context, tick=60)
        self.assertEqual(getattr(aldous, "_last_daily_assessment_tick", None), 60)

        self.engine.tick(10)
        self.assertEqual(getattr(aldous, "_last_daily_assessment_tick", None), 60)

    def test_05_bounded_pairwise_gossip_in_crowded_rooms(self):

        info_eng = self.engine.context.get_service("unified_information_engine")
        self.assertIsNotNone(info_eng)

        tavern_npcs = list(self.engine.npcs.values())[:30]
        for npc in tavern_npcs:
            npc.location_id = "room_tavern"

        initial_rumors = info_eng.total_rumors_diffused

        info_eng.process_lifecycle_and_ambient_diffusion(self.engine.context, current_tick=100)

        diff = info_eng.total_rumors_diffused - initial_rumors
        self.assertLessEqual(diff, 20)

    def test_06_pipeline_manifest_dynamic_ioc_loading(self):

        mgr = SubsystemPipelineManager()
        self.assertEqual(len(mgr.subsystems), 0)

        loaded = mgr.load_pipeline_from_settings(self.engine.context)
        self.assertTrue(loaded)
        self.assertEqual(len(mgr.subsystems), 5)

        sub_ids = [s.subsystem_id for s in mgr.subsystems]
        self.assertIn("subsystem_environment_and_weather", sub_ids)
        self.assertIn("subsystem_cognitive", sub_ids)
        self.assertIn("subsystem_commodity_production", sub_ids)
        self.assertIn("subsystem_politics_and_justice", sub_ids)
        self.assertIn("subsystem_information_and_communication", sub_ids)

    def test_07_social_network_caching_and_invalidation(self):

        api = self.engine.get_visual_api()
        sn1 = api.get_citizen_social_network("npc_aldous")
        self.assertIn("nodes", sn1)
        self.assertIn("edges", sn1)

        sn2 = api.get_citizen_social_network("npc_aldous")
        self.assertEqual(sn1["total_connections"], sn2["total_connections"])
        self.assertEqual(len(sn1["nodes"]), len(sn2["nodes"]))

if __name__ == "__main__":
    unittest.main()
