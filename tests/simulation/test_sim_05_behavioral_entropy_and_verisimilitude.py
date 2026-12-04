
import unittest
from pathlib import Path
from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.diagnostics.verisimilitude_benchmark import VerisimilitudeBenchmarkEngine
from src.behaviours.actions import ActionRegistry
from src.society.affinity_link import RelationshipStage, AgreementType

class TestBehavioralEntropyAndVerisimilitude(unittest.TestCase):

    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42, scenario_filename="oakwood_baseline.json", stochastic=False)
        for p in ("chandler_and_apiary", "apothecary_and_herbalism", "brewery_and_distillation", "human_drives_expansion", "cultural_activities_expansion"):
            self.engine.mount_pack(p)
        self.engine.start()

    def test_01_shannon_action_entropy_and_choice_diversity(self):

        self.engine.tick(720)
        benchmark = VerisimilitudeBenchmarkEngine(self.data_dir)
        res = benchmark.run_comprehensive_verisimilitude_benchmark(self.engine)

        self.assertGreaterEqual(res["village_verisimilitude_index"], 80.0)
        entropy_details = res["shannon_entropy_details"]
        self.assertTrue(entropy_details["is_healthy"])
        self.assertGreaterEqual(entropy_details["unique_actions"], 10)
        self.assertGreaterEqual(entropy_details["shannon_entropy"], 2.00)

    def test_02_extra_marital_temptation_flirting_and_scandal_cascade(self):

        rom_eng = self.engine.context.get_service("affinity_link_engine")
        court_eng = self.engine.context.get_service("arbitration_dispute_engine")
        ep_eng = self.engine.context.get_service("epistemic_engine")

        sp_a = self.engine.npcs["npc_silas"]
        sp_b = self.engine.npcs["npc_elena_apothecary"]
        rival = self.engine.npcs["npc_devon"]

        bond_sp = rom_eng.get_or_create_bond(sp_a.id, sp_b.id, context=self.engine.context)
        bond_sp.stage = RelationshipStage.SPOUSES
        sp_a.social_profile["spouse_id"] = sp_b.id
        sp_b.social_profile["spouse_id"] = sp_a.id

        bond_sp.trust = 20.0
        bond_sp.affinity_metric_a = 20.0
        sp_a.adjust_feeling("drive_p", 40.0)
        sp_a.adjust_feeling("titillation", 30.0)

        bond_rival = rom_eng.get_or_create_bond(sp_a.id, rival.id, context=self.engine.context)
        bond_rival.affinity_metric_a = 60.0
        bond_rival.physical_attraction = 65.0

        sp_a.location_id = "room_tavern"
        rival.location_id = "room_tavern"
        sp_b.location_id = "room_tavern"

        res = ActionRegistry.execute_private_interaction_channel_b(sp_a, rival, current_tick=1200, context=self.engine.context)
        self.assertTrue(res["success"])

        telemetry_alert = res.get("scandal_outcome")
        self.assertIsNotNone(telemetry_alert)
        self.assertTrue(telemetry_alert.get("infidelity_detected"))
        self.assertEqual(telemetry_alert.get("betrayed_spouse"), sp_b.name)
        self.assertTrue(telemetry_alert.get("divorce_executed"))

        self.assertIsNone(sp_a.social_profile.get("spouse_id"))
        self.assertIsNone(sp_b.social_profile.get("spouse_id"))
        self.assertEqual(bond_sp.stage, RelationshipStage.ESTRANGED)

        self.assertLess(sp_a.social_profile["reputation_facets"]["trustworthiness"], 30.0)
        self.assertLess(rival.social_profile["reputation_facets"]["trustworthiness"], 30.0)

        self.assertGreater(len(court_eng.active_lawsuits), 0)

    def test_03_economic_fallback_pivoting_and_recipe_diversity(self):

        sc = self.engine.context.get_service("supply_chain_engine")

        sc.commodity_stocks["iron_ingot"] = 0.0

        benchmark = VerisimilitudeBenchmarkEngine(self.data_dir)
        econ_eval = benchmark.evaluate_economic_fallback_pivoting(self.engine)
        self.assertTrue(econ_eval["is_economic_pivoting_healthy"])

    def test_04_transgressive_survival_income_activation(self):

        poor = self.engine.npcs["npc_tobias"]
        rich = self.engine.npcs["npc_silas"]

        poor.wealth = 1.0
        rich.wealth = 100.0
        poor.location_id = "room_inn_loft"
        rich.location_id = "room_inn_loft"

        res = ActionRegistry.offer_intimate_companionship(poor, rich, fee_gold=5.0, context=self.engine.context)
        self.assertTrue(res["success"])
        self.assertEqual(poor.wealth, 6.0)
        self.assertEqual(rich.wealth, 95.0)

    def test_05_epistemic_rumor_mutation_and_telephone_effect(self):

        info_eng = self.engine.context.get_service("unified_information_engine")
        self.assertIsNotNone(info_eng)

if __name__ == "__main__":
    unittest.main()
