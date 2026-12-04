
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.behaviours.actions import ActionRegistry
from src.economy.taxation import MunicipalTaxEngine
from src.economy.job_postings import DynamicJobPostingEngine, PostingChannel, JobPostingCategory
from src.ai.drive_strategies import HungerDriveStrategy, SocializeDriveStrategy
from src.entities.status_tags import StatusTag, TagScope

class TestClergyEconomyAndFallbackEradication(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)
        self.engine.start()

    def test_01_clergy_living_stipend_from_parish_member_tithes(self):

        priest = self.engine.npcs["npc_barnaby_priest"]
        priest.wealth = 10.0
        init_priest_wealth = priest.wealth

        aid_eng = self.engine.context.get_service("fraternal_aid_engine")
        self.assertIsNotNone(aid_eng)
        self.assertIn("aid_sacred_hearth_alms", aid_eng.lodges)
        parish_chest = aid_eng.lodges["aid_sacred_hearth_alms"]
        parish_chest.treasury_balance = 50.0
        init_chest = parish_chest.treasury_balance

        priest.location_id = "room_chapel"
        earned = ActionRegistry.work(priest, self.engine.context)
        self.assertGreater(earned, 0.0)

        self.assertGreater(priest.wealth, init_priest_wealth)
        self.assertLess(parish_chest.treasury_balance, init_chest)
        self.assertEqual(round(init_chest - parish_chest.treasury_balance, 2), round(priest.wealth - init_priest_wealth, 2))

        last_log = priest.biographical_log[-1]
        self.assertEqual(last_log["category"], "PASTORAL_COMMUNITY_CARE")
        self.assertIn("parish tithes", last_log["description"])

    def test_02_clergy_vast_community_support_tasks(self):

        priest = self.engine.npcs["npc_barnaby_priest"]
        parishioner = self.engine.npcs["npc_citizen_01"]

        priest.location_id = "room_chapel"
        parishioner.location_id = "room_chapel"
        parishioner.feelings["grief"] = 60.0
        parishioner.feelings["stress"] = 55.0

        aid_eng = self.engine.context.get_service("fraternal_aid_engine")
        parish_chest = aid_eng.lodges["aid_sacred_hearth_alms"]
        parish_chest.treasury_balance = 50.0

        ActionRegistry.work(priest, self.engine.context)

        self.assertLess(parishioner.feelings["grief"], 40.0)
        self.assertLess(parishioner.feelings["stress"], 40.0)

        rec_log = [l for l in parishioner.biographical_log if l["category"] == "PASTORAL_CARE_RECEIVED"]
        self.assertGreaterEqual(len(rec_log), 1)

    def test_03_clergy_immune_from_external_menial_jobs(self):

        priest = self.engine.npcs["npc_barnaby_priest"]
        priest.wealth = 2.0

        jp_eng = self.engine.context.get_service("job_posting_engine")

        post = jp_eng.create_posting(
            title="Tavern Dishwasher",
            description="Wash tankards",
            channel=PostingChannel.OFFICIAL,
            category=JobPostingCategory.COMMERCIAL_ASSISTANCE,
            location_id="room_village_square",
            target_work_location_id="room_tavern",
            reward_gold=10.0,
            context=self.engine.context
        )

        eval_res = jp_eng.evaluate_npc_job_seeking(priest, [post], self.engine.context)
        self.assertIsNone(eval_res)

        claim_res = jp_eng.claim_job_posting(post.posting_id, priest, self.engine.context, current_tick=100)
        self.assertFalse(claim_res["success"])
        self.assertIn("Clergy is dedicated solely", claim_res["reason"])

    def test_04_sacred_building_and_clergy_tax_exemptions(self):

        tax_eng = MunicipalTaxEngine()
        priest = self.engine.npcs["npc_barnaby_priest"]
        priest._unassessed_earnings_gold = 100.0
        priest.wealth = 50.0

        mayor = self.engine.npcs["npc_devon"]

        rec = tax_eng.assess_taxpayer(priest, mayor, self.engine.context, current_tick=1440)
        self.assertIsNone(rec)
        self.assertEqual(priest.wealth, 50.0)

        treasury = self.engine.context.municipal_treasury
        init_treasury = treasury.balance
        tax_eng.collect_commercial_stall_fees(self.engine.context, current_tick=1440)

        self.assertEqual(priest.wealth, 50.0)

    def test_05_eradication_of_phantom_food_fallback(self):

        citizen = self.engine.npcs["npc_citizen_09"]
        citizen.wealth = 0.0
        citizen.inventory.clear()
        citizen.location_id = "room_isolated_cell"
        citizen.needs["hunger"] = 70.0
        init_hunger = citizen.needs["hunger"]

        hh_eng = self.engine.context.get_service("household_economy_engine")
        hh = hh_eng.get_household_for_npc(citizen.id)
        if hh:
            hh.pantry_food_rations = 0.0

        aid_eng = self.engine.context.get_service("fraternal_aid_engine")
        p_chest = aid_eng.lodges["aid_sacred_hearth_alms"]
        p_chest.treasury_balance = 0.0

        strat = HungerDriveStrategy()
        act = strat.execute(citizen, self.engine.context, tick=500, time_iso="Tick 500", hour=12, locations={})

        self.assertEqual(act, "STARVATION_HUNGER_UNMET")

        self.assertGreaterEqual(citizen.needs["hunger"], init_hunger)

        self.assertGreater(citizen.feelings["stress"], 0.0)

    def test_06_social_isolation_loneliness_coupling_and_contentment_rebalance(self):

        citizen = self.engine.npcs["npc_citizen_09"]
        citizen.needs["social"] = 5.0
        citizen.wealth = 1.0
        citizen.needs["hunger"] = 75.0
        citizen.feelings["loneliness"] = 0.0
        citizen.feelings["contentment"] = 60.0

        citizen.apply_continuous_decay(delta_ticks=1440, current_tick=1000)

        self.assertGreater(citizen.feelings["loneliness"], 5.0)

        self.assertLess(citizen.feelings["contentment"], 50.0)

        citizen.location_id = "room_rectory_bedroom"
        strat = SocializeDriveStrategy()

        for other in self.engine.npcs.values():
            if other.id != citizen.id and other.location_id == citizen.location_id:
                other.location_id = "room_village_square"

        act = strat.execute(citizen, self.engine.context, tick=1120, time_iso="Tick 1120", hour=14, locations={})
        self.assertEqual(act, "SOLITARY_REFLECTION")

if __name__ == "__main__":
    unittest.main()
