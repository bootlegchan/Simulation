import unittest
from pathlib import Path
import sys

backend_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(backend_dir))

from src.simulation.engine import SimulationEngine
from src.society.override_leverage import OverrideLeverageEngine, LeverageTier, DemandType
from src.behaviours.actions import ActionRegistry

class TestOverrideLeverageSystem(unittest.TestCase):

    def setUp(self):
        self.data_dir = backend_dir / "data"
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42, stochastic=False, scenario_filename="oakwood_baseline.json")
        self.engine.mount_pack("civic_moral_blackmail_expansion")

    def test_01_soft_vs_hard_leverage_registration(self):

        coercive_eng = OverrideLeverageEngine.get_instance()

        rec_soft = coercive_eng.register_leverage(
            manipulator_id="npc_aldous",
            target_id="npc_greta",
            tier=LeverageTier.SOFT_SOCIAL,
            source="OWED_SOCIAL_FAVOR",
            strength=40.0
        )
        self.assertEqual(rec_soft.tier, LeverageTier.SOFT_SOCIAL)
        self.assertEqual(rec_soft.leverage_strength, 40.0)

        rec_hard = coercive_eng.register_leverage(
            manipulator_id="npc_aldous",
            target_id="npc_greta",
            tier=LeverageTier.HARD_SINISTER,
            source="UNMASKED_SECRET_IDENTITY",
            strength=85.0
        )
        self.assertEqual(rec_hard.tier, LeverageTier.HARD_SINISTER)
        self.assertEqual(rec_hard.leverage_strength, 85.0)

    def test_02_multi_type_coerced_demands_execution(self):

        coercive_eng = OverrideLeverageEngine.get_instance()
        aldous = self.engine.npcs["npc_aldous"]
        greta = self.engine.npcs["npc_greta"]

        coercive_eng.register_leverage(
            manipulator_id=aldous.id,
            target_id=greta.id,
            tier=LeverageTier.HARD_SINISTER,
            source="SCANDALOUS_TRYST_EVIDENCE",
            strength=90.0
        )

        res_lodging = ActionRegistry.execute_coercive_manipulation(
            manipulator=aldous,
            target=greta,
            demand_type="DEMAND_FREE_LODGING",
            context=self.engine.context
        )
        self.assertTrue(res_lodging["success"])
        self.assertTrue(res_lodging["complied"])
        self.assertEqual(res_lodging["demand_type"], "DEMAND_FREE_LODGING")

        res_service = ActionRegistry.execute_coercive_manipulation(
            manipulator=aldous,
            target=greta,
            demand_type="DEMAND_GRATIS_SERVICE",
            context=self.engine.context
        )
        self.assertTrue(res_service["success"])
        self.assertTrue(res_service["complied"])

    def test_03_conditioned_compliance_acquisition(self):

        coercive_eng = OverrideLeverageEngine.get_instance()
        silas = self.engine.npcs["npc_silas"]
        greta = self.engine.npcs["npc_greta"]

        coercive_eng.register_leverage(
            manipulator_id=silas.id,
            target_id=greta.id,
            tier=LeverageTier.HARD_SINISTER,
            source="BLACKMAIL_DOSSIER",
            strength=95.0
        )

        for _ in range(4):
            ActionRegistry.execute_coercive_manipulation(
                manipulator=silas,
                target=greta,
                demand_type="DEMAND_GOLD_EXTORTION",
                demand_gold=5.0,
                context=self.engine.context
            )

        rec = coercive_eng.get_leverage(silas.id, greta.id)
        self.assertGreaterEqual(rec.target_coercive_stress, 70.0)
        self.assertTrue(rec.is_conditioned_compliant)

    def test_04_breaking_point_public_confession(self):

        coercive_eng = OverrideLeverageEngine.get_instance()
        silas = self.engine.npcs["npc_silas"]
        devon = self.engine.npcs["npc_devon"]

        rec = coercive_eng.register_leverage(
            manipulator_id=silas.id,
            target_id=devon.id,
            tier=LeverageTier.HARD_SINISTER,
            source="BLACKMAIL_DOSSIER",
            strength=90.0
        )
        rec.target_coercive_stress = 80.0

        res = ActionRegistry.execute_coercive_manipulation(
            manipulator=silas,
            target=devon,
            demand_type="DEMAND_FORCED_TRANSGRESSION",
            context=self.engine.context
        )

        self.assertTrue(res.get("breaking_point", False) or rec.is_broken_retaliated)
        self.assertTrue(rec.is_broken_retaliated)

if __name__ == "__main__":
    unittest.main()
