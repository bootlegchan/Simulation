
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.society.civic import CivicElectionEngine
from src.society.factions import FactionPoliticalEngine
from src.economy.supply_chain import CommoditySupplyChainEngine

class TestCivicElectionsAndGuildCartels(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)
        self.engine.start()

        self.elec_eng: CivicElectionEngine = self.engine.context.get_service("civic_election_engine")
        self.fact_eng: FactionPoliticalEngine = self.engine.context.get_service("faction_political_engine")
        self.sc_eng: CommoditySupplyChainEngine = self.engine.context.get_service("supply_chain_engine")

    def test_01_democratic_civic_elections_execution(self):

        self.assertIsNotNone(self.elec_eng)
        self.elec_eng.clear()

        results = self.elec_eng.evaluate_periodic_elections(self.engine.context, current_tick=43200)
        self.assertEqual(len(results), 2)

        mayor_res = [r for r in results if r["office_id"] == "office_mayor"][0]
        magistrate_res = [r for r in results if r["office_id"] == "office_magistrate"][0]

        self.assertGreater(mayor_res["votes_received"], 0)
        self.assertGreater(magistrate_res["votes_received"], 0)
        self.assertNotEqual(mayor_res["winner_id"], magistrate_res["winner_id"])

        mayor_npc = self.engine.context.npcs[mayor_res["winner_id"]]
        magistrate_npc = self.engine.context.npcs[magistrate_res["winner_id"]]

        self.assertEqual(mayor_npc.occupation, "Mayor")
        self.assertEqual(magistrate_npc.occupation, "Magistrate")

        self.assertIn("CIVIC_ELECTION_VICTORY", [log["category"] for log in mayor_npc.biographical_log])

    def test_02_merchant_guild_cartel_price_floors_and_antitrust_friction(self):

        self.assertIsNotNone(self.sc_eng)
        self.sc_eng.cartel_price_floors.clear()

        self.sc_eng.add_stock("food_bread", 100.0)
        base_price_bread = self.sc_eng.calculate_market_price("food_bread")

        cartel_res = self.sc_eng.evaluate_guild_cartel_assembly(self.engine.context, current_tick=20160)
        self.assertIsNotNone(cartel_res)
        self.assertTrue(cartel_res["success"])
        self.assertIn("food_bread", self.sc_eng.cartel_price_floors)

        cartel_price_bread = self.sc_eng.calculate_market_price("food_bread")
        self.assertGreater(cartel_price_bread, base_price_bread)

        pop_factions = [f for f in self.fact_eng.factions.values() if f.agenda in ("AGRARIAN_PROTECTIONISM", "MORAL_ORTHODOXY_AND_RELIEF")]
        self.assertGreater(len(pop_factions), 0)
        grievance_with_cartel = self.fact_eng.calculate_faction_grievance(pop_factions[0], self.engine.context)
        self.assertGreaterEqual(grievance_with_cartel, 20.0)

if __name__ == "__main__":
    unittest.main()
