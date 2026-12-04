
import unittest
from pathlib import Path
from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.society.culture_and_memetics import CultureAndMemeticsEngine, AgentMemeAdoption
from src.behaviours.actions import ActionRegistry

class TestMemeticDisseminationAndOvertonWindow(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)

    def test_01_memetic_engine_initialization_and_specs(self):

        cul_eng = self.engine.context.get_service("culture_and_memetics_engine")
        self.assertIsNotNone(cul_eng)
        self.assertIn("MEME_LIBERAL_SEXUALITY", cul_eng.memes)
        self.assertIn("MEME_ASCETIC_CHASTITY", cul_eng.memes)

        meme = cul_eng.memes["MEME_LIBERAL_SEXUALITY"]
        self.assertEqual(meme.domain, "SEXUALITY")
        self.assertIn("taboo_sexuality_friction", meme.target_nurture_shifts)

    def test_02_persuasion_math_and_trait_resonance(self):

        cul_eng = self.engine.context.get_service("culture_and_memetics_engine")
        preacher = self.engine.npcs["npc_barnaby_priest"]
        commoner = self.engine.npcs["npc_aldous"]

        commoner.personality["openness"] = 0.90
        p_weight_open = cul_eng.calculate_persuasion_weight(preacher, commoner, "MEME_LIBERAL_SEXUALITY", context=self.engine.context)

        commoner.personality["openness"] = 0.10
        p_weight_closed = cul_eng.calculate_persuasion_weight(preacher, commoner, "MEME_LIBERAL_SEXUALITY", context=self.engine.context)

        self.assertGreater(p_weight_open, p_weight_closed)

    def test_03_public_oration_sermon_broadcasting(self):

        preacher = self.engine.npcs["npc_barnaby_priest"]
        preacher.location_id = "room_village_square"

        res = ActionRegistry.deliver_public_oration_or_sermon(preacher, "MEME_LIBERAL_SEXUALITY", context=self.engine.context)
        self.assertTrue(res["success"])
        self.assertGreater(res["listeners_count"], 0)

        cul_eng = self.engine.context.get_service("culture_and_memetics_engine")
        self.assertGreater(cul_eng.total_orations_count, 0)

    def test_04_individual_nurture_adaptation(self):

        cul_eng = self.engine.context.get_service("culture_and_memetics_engine")
        preacher = self.engine.npcs["npc_barnaby_priest"]
        listener = self.engine.npcs["npc_aldous"]

        initial_nurture = dict(cul_eng.get_or_create_nurture_profile(listener.id))

        for _ in range(5):
            cul_eng.process_meme_exposure(preacher, listener, "MEME_LIBERAL_SEXUALITY", context=self.engine.context, tick=100)

        updated_nurture = cul_eng.get_or_create_nurture_profile(listener.id)

        self.assertLess(updated_nurture["taboo_sexuality_friction"], initial_nurture["taboo_sexuality_friction"])
        self.assertGreater(updated_nurture["intimacy_openness"], initial_nurture["intimacy_openness"])

    def test_05_community_overton_window_shift_and_scandal_discount(self):

        cul_eng = self.engine.context.get_service("culture_and_memetics_engine")
        preacher = self.engine.npcs["npc_barnaby_priest"]

        for npc in self.engine.npcs.values():
            adoption = cul_eng.get_agent_adoption(npc.id, "MEME_LIBERAL_SEXUALITY")
            adoption.acceptance_score = 0.85
            adoption.has_adopted = True

        cul_eng.update_community_overton_window(self.engine.context, tick=200)

        consensus = cul_eng.community_consensus.get("MEME_LIBERAL_SEXUALITY", 0.0)
        self.assertEqual(consensus, 0.85)

        self.assertEqual(cul_eng.overton_mainstream.get("SEXUALITY"), "MEME_LIBERAL_SEXUALITY")

        scandal_discount = cul_eng.get_overton_scandal_discount("SEXUALITY")
        self.assertLess(scandal_discount, 0.50)

if __name__ == "__main__":
    unittest.main()
