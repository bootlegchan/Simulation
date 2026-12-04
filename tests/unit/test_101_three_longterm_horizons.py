
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.behaviours.actions import ActionRegistry
from src.society.religion_doctrine import ReligionDoctrineEngine, ReligiousSect
from src.world.ecosystem import EcosystemEngine
from src.economy.riverine_logistics import RiverineLogisticsEngine

class TestThreeLongtermHorizons(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)
        self.engine.start()

    def test_01_religion_doctrine_and_secret_cult_rites(self):

        rel_eng: ReligionDoctrineEngine = self.engine.context.get_service("religion_doctrine_engine")
        self.assertIsNotNone(rel_eng)

        rogue = self.engine.npcs["npc_tobias"]
        scavenger = self.engine.npcs["npc_citizen_35"]

        rel_eng.assign_sect(rogue.id, ReligiousSect.ECLIPSE_SECT)
        rel_eng.assign_sect(scavenger.id, ReligiousSect.ECLIPSE_SECT)
        self.assertEqual(rel_eng.get_sect(rogue.id), ReligiousSect.ECLIPSE_SECT)

        res = ActionRegistry.attend_secret_cult_meeting(rogue, self.engine.context)
        self.assertTrue(res["success"])
        self.assertEqual(res["action"], "SECRET_CULT_RITE")

    def test_02_ecosystem_forest_density_and_reforestation(self):

        eco_eng: EcosystemEngine = self.engine.context.get_service("ecosystem_engine")
        self.assertIsNotNone(eco_eng)

        init_density = eco_eng.forest_timber_density
        eco_eng.Deplete_forest(10.0)
        self.assertEqual(eco_eng.forest_timber_density, init_density - 10.0)

        planter = self.engine.npcs["npc_aldous"]
        new_density = ActionRegistry.reforest_timber(planter, self.engine.context)["new_forest_density"]
        self.assertGreater(new_density, init_density - 10.0)

    def test_03_riverine_logistics_fishing_watermill_and_barge_trade(self):

        riv_eng: RiverineLogisticsEngine = self.engine.context.get_service("riverine_logistics_engine")
        self.assertIsNotNone(riv_eng)

        fisherman = self.engine.npcs["npc_aldous"]
        fisherman.location_id = "room_river_quay"
        res_fish = ActionRegistry.catch_river_fish(fisherman, self.engine.context)
        self.assertTrue(res_fish["success"])

        miller = self.engine.npcs["npc_citizen_10"]
        miller.location_id = "room_watermill"
        sc_eng = self.engine.context.get_service("supply_chain_engine")
        sc_eng.add_stock("raw_wheat", 10.0)

        res_mill = ActionRegistry.execute_watermill_grind(miller, self.engine.context)
        self.assertTrue(res_mill["success"])
        self.assertEqual(res_mill["flour_qty"], 2.5)

if __name__ == "__main__":
    unittest.main()
