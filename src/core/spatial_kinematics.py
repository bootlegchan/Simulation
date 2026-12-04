"""
Continuous 3D Spatial Kinematics, Topography, Road Networks, and Town Layout Engine.
Operates 100% on real-world metric units (meters, kg, m/s, degrees).
"""

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Dict, List, Optional, Tuple


class SurfaceType(str, Enum):
    PAVED_STONE = "PAVED_STONE"
    COBBLESTONE = "COBBLESTONE"
    PACKED_DIRT = "PACKED_DIRT"
    GRASS = "GRASS"
    HEAVY_MUD = "HEAVY_MUD"

    @property
    def friction_multiplier(self) -> float:
        mapping = {
            SurfaceType.PAVED_STONE: 0.95,
            SurfaceType.COBBLESTONE: 1.00,
            SurfaceType.PACKED_DIRT: 1.05,
            SurfaceType.GRASS: 1.15,
            SurfaceType.HEAVY_MUD: 1.35,
        }
        return mapping.get(self, 1.0)


@dataclass
class Vector3D:
    x: float = 0.0  # Easting (m)
    y: float = 0.0  # Northing (m)
    z: float = 0.0  # Altitude / Elevation (m)

    def distance_to(self, other: "Vector3D") -> float:
        dx = self.x - other.x
        dy = self.y - other.y
        dz = self.z - other.z
        return math.sqrt(dx * dx + dy * dy + dz * dz)

    def to_list(self) -> List[float]:
        return [round(self.x, 3), round(self.y, 3), round(self.z, 3)]

    @classmethod
    def from_list(cls, data: List[float]) -> "Vector3D":
        if not data or len(data) < 3:
            return cls(0.0, 0.0, 0.0)
        return cls(float(data[0]), float(data[1]), float(data[2]))


@dataclass
class BoundingBox3D:
    length_mm: int = 1000
    width_mm: int = 1000
    height_mm: int = 1000
    mass_grams: int = 5000
    volume_cm3: int = 1000

    @property
    def length_m(self) -> float:
        return self.length_mm / 1000.0

    @property
    def width_m(self) -> float:
        return self.width_mm / 1000.0

    @property
    def height_m(self) -> float:
        return self.height_mm / 1000.0

    @property
    def mass_kg(self) -> float:
        return self.mass_grams / 1000.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "length_mm": self.length_mm,
            "width_mm": self.width_mm,
            "height_mm": self.height_mm,
            "mass_grams": self.mass_grams,
            "volume_cm3": self.volume_cm3,
        }


@dataclass
class RoadSegment:
    segment_id: str
    name: str
    start_pos: Vector3D
    end_pos: Vector3D
    width_m: float = 4.0
    surface_type: SurfaceType = SurfaceType.COBBLESTONE

    def get_length_m(self) -> float:
        return self.start_pos.distance_to(self.end_pos)


@dataclass
class BuildingFootprint:
    building_id: str
    name: str
    position_m: Vector3D
    extent_m: Vector3D  # [Length, Width, Height]
    doorways: Dict[str, Vector3D] = field(default_factory=dict)
    clearance_height_m: float = 2.8


@dataclass
class TownLayoutMap:
    township_id: str = "settlement_oakwood"
    name: str = "Oakwood Township"
    bounds_extent_m: Vector3D = field(default_factory=lambda: Vector3D(500.0, 500.0, 30.0))
    origin_m: Vector3D = field(default_factory=lambda: Vector3D(0.0, 0.0, 0.0))
    buildings: Dict[str, BuildingFootprint] = field(default_factory=dict)
    roads: Dict[str, RoadSegment] = field(default_factory=dict)

    def add_building(self, building: BuildingFootprint) -> None:
        self.buildings[building.building_id] = building

    def add_road(self, road: RoadSegment) -> None:
        self.roads[road.segment_id] = road


