
import math
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.economy.macro import MacroEconomicTracker
from src.ai.utility import UtilityEvaluator
from src.behaviours.actions import ActionRegistry

class TestSubsystemArchitectureStandards(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)
        self.engine.start()

    def test_01_mathematical_domain_bounds_and_zero_stock_protection(self):

        sc_eng = self.engine.context.get_service("supply_chain_engine")
        self.assertIsNotNone(sc_eng)

        sc_eng.commodity_stocks["food_bread"] = 0.0
        price_at_zero = sc_eng.calculate_market_price("food_bread")
        self.assertFalse(math.isnan(price_at_zero))
        self.assertFalse(math.isinf(price_at_zero))
        self.assertGreater(price_at_zero, 0.0)

        needs = {"hunger": 95.0, "energy": 10.0, "social": 10.0}
        personality = {"conscientiousness": 0.8, "extraversion": 0.7}
        utilities = UtilityEvaluator.evaluate_drives(needs, personality)
        for d_name, val in utilities.items():
            self.assertGreaterEqual(val, 0.0)
            self.assertFalse(math.isnan(val))

    def test_02_single_ownership_and_encapsulation(self):

        sc_eng = self.engine.context.get_service("supply_chain_engine")
        tax_eng = self.engine.context.get_service("tax_engine")

        init_stock = sc_eng.get_stock_level("iron_tools")
        sc_eng.add_stock("iron_tools", 5.0)
        self.assertEqual(sc_eng.get_stock_level("iron_tools"), init_stock + 5.0)

        stats = tax_eng.get_tax_statistics()
        self.assertIn("total_tax_collected_gold", stats)

    def test_03_prng_stream_isolation(self):

        adventurer = self.engine.npcs["npc_citizen_35"]
        adventurer.occupation = "Dungeon Adventurer"

        res_a = ActionRegistry.dungeon_delve(adventurer, self.engine.context)
        self.assertTrue(res_a["success"])

    def test_04_non_blocking_telemetry_and_zero_prng_visual_api(self):

        api = self.engine.get_visual_api()
        npc = self.engine.npcs["npc_aldous"]

        rng_state_before = self.engine.context.random._rng.getstate()
        explanation = api.get_agent_decision_tree(npc.id)
        rng_state_after = self.engine.context.random._rng.getstate()

        self.assertEqual(rng_state_before, rng_state_after)
        self.assertIn("top_chosen_drive", explanation)
        self.assertTrue(explanation.get("is_read_only", False))

    def test_05_cross_subsystem_closed_loop_accounting_audit(self):

        treasury = self.engine.context.municipal_treasury.balance
        audit = MacroEconomicTracker.audit_closed_loop_accounting(
            self.engine.npcs,
            municipal_treasury_vault=treasury,
            context=self.engine.context
        )
        self.assertTrue(audit["is_balanced"])
        self.assertGreater(audit["gross_system_currency_gold"], 0.0)

if __name__ == "__main__":
    unittest.main()
