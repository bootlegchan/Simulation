
import unittest
import time
from pathlib import Path
from typing import Any, Dict

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.society.factions import FactionPoliticalEngine, Faction
from src.economy.supply_chain import CommoditySupplyChainEngine
from src.core.tiered_storage import TieredHistoryBuffer
from src.society.social_opinions import DirectionalOpinionEngine, OpinionAdjacencyMap
from src.entities.daily_life_rhythms import DynamicDailyRhythmEngine
from src.entities.npc import NPC

class TestDeepSubsystemInteractionsAndExpansionAudit(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)

    def test_01_dynamic_scarcity_elevates_faction_grievances(self):

        fact_eng = self.engine.context.get_service("faction_political_engine")
        sc_eng = self.engine.context.get_service("supply_chain_engine")

        self.assertIsNotNone(fact_eng)
        self.assertIsNotNone(sc_eng)

        faction = list(fact_eng.factions.values())[0]
        init_grievance = fact_eng.calculate_faction_grievance(faction, self.engine.context)

        sc_eng.commodity_stocks["food_bread"] = 0.0
        sc_eng.commodity_stocks["raw_wheat"] = 0.0
        sc_eng.commodity_stocks["flour"] = 0.0

        elevated_grievance = fact_eng.calculate_faction_grievance(faction, self.engine.context)
        self.assertGreater(elevated_grievance, init_grievance)

    def test_02_async_tiered_storage_spooling_and_drain(self):

        buffer = TieredHistoryBuffer[Dict[str, Any]](
            domain_name="test_async_spool",
            hot_limit=10,
            flush_batch_size=5,
            async_spooling=True
        )
        buffer.clear()

        for i in range(20):
            buffer.append({"tick": i, "val": f"data_{i}"})

        buffer.drain()
        self.assertGreater(buffer.total_flushed_to_disk, 0)
        self.assertTrue(buffer.file_path.exists())

        res = buffer.query(limit=30)
        self.assertEqual(len(res), 20)
        buffer.clear()

    def test_03_opinion_adjacency_map_direct_access(self):

        op_eng = DirectionalOpinionEngine()
        op_eng.opinions.clear()

        op_eng.opinions["npc_aldous_npc_greta"] = 85.0
        op_eng.opinions["npc_aldous_npc_tobias"] = -30.0

        outbound = op_eng.get_opinions_from("npc_aldous")
        self.assertEqual(len(outbound), 2)
        self.assertEqual(outbound["npc_greta"], 85.0)
        self.assertEqual(outbound["npc_tobias"], -30.0)

    def test_04_sleep_memory_consolidation_and_noise_pruning(self):

        rhythm_eng = DynamicDailyRhythmEngine()
        aldous = self.engine.npcs["npc_aldous"]

        ep_eng = self.engine.context.get_service("epistemic_engine")
        self.assertIsNotNone(ep_eng)

        atom_emo = ep_eng.create_atom(title="Trauma", content="Fire", emotional_relevance=2.0)
        ep_eng.impart_knowledge(aldous, atom_emo, current_tick=100, salience=0.80)

        atom_noise = ep_eng.create_atom(title="Perceptual Noise", content="Saw leaf", emotional_relevance=0.5)
        ep_eng.impart_knowledge(aldous, atom_noise, current_tick=100, salience=0.05)

        rhythm_eng.process_sleep_memory_consolidation(aldous, tick=500, context=self.engine.context)

        traces = ep_eng.npc_memories.get(aldous.id, {})

        self.assertIn(atom_emo.atom_id, traces)
        self.assertGreaterEqual(traces[atom_emo.atom_id].repetition_count, 1)

        if atom_noise.atom_id in traces:
            self.assertEqual(traces[atom_noise.atom_id].salience, 0.0)

    def test_05_bounded_gossip_exchange(self):

        info_eng = self.engine.context.get_service("unified_information_engine")
        self.assertIsNotNone(info_eng)

        plaza_npcs = list(self.engine.npcs.values())[:24]
        for npc in plaza_npcs:
            npc.location_id = "room_village_square"

        init_rumors = info_eng.total_rumors_diffused
        info_eng.process_lifecycle_and_ambient_diffusion(self.engine.context, current_tick=1000)

        diff = info_eng.total_rumors_diffused - init_rumors

        self.assertLessEqual(diff, 20)

if __name__ == "__main__":
    unittest.main()