@dataclass
class SpatialTransform3D:
    entity_id: str
    position_m: Vector3D = field(default_factory=Vector3D)
    heading_deg: float = 0.0  # 0 = North, 90 = East, 180 = South, 270 = West
    speed_mps: float = 0.0
    elevation_m: float = 0.0
    eye_level_m: float = 1.66
    parent_room_id: str = "room_village_square"
    dirty: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "position_m": self.position_m.to_list(),
            "heading_deg": round(self.heading_deg, 1),
            "speed_mps": round(self.speed_mps, 2),
            "elevation_m": round(self.elevation_m, 2),
            "eye_level_m": round(self.eye_level_m, 2),
            "parent_room_id": self.parent_room_id,
        }


class MovementMode(str, Enum):
    WALKING = "WALKING"
    RUNNING = "RUNNING"
    MOUNTED_VEHICLE = "MOUNTED_VEHICLE"
    TRANSIT_TUBE = "TRANSIT_TUBE"

    @property
    def velocity_multiplier(self) -> float:
        mapping = {
            MovementMode.WALKING: 1.0,
            MovementMode.RUNNING: 2.5,
            MovementMode.MOUNTED_VEHICLE: 5.0,
            MovementMode.TRANSIT_TUBE: 12.0
        }
        return mapping.get(self, 1.0)


@dataclass
class ConveyanceEntity:
    conveyance_id: str
    name: str
    conveyance_type: str = "CARRIAGE" # CARRIAGE, ELEVATOR, BUS, TRANSIT_POD
    capacity: int = 6
    location_id: str = "room_village_square"
    passengers: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "conveyance_id": self.conveyance_id,
            "name": self.name,
            "conveyance_type": self.conveyance_type,
            "capacity": self.capacity,
            "location_id": self.location_id,
            "passengers": list(self.passengers)
        }


