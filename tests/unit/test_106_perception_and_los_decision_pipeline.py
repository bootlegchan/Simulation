
import unittest
from pathlib import Path
from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.core.spatial_kinematics import SpatialKinematicsEngine, Vector3D
from src.society.subjective_perception import SubjectivePerceptionEngine
from src.world.field_diffusion import FieldDiffusionEngine

class TestPerceptionAndLoSDecisionPipeline(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)

    def test_01_fov_visual_cone_and_blind_spot(self):

        kin_eng = self.engine.context.get_service("spatial_kinematics_engine")
        self.assertIsNotNone(kin_eng)

        obs_pos = Vector3D(100.0, 100.0, 0.0)
        heading_north = 0.0

        target_north = Vector3D(100.0, 115.0, 0.0)
        los_front = kin_eng.calculate_line_of_sight(obs_pos, target_north, observer_heading_deg=heading_north)
        self.assertTrue(los_front["has_line_of_sight"])
        self.assertFalse(los_front["in_blind_spot"])

        target_south = Vector3D(100.0, 85.0, 0.0)
        los_back = kin_eng.calculate_line_of_sight(obs_pos, target_south, observer_heading_deg=heading_north)
        self.assertFalse(los_back["has_line_of_sight"])
        self.assertTrue(los_back["in_blind_spot"])

        los_noisy = kin_eng.calculate_line_of_sight(obs_pos, target_south, observer_heading_deg=heading_north, is_making_acoustic_noise=True)
        self.assertTrue(los_noisy["has_line_of_sight"])

    def test_02_environmental_smoke_attenuation(self):

        kin_eng = self.engine.context.get_service("spatial_kinematics_engine")
        field_eng = self.engine.context.get_service("field_diffusion_engine")

        obs_pos = Vector3D(100.0, 100.0, 0.0)
        target_far = Vector3D(135.0, 100.0, 0.0)

        los_clear = kin_eng.calculate_line_of_sight(obs_pos, target_far, room_id="room_village_square", context=self.engine.context)
        self.assertTrue(los_clear["has_line_of_sight"])

        field_eng.emit_field("room_village_square", "smoke", 80.0, context=self.engine.context)
        los_smokey = kin_eng.calculate_line_of_sight(obs_pos, target_far, room_id="room_village_square", context=self.engine.context)
        self.assertFalse(los_smokey["has_line_of_sight"])
        self.assertGreater(los_smokey["smoke_intensity"], 0.0)

    def test_03_selective_visual_attention_budgeting(self):

        subj_eng = SubjectivePerceptionEngine.get_instance()
        observer = self.engine.npcs["npc_devon"]
        observer.location_id = "room_village_square"

        occupants = [n for n in self.engine.npcs.values() if n.location_id == "room_village_square" and n.id != observer.id]
        self.assertGreater(len(occupants), 4)

        impressions = subj_eng.perceive_room_occupants_salient_budget(
            observer=observer,
            co_located_occupants=occupants,
            context=self.engine.context,
            max_scans=4,
            tick=100
        )
        self.assertLessEqual(len(impressions), 4)

    def test_04_forensic_witness_clue_atoms(self):

        subj_eng = SubjectivePerceptionEngine.get_instance()
        ep_eng = self.engine.context.get_service("epistemic_engine")

        observer = self.engine.npcs["npc_devon"]
        suspect = self.engine.npcs["npc_tobias"]
        observer.location_id = "room_village_square"
        suspect.location_id = "room_village_square"

        trace = subj_eng.log_witness_forensic_clue_atom(
            observer=observer,
            target=suspect,
            action_name="SHOPLIFTING_THEFT",
            context=self.engine.context,
            tick=100
        )
        self.assertIsNotNone(trace)
        self.assertIn("Forensic Witness Clue", trace.atom.title)
        self.assertEqual(trace.atom.payload.get("suspect_id"), suspect.id)

if __name__ == "__main__":
    unittest.main()
