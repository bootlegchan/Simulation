"""Unit Suite 94: Dynamic Social Opinions, Bilateral Volition, Sleep Memory Consolidation, and Habituation."""
import unittest
from pathlib import Path

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.society.social_opinions import DirectionalOpinionEngine
from src.society.memory_grudges import MemoryGrudgeEngine
from src.society.relationships import SocialNetwork
from src.entities.daily_life_rhythms import DynamicDailyRhythmEngine
from src.ai.cognitive_planning import HabituationEngine, SubjectiveCognitionEngine
from src.core.subsystem import SubsystemPipelineManager, TickStage

class TestSocialOpinionsSleepConsolidationAndHabituation(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)
        self.context = self.engine.context
        self.op_eng: DirectionalOpinionEngine = self.context.get_service("directional_opinion_engine")
        self.grudge_eng: MemoryGrudgeEngine = self.context.get_service("memory_grudge_engine")
        self.rhythm_eng: DynamicDailyRhythmEngine = self.context.get_service("dynamic_daily_rhythm_engine")
        self.habit_eng: HabituationEngine = self.context.get_service("habituation_engine")

    def test_01_dynamic_pairwise_affinity_calculation(self):
        """Verify dynamic baseline affinity derives from OCEAN traits, honor, and household ties."""
        aldous = self.engine.npcs["npc_aldous"]
        greta = self.engine.npcs["npc_greta"]
        tobias = self.engine.npcs["npc_tobias"]

        # Aldous and Greta are married cohabitants -> high baseline affinity
        base_ag = self.op_eng.calculate_baseline_affinity(aldous.id, greta.id, context=self.context)
        self.assertGreater(base_ag, 50.0)

        # Aldous (honorable farmer) vs Tobias (criminal rogue) -> reduced affinity
        base_at = self.op_eng.calculate_baseline_affinity(aldous.id, tobias.id, context=self.context)
        self.assertLess(base_at, base_ag)

        # Self affinity is always 100
        self.assertEqual(self.op_eng.calculate_baseline_affinity(aldous.id, aldous.id, context=self.context), 100.0)

    def test_02_bilateral_volition_snub_and_acceptance(self):
        """Verify bilateral social volition: allies accept conversation while adversaries coldly snub."""
        aldous = self.engine.npcs["npc_aldous"]
        greta = self.engine.npcs["npc_greta"]
        tobias = self.engine.npcs["npc_tobias"]

        # 1. Warm acceptance between partners
        res_accept = self.op_eng.evaluate_bilateral_volition(aldous, greta, context=self.context)
        self.assertTrue(res_accept["accepted"])
        self.assertFalse(res_accept["is_snub"])

        # 2. Register active grudge from Aldous toward Tobias
        self.grudge_eng.register_grudge(aldous, tobias, "Theft of grain", context=self.context, current_tick=100)

        # Tobias tries to converse with Aldous -> Aldous snubs Tobias!
        init_resentment = float(tobias.feelings.get("resentment", 0.0))
        res_snub = self.op_eng.evaluate_bilateral_volition(tobias, aldous, context=self.context)
        self.assertFalse(res_snub["accepted"])
        self.assertTrue(res_snub["is_snub"])
        self.assertIn("grievance", res_snub["reason"])
        # Tobias feels resentment from the cold snub
        self.assertGreater(tobias.feelings["resentment"], init_resentment)

    def test_03_daily_opinion_decay_toward_baseline(self):
        """Verify experiential opinion modifiers decay toward baseline equilibrium over daily cycles."""
        aldous = self.engine.npcs["npc_aldous"]
        greta = self.engine.npcs["npc_greta"]

        base = self.op_eng.calculate_baseline_affinity(aldous.id, greta.id, context=self.context)
        self.op_eng.opinions[f"{aldous.id}_{greta.id}"] = base
        # Apply a temporary +30 opinion boost
        self.op_eng.add_modifier(aldous, greta, "gift", "Sweet honey pastry", delta=30.0, tick=100)
        boosted = self.op_eng.get_net_opinion(aldous.id, greta.id, context=self.context)
        self.assertGreater(boosted, base)

        # Process daily decay
        self.op_eng.process_daily_opinion_decay(self.context)
        decayed = self.op_eng.get_net_opinion(aldous.id, greta.id, context=self.context)
        self.assertLess(decayed, boosted)
        self.assertGreater(decayed, base)

    def test_04_sleep_memory_consolidation_and_pruning(self):
        """Verify deep sleep consolidates emotional memories and prunes low-salience noise."""
        ep_eng = self.context.get_service("epistemic_engine")
        aldous = self.engine.npcs["npc_aldous"]

        from src.society.epistemic_engine import EpistemicStatus, VisibilityTier, CarrierType
        # 1. High emotional relevance memory (Pivotal life event)
        atom_pivotal = ep_eng.create_atom(
            title="Matrimonial Vows with Greta",
            content="Aldous pledged lifelong fidelity to Greta.",
            status=EpistemicStatus.FACT,
            visibility=VisibilityTier.INTERNAL_MIND,
            carrier_type=CarrierType.MIND,
            subject_id=aldous.id,
            emotional_relevance=2.0,
            created_tick=10,
            tags=["pivotal", "affinity_link"]
        )
        t_pivotal = ep_eng.impart_knowledge(aldous, atom_pivotal, current_tick=10, salience=0.8)

        # 2. Trivial low-salience noise
        atom_trivial = ep_eng.create_atom(
            title="Spotted Stray Sparrow",
            content="A sparrow hopped on the bakery roof.",
            status=EpistemicStatus.FACT,
            visibility=VisibilityTier.INTERNAL_MIND,
            carrier_type=CarrierType.MIND,
            subject_id=aldous.id,
            emotional_relevance=0.2,
            created_tick=10,
            tags=["trivial"]
        )
        t_trivial = ep_eng.impart_knowledge(aldous, atom_trivial, current_tick=10, salience=0.08)

        # Execute sleep memory consolidation
        res = self.rhythm_eng.process_sleep_memory_consolidation(aldous, tick=500, context=self.context)
        self.assertGreaterEqual(res["consolidated_count"], 1)
        self.assertGreaterEqual(res["pruned_count"], 1)

        # Pivotal trace repetition incremented
        self.assertGreater(t_pivotal.repetition_count, 1)
        # Trivial trace pruned to 0.0 salience (deep dormancy)
        self.assertEqual(t_trivial.salience, 0.0)

    def test_05_habituation_and_vice_withdrawal(self):
        """Verify ancillary_drive withdrawal strain when risk_wager addiction goes unfulfilled."""
        tobias = self.engine.npcs["npc_tobias"]
        tobias.ancillary_drives["gambling_drive"] = 55.0  # High addiction
        tobias.feelings["stress"] = 10.0
        tobias.feelings["contentment"] = 60.0

        # Process habituation with no recent risk_wager
        res = self.habit_eng.process_daily_habit_decay_and_withdrawal(tobias, tick=1440, context=self.context)
        self.assertTrue(res["withdrawal_active"])
        self.assertGreater(tobias.feelings["stress"], 10.0)
        self.assertLess(tobias.feelings["contentment"], 60.0)

    def test_06_grudge_daily_decay_and_reconciliation(self):
        """Verify old petty grudges naturally dissolve when resentment has dropped to zero."""
        bearer = self.engine.npcs["npc_aldous"]
        perp = self.engine.npcs["npc_citizen_02"]

        # Register grudge 20 days ago (28,800 ticks)
        self.grudge_eng.register_grudge(bearer, perp, "Unreturned wheelbarrow", context=self.context, current_tick=100)
        self.assertTrue(self.grudge_eng.has_grudge_against(bearer.id, perp.id, context=self.context))

        # Bearer is peaceful (resentment = 0.0)
        bearer.feelings["resentment"] = 0.0
        self.engine.clock.current_tick = 30000

        # Process daily decay
        dissolved = self.grudge_eng.process_daily_grudge_decay(context=self.context)
        self.assertEqual(dissolved, 1)
        # Grudge is gone
        self.assertFalse(self.grudge_eng.has_grudge_against(bearer.id, perp.id, context=self.context))

    def test_07_subsystem_load_from_manifest(self):
        """Verify SubsystemPipelineManager dynamically reconfigures subsystems from manifest."""
        pipe = self.engine.pipeline_manager
        manifest = {
            "subsystems": [
                {"id": "subsystem_commodity_production", "is_enabled": False, "execution_priority": 99, "tick_frequency": 60}
            ]
        }
        pipe.load_from_manifest(manifest, self.context)
        sub = next((s for s in pipe.subsystems if s.subsystem_id == "subsystem_commodity_production"), None)
        self.assertIsNotNone(sub)
        self.assertFalse(sub.is_enabled)
        self.assertEqual(sub.execution_priority, 99)
        self.assertEqual(sub.tick_frequency, 60)

    def test_08_social_network_ego_graph(self):
        """Verify SocialNetwork.build_ego_network produces structured node and edge topology."""
        aldous = self.engine.npcs["npc_aldous"]
        ego = SocialNetwork.build_ego_network(aldous.id, self.context)

        self.assertEqual(ego["center_npc_id"], aldous.id)
        self.assertGreater(len(ego["nodes"]), 1)
        self.assertGreater(len(ego["edges"]), 0)
        edge_types = [e["type"] for e in ego["edges"]]
        self.assertIn("COHABITANT", edge_types)

if __name__ == "__main__":
    unittest.main()
