
import os
import tempfile
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine

class TestCausalDecisionAPIAndStateSerialization(unittest.TestCase):

    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)
        self.engine.start()

    def test_01_read_only_causal_decision_explanation_tree(self):

        aldous = self.engine.npcs["npc_aldous"]
        init_needs = dict(aldous.needs)
        init_feelings = dict(aldous.feelings)

        tree = self.engine.get_agent_decision_tree(aldous.id)

        self.assertEqual(tree["npc_id"], aldous.id)
        self.assertEqual(tree["npc_name"], aldous.name)
        self.assertIn("top_chosen_drive", tree)
        self.assertIn("softmax_decision_probabilities", tree)
        self.assertIn("evaluated_drive_utilities", tree)
        self.assertIn("attentional_mindspace", tree)
        self.assertTrue(tree["is_read_only"])

        self.assertEqual(aldous.needs, init_needs)
        self.assertEqual(aldous.feelings, init_feelings)

    def test_02_full_state_serialization_and_deserialization(self):

        self.engine.tick(120)

        with tempfile.TemporaryDirectory() as tmpdir:
            save_path = Path(tmpdir) / "test_save.json"
            res_save = self.engine.save_state(save_path)
            self.assertTrue(res_save["success"])
            self.assertTrue(save_path.exists())

            saved_tick = self.engine.clock.current_tick
            saved_treasury = self.engine.context.municipal_treasury.balance

            self.engine.tick(100)
            self.assertNotEqual(self.engine.clock.current_tick, saved_tick)

            res_load = self.engine.load_state(save_path)
            self.assertTrue(res_load["success"])
            self.assertEqual(self.engine.clock.current_tick, saved_tick)
            self.assertEqual(self.engine.context.municipal_treasury.balance, saved_treasury)

    def test_03_direct_schema_validation(self):

        ser = self.engine.serializer if hasattr(self.engine, "serializer") else None
        if ser:
            self.assertEqual(ser.CURRENT_SCHEMA_VERSION, "2.0.0")

if __name__ == "__main__":
    unittest.main()
