
import unittest
from pathlib import Path
from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.diagnostics.pack_validator import PackValidator
from src.diagnostics.monte_carlo_harness import MonteCarloHarness
from src.society.micro_credit import MicroCreditEngine, LoanStatus
from src.society.information_networks import InformationChannelType
from src.entities.lifecycle_mortality import DemiseEngine

class TestExpansionVectors(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)

    def test_01_pack_validator_and_monte_carlo_harness(self):

        validator = PackValidator(self.data_dir)
        val_res = validator.validate_pack("chandler_and_apiary")
        self.assertIn("is_valid", val_res)
        all_packs_res = validator.validate_all_packs()
        self.assertIsInstance(all_packs_res, dict)

        harness = MonteCarloHarness(self.data_dir)
        trial = harness.run_seed_trial(seed=42, days=1)
        self.assertEqual(trial["seed"], 42)
        self.assertIn("final_population", trial)
        self.assertIn("final_currency_gold", trial)

    def test_02_micro_credit_lending_repayments_and_default_lawsuits(self):

        credit_eng = self.engine.context.get_service("micro_credit_engine")
        self.assertIsNotNone(credit_eng)

        lender = self.engine.npcs["npc_beatrice"]
        borrower = self.engine.npcs["npc_aldous"]
        lender.wealth = 100.0
        borrower.wealth = 5.0

        op_eng = self.engine.context.get_service("directional_opinion_engine")
        op_eng.opinions[f"{lender.id}_{borrower.id}"] = 50.0

        res = credit_eng.evaluate_peer_loan_opportunity(lender, borrower, amount_gold=20.0, context=self.engine.context, current_tick=100)
        self.assertTrue(res["success"])
        self.assertEqual(lender.wealth, 80.0)
        self.assertEqual(borrower.wealth, 25.0)

        loan_id = res["contract"]["loan_id"]
        loan = credit_eng.active_loans[loan_id]
        self.assertEqual(loan.borrower_id, borrower.id)

        borrower.wealth = 20.0
        repay_res = credit_eng.process_daily_repayments_and_defaults(self.engine.context, current_tick=1000)
        self.assertGreater(borrower.wealth, 5.0)
        self.assertGreater(loan.amount_repaid_gold, 0.0)

        loan.due_tick = 50
        loan.grace_period_ticks = 10
        borrower.wealth = 2.0

        default_res = credit_eng.process_daily_repayments_and_defaults(self.engine.context, current_tick=5000)
        self.assertEqual(default_res["defaults_litigated"], 1)
        court_eng = self.engine.context.get_service("arbitration_dispute_engine")
        self.assertGreater(len(court_eng.active_lawsuits), 0)

    def test_03_telephone_effect_rumor_mutation(self):

        info_eng = self.engine.context.get_service("unified_information_engine")
        self.assertIsNotNone(info_eng)

        speaker = self.engine.npcs["npc_tobias"]
        listener = self.engine.npcs["npc_aldous"]
        speaker.location_id = "room_tavern"
        listener.location_id = "room_tavern"

        item = info_eng.publish_item(
            channel=InformationChannelType.GOSSIP_AND_RUMORS,
            topic="LOCAL_SPAT",
            headline="Minor argument at bakery",
            content="Aldous discussed bread prices",
            source_npc_id="npc_citizen_1",
            target_location_id="room_tavern",
            current_tick=100
        )
        item.hop_count = 2
        item.distortion = 0.30

        info_eng.record_learned_item(speaker.id, item.item_id, current_tick=100)
        speaker.personality["neuroticism"] = 0.90

        transferred = info_eng.share_gossip(speaker, listener, self.engine.context, current_tick=200)
        if transferred:
            mutated = transferred[0]
            self.assertTrue(mutated.payload.get("is_distorted_rumor", False) or "Exaggerated" in mutated.headline)

    def test_04_aging_and_vocational_trade_secret_inheritance(self):

        npc = self.engine.npcs["npc_aldous"]
        npc.age_ticks = 90000
        npc.physical_attributes["work_rate"] = 55.0

        npc.apply_continuous_decay(delta_ticks=1000, current_tick=100)
        self.assertLess(npc.physical_attributes["work_rate"], 55.0)

        demise_eng = self.engine.context.get_service("demise_engine")
        self.assertIsNotNone(demise_eng)

        master = self.engine.npcs["npc_silas"]
        master.occupation = "Blacksmith"
        master.skills["smithing"] = 80.0
        master.wealth = 150.0

        apprentice = self.engine.npcs["npc_citizen_51"]
        apprentice.skills["smithing"] = 25.0

        op_eng = self.engine.context.get_service("directional_opinion_engine")
        op_eng.opinions[f"{apprentice.id}_{master.id}"] = 80.0

        demise_res = demise_eng.execute_demise_and_succession(master, "SENESCENT_DECLINE", tick=5000, context=self.engine.context)
        self.assertEqual(master.current_state, "DECEASED")
        self.assertEqual(master.wealth, 0.0)
        self.assertGreater(apprentice.wealth, 100.0)
        self.assertEqual(apprentice.skills["smithing"], 40.0)

if __name__ == "__main__":
    unittest.main()
