
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.behaviours.actions import ActionRegistry

class TestAdventurerDungeonAndServiceEconomy(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)
        self.engine.start()

    def test_01_dungeon_delve_risk_and_loot_extraction(self):

        adventurer = self.engine.npcs["npc_citizen_35"]
        adventurer.occupation = "Dungeon Adventurer"
        init_wealth = adventurer.wealth
        init_stress = adventurer.get_feeling("stress")

        res = ActionRegistry.dungeon_delve(adventurer, self.engine.context)
        self.assertTrue(res["success"])
        self.assertGreaterEqual(len(res["extracted_artifacts"]), 1)
        self.assertGreater(res["stress_spike"], 20.0)

        self.assertEqual(adventurer.wealth, init_wealth)

        self.assertGreater(adventurer.get_feeling("stress"), init_stress)

        merchant = self.engine.npcs["npc_beatrice"]
        merchant.wealth = 100.0
        sell_res = ActionRegistry.sell_dungeon_artifacts(adventurer, buyer=merchant, context=self.engine.context)
        self.assertTrue(sell_res["success"])
        self.assertGreater(adventurer.wealth, init_wealth)
        self.assertLess(merchant.wealth, 100.0)

    def test_02_stress_service_surge_and_intimacy_stress_relief(self):

        adventurer = self.engine.npcs["npc_aldous"]
        partner = self.engine.npcs.get("npc_citizen_02") or self.engine.npcs["npc_greta"]
        adventurer.social_profile["spouse_id"] = partner.id
        partner.social_profile["spouse_id"] = adventurer.id
        adventurer.location_id = "room_farmhouse_bedroom"
        partner.location_id = "room_farmhouse_bedroom"

        rom_eng = self.engine.context.get_service("affinity_link_engine")
        bond = rom_eng.get_or_create_bond(adventurer.id, partner.id)
        bond.affinity_metric_a = 80.0
        bond.trust = 80.0

        adventurer.adjust_feeling("stress", 50.0)

        res = ActionRegistry.execute_private_interaction_channel_b(adventurer, partner, current_tick=100, context=self.engine.context)
        self.assertTrue(res["success"])

        self.assertLess(adventurer.get_feeling("stress"), 50.0)

    def test_03_closed_loop_currency_conservation_during_dungeon_trades(self):

        adventurer = self.engine.npcs["npc_citizen_35"]
        adventurer.occupation = "Dungeon Adventurer"
        merchant = self.engine.npcs["npc_beatrice"]
        merchant.wealth = 100.0

        init_tot_gold = sum(n.wealth for n in self.engine.npcs.values()) + self.engine.context.municipal_treasury.balance

        res = ActionRegistry.dungeon_delve(adventurer, self.engine.context)

        delve_tot_gold = sum(n.wealth for n in self.engine.npcs.values()) + self.engine.context.municipal_treasury.balance
        self.assertEqual(round(delve_tot_gold, 2), round(init_tot_gold, 2))

        sell_res = ActionRegistry.sell_dungeon_artifacts(adventurer, buyer=merchant, context=self.engine.context)
        self.assertTrue(sell_res["success"])

        final_tot_gold = sum(n.wealth for n in self.engine.npcs.values()) + self.engine.context.municipal_treasury.balance
        self.assertEqual(round(final_tot_gold, 2), round(init_tot_gold, 2))

if __name__ == "__main__":
    unittest.main()
