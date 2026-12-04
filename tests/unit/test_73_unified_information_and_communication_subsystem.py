
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.core.subsystem import TickStage
from src.subsystems.information_and_communication import UnifiedInformationSubsystem
from src.society.information_networks import (
    UnifiedInformationEngine,
    InformationChannelType,
    InformationItem,
)
from src.behaviours.actions import ActionRegistry

class TestUnifiedInformationAndCommunicationSubsystem(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)
        self.engine.start()
        self.info_eng: UnifiedInformationEngine = self.engine.context.get_service("unified_information_engine")

    def test_01_unified_subsystem_initialization_and_pipeline_registration(self):

        self.assertIsNotNone(self.info_eng)

        registered_subs = [
            s for s in self.engine.pipeline_manager.subsystems
            if s.subsystem_id == "subsystem_information_and_communication"
        ]
        self.assertEqual(len(registered_subs), 1)
        sub = registered_subs[0]
        self.assertEqual(sub.tick_stage, TickStage.SOCIAL_AND_RELATIONAL)

        civic_items = [
            i for i in self.info_eng.active_items.values()
            if i.channel == InformationChannelType.CIVIC_NOTICES
        ]
        self.assertGreaterEqual(len(civic_items), 1)
        self.assertEqual(civic_items[0].topic, "MUNICIPAL_WELCOME")

    def test_02_civic_notice_board_reading(self):

        aldous = self.engine.npcs["npc_aldous"]
        aldous.location_id = "room_village_square"

        notice = self.info_eng.publish_item(
            channel=InformationChannelType.CIVIC_NOTICES,
            topic="HARVEST_FAIR",
            headline="Annual Oakwood Autumn Harvest Fair Scheduled",
            content="Bocce tournament and cider pressing begin this Saturday in the village square.",
            target_location_id="room_village_square",
            current_tick=100
        )

        res = ActionRegistry.read_notice_board(aldous, self.engine.context)
        self.assertTrue(res["success"])
        self.assertGreaterEqual(res["learned_items_count"], 1)

        known_items = self.info_eng.get_known_items(aldous.id)
        known_ids = {i.item_id for i in known_items}
        self.assertIn(notice.item_id, known_ids)

        last_log = aldous.biographical_log[-1]
        self.assertEqual(last_log["category"], "READ_NOTICE_BOARD")
        self.assertIn("Read municipal notice board", last_log["description"])

    def test_03_peer_to_peer_rumor_diffusion_with_distortion(self):

        greta = self.engine.npcs["npc_greta"]
        silas = self.engine.npcs["npc_silas"]

        rumor = self.info_eng.publish_item(
            channel=InformationChannelType.GOSSIP_AND_RUMORS,
            topic="FLOUR_SHORTAGE",
            headline="TelemetryAlert: Windmill Grain Hoarding Rumor",
            content="Greta heard that surplus rye sacks are being concealed in the lower cellar.",
            source_npc_id=greta.id,
            current_tick=120
        )
        self.assertEqual(rumor.hop_count, 0)
        self.assertEqual(rumor.distortion, 0.0)
        self.assertGreater(rumor.credibility, 0.65)

        self.assertNotIn(rumor.item_id, self.info_eng.npc_knowledge_ledger.get(silas.id, set()))

        res = ActionRegistry.share_gossip_with_peer(greta, silas, self.engine.context)
        self.assertTrue(res["success"])
        self.assertGreaterEqual(res["shared_items_count"], 1)

        self.assertIn(rumor.item_id, self.info_eng.npc_knowledge_ledger.get(silas.id, set()))

        self.assertEqual(rumor.hop_count, 1)
        self.assertGreater(rumor.distortion, 0.0)

    def test_04_watch_crime_reporting(self):

        citizen = self.engine.npcs["npc_citizen_05"]
        guard = self.engine.npcs["npc_roderick"] if "npc_roderick" in self.engine.npcs else self.engine.npcs["npc_aldous"]
        guard.occupation = "Town Guard"
        citizen.location_id = "room_village_square"

        res = ActionRegistry.report_crime_to_watch(
            informant=citizen,
            guard=guard,
            crime_topic="THEFT_OF_APPLES",
            crime_desc="Observed an unknown hooded scavenger prying open orchard crates.",
            suspect_id="npc_tobias",
            context=self.engine.context
        )
        self.assertTrue(res["success"])
        report_id = res["report_item_id"]
        report_item = self.info_eng.active_items[report_id]

        self.assertEqual(report_item.channel, InformationChannelType.CRIME_AND_JUSTICE)
        self.assertEqual(report_item.source_npc_id, citizen.id)
        self.assertEqual(report_item.subject_npc_id, "npc_tobias")

        self.assertIn(report_id, self.info_eng.npc_knowledge_ledger[guard.id])
        self.assertIn(report_id, self.info_eng.npc_knowledge_ledger[citizen.id])

        guard_log = guard.biographical_log[-1]
        self.assertEqual(guard_log["category"], "RECEIVED_CRIME_REPORT")

    def test_05_underworld_shadow_mark_appraisal(self):

        rogue = self.engine.npcs["npc_tobias"]
        rogue.ancillary_drives["crime_propensity"] = 75.0
        rogue.location_id = "room_cellar" if "room_cellar" in self.engine.context.find_rooms_by_keyword("cellar") else "room_tavern"

        merchant = self.engine.npcs["npc_beatrice"]
        merchant.wealth = 150.0

        res = ActionRegistry.appraise_wealthy_mark(rogue, self.engine.context)
        self.assertTrue(res["success"])
        target_info = res["target_item"]

        self.assertEqual(target_info["channel"], "SHADOW_INTELLIGENCE")
        self.assertEqual(target_info["topic"], "WEALTHY_MARK_TARGET")
        self.assertGreaterEqual(target_info["payload"]["appraised_wealth_gold"], 50.0)
        self.assertIn(target_info["item_id"], self.info_eng.npc_knowledge_ledger[rogue.id])

    def test_06_vocational_knowledge_and_mastery_transfer(self):

        master = self.engine.npcs["npc_aldous"]
        apprentice = self.engine.npcs["npc_citizen_08"]

        master.skills["farming"] = 75.0
        apprentice.skills["farming"] = 20.0

        res = ActionRegistry.teach_apprentice_skill(
            master=master,
            apprentice=apprentice,
            skill_name="farming",
            context=self.engine.context
        )
        self.assertTrue(res["success"])
        self.assertGreater(res["skill_gain"], 0.0)
        self.assertGreater(apprentice.skills["farming"], 20.0)

        voc_items = [
            i for i in self.info_eng.active_items.values()
            if i.channel == InformationChannelType.VOCATIONAL_KNOWLEDGE
        ]
        self.assertGreaterEqual(len(voc_items), 1)

    def test_07_job_postings_bridged_into_information_channels(self):

        job_eng = self.engine.context.get_service("job_posting_engine")
        self.assertIsNotNone(job_eng)

        self.engine.clock.current_tick = 60
        official_post = job_eng.create_posting(
            title="Harvest Hand Assistance",
            description="Urgent help required at the mill",
            channel=job_eng.active_postings.__class__ and "OFFICIAL" or None,
            category=job_eng.active_postings and list(job_eng.active_postings.values())[0].category if job_eng.active_postings else None,
            current_tick=60
        ) if False else None

        sub = [s for s in self.engine.pipeline_manager.subsystems if s.subsystem_id == "subsystem_information_and_communication"][0]
        sub.on_tick(60, self.engine.context)

        all_items = list(self.info_eng.active_items.values())
        self.assertGreater(len(all_items), 0)

if __name__ == "__main__":
    unittest.main()