class SpatialKinematicsEngine:
    """Central 3D Kinematics and Town Layout Engine."""

    _instance: Optional["SpatialKinematicsEngine"] = None

    @classmethod
    def get_instance(cls) -> "SpatialKinematicsEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.transforms: Dict[str, SpatialTransform3D] = {}
        self.conveyances: Dict[str, ConveyanceEntity] = {}
        self.town_layout: TownLayoutMap = TownLayoutMap()
        self._initialize_default_oakwood_layout()

    def _initialize_default_oakwood_layout(self) -> None:
        """Initializes default 3D physical layout for Oakwood Village."""
        town = TownLayoutMap(township_id="settlement_oakwood", name="Oakwood Village")

        # Key buildings in Oakwood
        town.add_building(BuildingFootprint("bldg_town_hall", "Town Hall", Vector3D(100.0, 100.0, 0.0), Vector3D(18.0, 14.0, 7.5), {"main_door": Vector3D(100.0, 93.0, 0.0)}))
        town.add_building(BuildingFootprint("bldg_tavern", "The Boar & Flagon Tavern", Vector3D(140.0, 110.0, 0.0), Vector3D(16.0, 12.0, 6.0), {"tavern_door": Vector3D(132.0, 110.0, 0.0)}))
        town.add_building(BuildingFootprint("bldg_bakery", "Oakwood Bakery", Vector3D(115.0, 130.0, 0.0), Vector3D(10.0, 8.0, 4.5), {"bakery_door": Vector3D(115.0, 126.0, 0.0)}))
        town.add_building(BuildingFootprint("bldg_blacksmith", "Village Blacksmith Forge", Vector3D(80.0, 120.0, 0.0), Vector3D(12.0, 10.0, 5.0), {"forge_door": Vector3D(86.0, 120.0, 0.0)}))

        # Main roads
        town.add_road(RoadSegment("road_main_street", "Oakwood Main Street", Vector3D(50.0, 100.0, 0.0), Vector3D(180.0, 100.0, 0.0), width_m=6.0, surface_type=SurfaceType.COBBLESTONE))
        town.add_road(RoadSegment("road_farmland_path", "Farmland Dirt Path", Vector3D(100.0, 100.0, 0.0), Vector3D(100.0, 220.0, 2.5), width_m=4.0, surface_type=SurfaceType.PACKED_DIRT))

        self.town_layout = town

    def get_transform(self, entity_id: str, default_room: Optional[str] = None) -> SpatialTransform3D:
        if entity_id not in self.transforms:
            self.transforms[entity_id] = SpatialTransform3D(entity_id=entity_id, parent_room_id=default_room)
        return self.transforms[entity_id]

    def update_position(self, entity_id: str, pos: Vector3D, heading_deg: float = 0.0, speed_mps: float = 0.0, room_id: Optional[str] = None) -> SpatialTransform3D:
        t = self.get_transform(entity_id)
        t.position_m = pos
        t.heading_deg = heading_deg % 360.0
        t.speed_mps = speed_mps
        t.elevation_m = pos.z
        if room_id:
            t.parent_room_id = room_id
        t.dirty = True
        return t

    def calculate_3d_distance(self, pos1: Vector3D, pos2: Vector3D) -> float:
        return pos1.distance_to(pos2)

    def calculate_travel_friction(
        self,
        start_pos: Vector3D,
        end_pos: Vector3D,
        carried_mass_kg: float = 0.0,
        max_carry_mass_kg: Optional[float] = None,
        surface: SurfaceType = SurfaceType.COBBLESTONE
    ) -> float:
        """
        Calculates 3D travel friction incorporating Euclidean distance, surface type,
        elevation gain (dz), and encumbrance ratio.
        """
        dist_3d = start_pos.distance_to(end_pos)
        dz = max(0.0, end_pos.z - start_pos.z)

        encumbrance_ratio = min(2.5, carried_mass_kg / max(1.0, max_carry_mass_kg))
        elevation_penalty = 1.0 + (dz / 5.0)  # Elevation gain friction
        surface_penalty = surface.friction_multiplier

        friction = dist_3d * surface_penalty * (1.0 + encumbrance_ratio * 0.5) * elevation_penalty
        return round(friction, 2)

    def calculate_edge_congestion(self, room_id: str, context: Any = None) -> float:
        """
        Calculates dynamic corridor/edge congestion factor based on occupant count vs room capacity.
        Returns congestion factor from 1.0 (free flow) down to 0.2 (heavy gridlock).
        """
        if not context or not hasattr(context, "npcs"):
            return 1.0

        occupants = [n for n in context.npcs.values() if n.location_id == room_id and getattr(n, "is_alive", True)]
        occ_count = len(occupants)

        from src.configuration.settings import SettingsRegistry
        kin_cfg = SettingsRegistry.get_instance().get("kinematics")
        std_cap = int(kin_cfg.get("congestion_scaling", {}).get("standard_room_capacity", 4))
        pen_per_excess = float(kin_cfg.get("congestion_scaling", {}).get("congestion_penalty_per_excess_occupant", 0.15))
        min_floor = float(kin_cfg.get("congestion_scaling", {}).get("min_velocity_floor", 0.20))

        excess = max(0, occ_count - std_cap)
        congestion_factor = max(min_floor, round(1.0 - (excess * pen_per_excess), 2))
        return congestion_factor

    def get_transit_duration_ticks(
        self,
        distance_m: float,
        movement_mode: MovementMode = MovementMode.WALKING,
        congestion_factor: float = 1.0
    ) -> int:
        """
        Calculates exact travel ticks based on distance, velocity multiplier, and congestion factor.
        """
        vel_mult = movement_mode.velocity_multiplier if isinstance(movement_mode, MovementMode) else MovementMode(movement_mode).velocity_multiplier
        effective_vel = max(0.2, vel_mult * max(0.2, congestion_factor))
        
        # Base walking speed ~1.4 m/s (1 tick = 1 second)
        base_ticks = math.ceil(distance_m / max(0.5, 1.4 * effective_vel))
        return max(1, base_ticks)

    def calculate_line_of_sight(
        self,
        start_pos: Vector3D,
        end_pos: Vector3D,
        observer_heading_deg: Optional[float] = None,
        room_id: Optional[str] = None,
        is_making_acoustic_noise: bool = False,
        context: Any = None
    ) -> Dict[str, Any]:
        """
        Evaluates 3D Euclidean distance, 120° forward visual cone (FoV), environmental smoke/fog occlusion,
        and room partition occlusion (0.0 = clear LoS, 1.0 = opaque wall).
        """
        dist_3d = start_pos.distance_to(end_pos)

        # 1. 120° Forward Visual Cone Check (+/- 60° from observer heading)
        in_blind_spot = False
        if observer_heading_deg is not None and dist_3d >= 0.2:
            dx = end_pos.x - start_pos.x
            dy = end_pos.y - start_pos.y
            angle_to_target = math.degrees(math.atan2(dx, dy)) % 360.0
            angle_diff = abs((angle_to_target - observer_heading_deg + 180.0) % 360.0 - 180.0)
            if angle_diff > 60.0:
                in_blind_spot = True

        # 2. Environmental Smoke/Fog Attenuation from FieldDiffusionEngine
        smoke_intensity = 0.0
        if context and room_id and hasattr(context, "get_service"):
            field_eng = context.get_service("field_diffusion_engine")
            if field_eng and hasattr(field_eng, "get_field_intensity"):
                smoke_intensity = field_eng.get_field_intensity(room_id, "smoke")

        env_occlusion = min(0.90, round(smoke_intensity / 100.0, 2)) if smoke_intensity > 0.0 else 0.0
        from src.configuration.settings import SettingsRegistry
        kin_cfg = SettingsRegistry.get_instance().get("kinematics")
        los_cfg = kin_cfg.get("kinematics", {}).get("line_of_sight", {}) if kin_cfg else {}
        cfg_max_range = float(los_cfg.get("max_range_m", 50.0))
        max_effective_range = max(5.0, cfg_max_range * (1.0 - env_occlusion))

        # 3. Room Partition Occlusion
        base_occlusion = 0.0
        if start_pos.z != end_pos.z or dist_3d > 20.0:
            base_occlusion = min(1.0, round(dist_3d / 40.0, 2))

        total_occlusion = min(1.0, round(base_occlusion + env_occlusion, 2))

        # If in blind spot (behind observer), visual LoS is blocked UNLESS target makes acoustic noise
        if in_blind_spot and not is_making_acoustic_noise:
            has_los = False
            vis_level = 0.0
        else:
            has_los = (total_occlusion < 1.0) and (dist_3d <= max_effective_range)
            vis_level = round(max(0.0, (1.0 - total_occlusion) * max(0.0, (1.0 - dist_3d / max_effective_range))), 2)

        return {
            "distance_m": round(dist_3d, 2),
            "occlusion_factor": total_occlusion,
            "in_blind_spot": in_blind_spot,
            "smoke_intensity": smoke_intensity,
            "has_line_of_sight": has_los,
            "visibility_level": vis_level
        }

    def project_spatial_range_intercept(
        self,
        source_room: str,
        signal_type: Optional[str] = None,
        base_intensity: Optional[float] = None,
        max_range_m: Optional[float] = None,
        context: Any = None
    ) -> List[Dict[str, Any]]:
        """
        Projects sensory, acoustic, or environmental broadcasts to nearby rooms within range/hops.
        """
        intercepts = []
        if not context or not hasattr(context, "spatial_graph"):
            return [{"room_id": source_room, "perceived_intensity": round(base_intensity, 1), "hop_distance": 0}]

        graph = context.spatial_graph
        visited = {source_room}
        queue = [(source_room, 0, base_intensity)]

        while queue:
            rm, hops, curr_intensity = queue.pop(0)
            if curr_intensity <= 1.0 or hops > 3:
                continue

            intercepts.append({
                "room_id": rm,
                "perceived_intensity": round(curr_intensity, 1),
                "hop_distance": hops
            })

            for neighbor in graph.adj_list.get(rm, []):
                if neighbor not in visited:
                    visited.add(neighbor)
                    decayed_intensity = curr_intensity * 0.50 # 50% attenuation per room boundary hop
                    queue.append((neighbor, hops + 1, decayed_intensity))

        return intercepts

    def register_conveyance(self, conveyance: ConveyanceEntity) -> None:
        self.conveyances[conveyance.conveyance_id] = conveyance

    def board_conveyance(self, passenger_id: str, conveyance_id: str, context: Any = None) -> Dict[str, Any]:
        conv = self.conveyances.get(conveyance_id)
        if not conv:
            return {"success": False, "reason": f"Conveyance '{conveyance_id}' not found."}

        if len(conv.passengers) >= conv.capacity:
            return {"success": False, "reason": f"Conveyance '{conv.name}' is at full capacity ({conv.capacity})."}

        if passenger_id not in conv.passengers:
            conv.passengers.append(passenger_id)

        # Update passenger location to conveyance location
        if context and hasattr(context, "npcs") and passenger_id in context.npcs:
            passenger = context.npcs[passenger_id]
            passenger.location_id = conv.location_id
            passenger.record_biographical_entry(
                context.clock.current_tick if hasattr(context, "clock") else 0,
                context.clock.current_virtual_time_iso if hasattr(context, "clock") else "",
                "CONVEYANCE_BOARDED",
                f"Boarded conveyance '{conv.name}' at {conv.location_id}."
            )

        return {"success": True, "conveyance_id": conveyance_id, "location_id": conv.location_id}

    def disembark_conveyance(self, passenger_id: str, conveyance_id: str, context: Any = None) -> Dict[str, Any]:
        conv = self.conveyances.get(conveyance_id)
        if not conv:
            return {"success": False, "reason": f"Conveyance '{conveyance_id}' not found."}

        if passenger_id in conv.passengers:
            conv.passengers.remove(passenger_id)

        if context and hasattr(context, "npcs") and passenger_id in context.npcs:
            passenger = context.npcs[passenger_id]
            passenger.record_biographical_entry(
                context.clock.current_tick if hasattr(context, "clock") else 0,
                context.clock.current_virtual_time_iso if hasattr(context, "clock") else "",
                "CONVEYANCE_DISEMBARKED",
                f"Disembarked from conveyance '{conv.name}' at {conv.location_id}."
            )

        return {"success": True, "conveyance_id": conveyance_id, "location_id": conv.location_id}

    def move_conveyance(self, conveyance_id: str, target_room_id: str, context: Any = None) -> Dict[str, Any]:
        conv = self.conveyances.get(conveyance_id)
        if not conv:
            return {"success": False, "reason": f"Conveyance '{conveyance_id}' not found."}

        old_loc = conv.location_id
        conv.location_id = target_room_id

        # Update all passenger positions simultaneously!
        if context and hasattr(context, "npcs"):
            for pid in conv.passengers:
                p = context.npcs.get(pid)
                if p and getattr(p, "is_alive", True):
                    p.location_id = target_room_id

        return {"success": True, "conveyance_id": conveyance_id, "old_location": old_loc, "new_location": target_room_id, "passengers_transported": len(conv.passengers)}





