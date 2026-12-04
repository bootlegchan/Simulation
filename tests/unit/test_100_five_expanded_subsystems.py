
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.behaviours.actions import ActionRegistry
from src.society.epidemiology import EpidemiologyEngine
from src.society.ancillary_drive import AncillaryDriveEngine
from src.entities.child_development import ChildDevelopmentEngine, DevelopmentStage
from src.world.construction import ConstructionEngine
from src.society.penal_labor import PenalLaborEngine

class TestFiveExpandedSubsystems(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)
        self.engine.start()

    def test_01_epidemiology_contagion_and_apothecary_cure(self):

        epid_eng: EpidemiologyEngine = self.engine.context.get_service("epidemiology_engine")
        patient = self.engine.npcs["npc_aldous"]
        apothecary = self.engine.npcs.get("npc_citizen_12") or self.engine.npcs["npc_greta"]
        patient.wealth = 20.0

        rec = epid_eng.infect_npc(patient.id, pathogen_type="SEASONAL_INFLUENZA", initial_severity=65.0, tick=100)
        self.assertTrue(epid_eng.is_infected(patient.id))
        self.assertEqual(rec.sickness_severity, 65.0)

        res = ActionRegistry.seek_apothecary_cure(patient, apothecary, self.engine.context)
        self.assertTrue(res["success"])
        self.assertEqual(res["fee_paid"], 2.50)
        self.assertLess(epid_eng.get_sickness_severity(patient.id), 65.0)

    def test_02_ancillary_drive_addiction_and_contraband_trading(self):

        vice_eng: AncillaryDriveEngine = self.engine.context.get_service("ancillary_drive_engine")
        buyer = self.engine.npcs["npc_tobias"]
        seller = self.engine.npcs["npc_greta"]
        buyer.wealth = 15.0
        buyer.adjust_feeling("stress", 40.0)

        res = ActionRegistry.buy_contraband_substance(buyer, seller, self.engine.context)
        self.assertTrue(res["success"])
        self.assertEqual(res["price_paid"], 3.50)

        add_rec = vice_eng.get_addiction_record(buyer.id)
        self.assertIsNotNone(add_rec)
        self.assertGreater(add_rec.addiction_level, 0.0)

    def test_03_child_development_aging_and_estate_inheritance(self):

        child_eng: ChildDevelopmentEngine = self.engine.context.get_service("child_development_engine")
        parent = self.engine.npcs["npc_aldous"]
        parent.wealth = 150.0

        child_npc = self.engine.npcs["npc_citizen_35"]
        child_npc.wealth = 5.0
        rec = child_eng.register_child(child_npc.id, parent_ids=[parent.id], current_age_ticks=2000)

        self.assertEqual(rec.development_stage, DevelopmentStage.INFANT)

        child_eng.process_aging_and_development(self.engine.context, current_tick=20000, delta_ticks=18000)
        self.assertEqual(rec.development_stage, DevelopmentStage.YOUTH)

        res = child_eng.execute_estate_inheritance(parent, child_npc, self.engine.context, tick=20000)
        self.assertTrue(res["success"])
        self.assertEqual(child_npc.wealth, 155.0)
        self.assertEqual(parent.wealth, 0.0)

    def test_04_physical_construction_commission_and_assembly(self):

        const_eng: ConstructionEngine = self.engine.context.get_service("construction_engine")
        sc_eng = self.engine.context.get_service("supply_chain_engine")
        sc_eng.add_stock("raw_timber", 50.0)
        sc_eng.add_stock("iron_tools", 20.0)

        builder = self.engine.npcs["npc_citizen_14"]
        commissioner = self.engine.npcs["npc_devon"]
        commissioner.wealth = 100.0

        proj = const_eng.commission_project(
            project_id="proj_granary_01",
            name="Municipal Reserve Granary",
            commissioner_id=commissioner.id,
            building_category="CIVIC",
            required_timber=30.0,
            required_tools=5.0
        )

        deliv = const_eng.deliver_materials("proj_granary_01", timber_amount=30.0, tools_amount=5.0, context=self.engine.context)
        self.assertTrue(deliv["success"])

        completed = False
        for _ in range(10):
            res = ActionRegistry.execute_construction_labor(builder, "proj_granary_01", self.engine.context)
            if res.get("is_completed"):
                completed = True
                break

        self.assertTrue(completed)
        self.assertTrue(proj.is_completed)

    def test_05_penal_labor_sentencing_and_victim_restitution(self):

        penal_eng: PenalLaborEngine = self.engine.context.get_service("penal_labor_engine")
        convict = self.engine.npcs["npc_tobias"]
        victim = self.engine.npcs["npc_greta"]
        init_victim_wealth = victim.wealth

        sentence = penal_eng.sentence_convict(
            convict_id=convict.id,
            victim_id=victim.id,
            restitution_gold=5.0,
            penal_labor_type="MINING_ORE"
        )
        self.assertTrue(penal_eng.is_serving_penal_sentence(convict.id))

        completed = False
        for _ in range(5):
            res = ActionRegistry.execute_penal_labor_shift(convict, self.engine.context)
            if res.get("is_completed"):
                completed = True
                break

        self.assertTrue(completed)
        self.assertEqual(victim.wealth, round(init_victim_wealth + 5.0, 2))

if __name__ == "__main__":
    unittest.main()
