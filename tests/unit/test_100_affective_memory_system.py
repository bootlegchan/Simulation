import unittest
from pathlib import Path
import sys

backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))

from src.simulation.engine import SimulationEngine
from src.entities.affective_state import AffectiveState
from src.society.cognitive_appraisal import CognitiveAppraisalEngine
from src.society.somatic_memory import SomaticMemoryEngine
from src.ai.attentional_mindspace import AttentionalMindspaceEngine
from src.ai.utility import UtilityEvaluator

class TestAffectiveAndSomaticMemorySystem(unittest.TestCase):

    def setUp(self):
        self.data_dir = backend_dir / "data"
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42, stochastic=False, scenario_filename="oakwood_baseline.json")

    def test_01_pad_mood_vector_and_decay(self):

        aff = AffectiveState("npc_aldous", extraversion=0.8, agreeableness=0.7, neuroticism=0.2)

        self.assertGreater(aff.pleasure, 0.0)
        self.assertGreater(aff.dominance, 0.0)

        aff.add_fleeting_spike("VICTORY_BOOST", intensity=90.0, pad_impact=(0.8, 0.5, 0.8), current_tick=100)
        self.assertEqual(len(aff.active_spikes), 1)
        self.assertEqual(aff.get_emergent_label(), "JOYFUL_EXUBERANCE")

        aff.apply_decay(current_tick=3000)
        self.assertEqual(len(aff.active_spikes), 0)

    def test_02_cognitive_appraisal_engine_occ(self):

        aldous = self.engine.npcs["npc_aldous"]
        silas = self.engine.npcs["npc_silas"]

        app_eng = CognitiveAppraisalEngine.get_instance()
        res = app_eng.appraise_event(
            agent=aldous,
            event_type="EXTORTION_DEMAND",
            actor=silas,
            goal_impact=-0.9,
            moral_impact=-0.8,
            tick=100
        )

        self.assertLess(res.delta_pad[0], 0.0)
        self.assertGreater(res.delta_pad[1], 0.0)
        self.assertEqual(res.emergent_emotion, "HELPLESS_FEAR")
        self.assertLess(aldous.affective_state.pleasure, 0.0)
        self.assertLess(aldous.affective_state.dominance, 0.0)

    def test_03_damasio_somatic_marker_utility_bias(self):

        som_eng = SomaticMemoryEngine.get_instance()
        aldous = self.engine.npcs["npc_aldous"]

        som_eng.register_somatic_marker(
            agent_id=aldous.id,
            entity_id="room_tavern_bedroom",
            pad_valence=(-0.85, 0.70, -0.90),
            association_type="LOCATION",
            tick=100
        )

        bias = som_eng.calculate_somatic_utility_bias(aldous, "room_tavern_bedroom")
        self.assertLess(bias, -20.0)

        drives = UtilityEvaluator.evaluate_drives(
            needs={"hunger": 20, "energy": 80},
            personality={"conscientiousness": 0.8},
            npc=aldous,
            target_entity_id="room_tavern_bedroom"
        )
        self.assertLess(drives["work_production"], 20.0)

    def test_04_mood_congruent_mindspace_retrieval(self):

        aldous = self.engine.npcs["npc_aldous"]
        aldous.affective_state = AffectiveState(aldous.id, pleasure=-0.7, arousal=0.8, dominance=-0.8)

        som_eng = SomaticMemoryEngine.get_instance()
        som_eng.register_somatic_marker(aldous.id, "npc_silas", (-0.9, 0.8, -0.9), association_type="PEER", tick=100)

        ams_eng = AttentionalMindspaceEngine.get_instance()
        ams_eng.evaluate_attentional_mindspace(aldous, self.engine.context, current_tick=100)

        spotlight = aldous.active_thoughts
        self.assertTrue(any(t["domain"] in ("ANXIETY_AND_GRUDGE", "SOMATIC_MEMORY") for t in spotlight))

if __name__ == "__main__":
    unittest.main()