# Extensions to SpatialKinematicsEngine


class SpatialHashGrid3D:
    """O(1) Spatial Hash Grid Partitioning for 3D Perception & Line-of-Sight Queries."""
    def __init__(self, cell_size: float = 10.0):
        self.cell_size = float(cell_size)
        self.grid: Dict[Tuple[int, int, int], List[str]] = {}
        self.entity_positions: Dict[str, Vector3D] = {}

    def clear(self) -> None:
        self.grid.clear()
        self.entity_positions.clear()

    def _hash(self, pos: Vector3D) -> Tuple[int, int, int]:
        return (
            int(math.floor(pos.x / self.cell_size)),
            int(math.floor(pos.y / self.cell_size)),
            int(math.floor(pos.z / self.cell_size))
        )

    def insert(self, entity_id: str, pos: Vector3D) -> None:
        cell = self._hash(pos)
        if cell not in self.grid:
            self.grid[cell] = []
        self.grid[cell].append(entity_id)
        self.entity_positions[entity_id] = pos

    def query_radius(self, center: Vector3D, radius_m: float) -> List[str]:
        min_cell = self._hash(Vector3D(center.x - radius_m, center.y - radius_m, center.z - radius_m))
        max_cell = self._hash(Vector3D(center.x + radius_m, center.y + radius_m, center.z + radius_m))
        results: List[str] = []
        r_sq = radius_m * radius_m
        for cx in range(min_cell[0], max_cell[0] + 1):
            for cy in range(min_cell[1], max_cell[1] + 1):
                for cz in range(min_cell[2], max_cell[2] + 1):
                    cell = (cx, cy, cz)
                    for entity_id in self.grid.get(cell, []):
                        epos = self.entity_positions.get(entity_id)
                        if epos and center.distance_to(epos) <= radius_m:
                            results.append(entity_id)
        return results
