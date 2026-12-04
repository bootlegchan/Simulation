
import unittest
from pathlib import Path
from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.core.spatial_kinematics import SpatialKinematicsEngine, MovementMode, ConveyanceEntity, Vector3D
from src.society.group_coordination import GroupCoordinationEngine, GroupDirectiveType
from src.world.field_diffusion import FieldDiffusionEngine

class TestSettingAgnosticKinematicsAndFields(unittest.TestCase):
    def setUp(self):
        self.data_dir = get_default_data_dir()
        self.engine = SimulationEngine(self.data_dir)
        self.engine.initialize(seed=42)

    def test_01_variable_kinematics_and_edge_congestion(self):

        kin_eng = self.engine.context.get_service("spatial_kinematics_engine")
        self.assertIsNotNone(kin_eng)

        dur_walk = kin_eng.get_transit_duration_ticks(100.0, movement_mode=MovementMode.WALKING, congestion_factor=1.0)
        dur_run = kin_eng.get_transit_duration_ticks(100.0, movement_mode=MovementMode.RUNNING, congestion_factor=1.0)
        dur_vehicle = kin_eng.get_transit_duration_ticks(100.0, movement_mode=MovementMode.MOUNTED_VEHICLE, congestion_factor=1.0)
        dur_transit = kin_eng.get_transit_duration_ticks(100.0, movement_mode=MovementMode.TRANSIT_TUBE, congestion_factor=1.0)

        self.assertLess(dur_run, dur_walk)
        self.assertLess(dur_vehicle, dur_run)
        self.assertLess(dur_transit, dur_vehicle)

        cong_free = kin_eng.calculate_edge_congestion("room_farmhouse_loft", self.engine.context)
        dur_free = kin_eng.get_transit_duration_ticks(100.0, movement_mode=MovementMode.WALKING, congestion_factor=cong_free)
        dur_crowded = kin_eng.get_transit_duration_ticks(100.0, movement_mode=MovementMode.WALKING, congestion_factor=0.20)

        self.assertGreater(dur_crowded, dur_free)

    def test_02_nested_conveyance_entities_and_transit(self):

        kin_eng = self.engine.context.get_service("spatial_kinematics_engine")
        self.assertIsNotNone(kin_eng)

        conv = ConveyanceEntity(
            conveyance_id="conv_carriage_01",
            name="Royal Carriage",
            conveyance_type="CARRIAGE",
            capacity=4,
            location_id="room_village_square"
        )
        kin_eng.register_conveyance(conv)

        p1 = self.engine.npcs["npc_aldous"]
        p2 = self.engine.npcs["npc_greta"]
        p1.location_id = "room_village_square"
        p2.location_id = "room_village_square"

        b1 = kin_eng.board_conveyance(p1.id, conv.conveyance_id, self.engine.context)
        b2 = kin_eng.board_conveyance(p2.id, conv.conveyance_id, self.engine.context)
        self.assertTrue(b1["success"])
        self.assertTrue(b2["success"])
        self.assertEqual(len(conv.passengers), 2)

        move_res = kin_eng.move_conveyance(conv.conveyance_id, "room_farmhouse", self.engine.context)
        self.assertTrue(move_res["success"])
        self.assertEqual(p1.location_id, "room_farmhouse")
        self.assertEqual(p2.location_id, "room_farmhouse")

        d1 = kin_eng.disembark_conveyance(p1.id, conv.conveyance_id, self.engine.context)
        self.assertTrue(d1["success"])
        self.assertEqual(len(conv.passengers), 1)

    def test_03_spatial_range_intercepts_and_los(self):

        kin_eng = self.engine.context.get_service("spatial_kinematics_engine")
        self.assertIsNotNone(kin_eng)

        pos1 = Vector3D(100.0, 100.0, 0.0)
        pos2 = Vector3D(110.0, 100.0, 0.0)
        los_clear = kin_eng.calculate_line_of_sight(pos1, pos2)
        self.assertTrue(los_clear["has_line_of_sight"])
        self.assertEqual(los_clear["occlusion_factor"], 0.0)

        pos3 = Vector3D(100.0, 100.0, 0.0)
        pos4 = Vector3D(180.0, 100.0, 15.0)
        los_blocked = kin_eng.calculate_line_of_sight(pos3, pos4)
        self.assertGreater(los_blocked["occlusion_factor"], 0.0)

        intercepts = kin_eng.project_spatial_range_intercept(
            source_room="room_village_square",
            signal_type="ACOUSTIC_BROADCAST",
            base_intensity=100.0,
            max_range_m=30.0,
            context=self.engine.context
        )
        self.assertGreater(len(intercepts), 1)
        self.assertEqual(intercepts[0]["room_id"], "room_village_square")
        self.assertEqual(intercepts[0]["perceived_intensity"], 100.0)

    def test_04_group_command_squads_and_coordination(self):

        group_eng = self.engine.context.get_service("group_coordination_engine")
        self.assertIsNotNone(group_eng)

        leader = self.engine.npcs["npc_devon"]
        sub1 = self.engine.npcs["npc_citizen_16"]
        sub2 = self.engine.npcs["npc_citizen_17"]

        leader.location_id = "room_village_square"
        sub1.location_id = "room_village_square"
        sub2.location_id = "room_village_square"

        squad = group_eng.form_squad(
            leader=leader,
            directive_id="DIRECTIVE_PATROL_FORMATION",
            target_room_id="room_tavern",
            subordinates=[sub1, sub2],
            formation_type="COLUMN",
            context=self.engine.context
        )

        self.assertTrue(squad.is_active)
        self.assertEqual(len(squad.subordinate_ids), 2)

        leader.location_id = "room_tavern"
        mov_res = group_eng.process_squad_movement(squad.squad_id, self.engine.context)
        self.assertTrue(mov_res["success"])
        self.assertEqual(sub1.location_id, "room_tavern")
        self.assertEqual(sub2.location_id, "room_tavern")

        bonus = group_eng.get_squad_synchronization_bonus(sub1.id)
        self.assertGreater(bonus, 1.0)

    def test_05_continuous_field_diffusion_and_hazard_reactions(self):

        field_eng = self.engine.context.get_service("field_diffusion_engine")
        self.assertIsNotNone(field_eng)

        field_eng.emit_field("room_village_square", "smoke", 80.0, context=self.engine.context)
        self.assertEqual(field_eng.get_field_intensity("room_village_square", "smoke"), 80.0)

        diff_res = field_eng.process_continuous_field_diffusion(self.engine.context, delta_ticks=1)
        self.assertGreater(diff_res["active_rooms_count"], 1)

        neighbor_smoke = field_eng.get_field_intensity("room_tavern", "smoke")
        self.assertGreater(neighbor_smoke, 0.0)

        victim = self.engine.npcs["npc_aldous"]
        victim.location_id = "room_village_square"
        haz_res = field_eng.evaluate_hazard_reactions(victim, context=self.engine.context)
        self.assertIsNotNone(haz_res)
        self.assertTrue(haz_res["hazard_detected"])

if __name__ == "__main__":
    unittest.main()
