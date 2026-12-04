
from pathlib import Path
from typing import Any, Dict, List, Optional
from src.core.clock import SimulationClock
from src.core.randomness import SeededRandom, generate_master_seed
from src.core.events import EventBus, DomainEvent
from src.core.logging_config import SimulationLogManager

class WorldContext:

    def __init__(
        self,
        data_dir: Path,
        clock: Optional[SimulationClock] = None,
        random: Optional[SeededRandom] = None,
        event_bus: Optional[EventBus] = None,
        log_manager: Optional[SimulationLogManager] = None,
    ):
        self.data_dir = Path(data_dir)
        self.clock = clock or SimulationClock()
        self.random = random or SeededRandom()
        self.log_manager = log_manager or SimulationLogManager.get_global_instance()
        SimulationLogManager.set_global_instance(self.log_manager)
        self.event_bus = event_bus or EventBus(log_manager=self.log_manager)

        self.settlements: Dict[str, Any] = {}
        self.npcs: Dict[str, Any] = {}
        self.living_npcs: Dict[str, Any] = {}
        self.objects: Dict[str, Any] = {}
        self.item_definitions: Dict[str, Any] = {}
        self.recipes: Dict[str, Any] = {}
        self.factions: Dict[str, Any] = {}
        self.offices: Dict[str, Any] = {}
        self.settings: Dict[str, Any] = {}

        from src.world.model import SpatialGraph
        self.spatial_graph = SpatialGraph()

        self.domain_streams: Dict[str, SeededRandom] = {}

        self._services: Dict[str, Any] = {}

    def register_service(self, name: str, service: Any) -> None:
        self._services[name] = service

    def get_service(self, name: str) -> Optional[Any]:
        return self._services.get(name)

    def publish_event(self, event_type: str, source_id: str, payload: Optional[Dict[str, Any]] = None) -> None:
        tick = self.clock.current_tick if self.clock else 0
        evt = DomainEvent(event_type=event_type, tick=tick, source_id=source_id, payload=payload or {})
        self.event_bus.publish(evt)

    def find_npc_by_role(self, role_keywords: List[str]) -> Optional[Any]:
        for npc in self.npcs.values():
            if not getattr(npc, "is_alive", True):
                continue
            occ = (getattr(npc, "occupation", "") or "").lower()
            civic = (getattr(npc, "civic_role", "") or "").lower()
            name = (getattr(npc, "name", "") or "").lower()
            e_role = (getattr(npc, "economic_role", "") or "").lower()
            s_tier = (getattr(npc, "skill_tier", "") or "").lower()
            for kw in role_keywords:
                kw_l = kw.lower()
                if kw_l in occ or kw_l in civic or kw_l in name or kw_l in e_role or kw_l in s_tier or (hasattr(npc, "has_capability") and npc.has_capability(kw)):
                    return npc
        return None

    def find_room_by_id(self, room_id: str) -> Optional[Any]:
        for sett in self.settlements.values():
            for bldg in sett.buildings.values():
                if room_id in bldg.rooms:
                    return bldg.rooms[room_id]
        return None

    def find_building_by_id(self, building_id: str) -> Optional[Any]:
        for sett in self.settlements.values():
            if building_id in sett.buildings:
                return sett.buildings[building_id]
        return None

    def find_building_by_room_id(self, room_id: str) -> Optional[Any]:
        for sett in self.settlements.values():
            for bldg in sett.buildings.values():
                if room_id in bldg.rooms:
                    return bldg
        return None

    def find_object_by_capability(self, capability: str) -> Optional[Any]:
        for obj in self.objects.values():
            if hasattr(obj, "has_capability") and obj.has_capability(capability):
                return obj
        return None

    def get_civic_room(self) -> str:
        for sett in self.settlements.values():
            for bldg in sett.buildings.values():
                if getattr(bldg, "category", "").upper() == "CIVIC" and bldg.rooms:
                    for r in bldg.rooms.values():
                        if getattr(r, "archetype", "").upper() in ("TOWN_HALL", "ARBITRATION", "CIVIC_HALL"):
                            return r.id
                    return list(bldg.rooms.keys())[0]
        return self.get_central_public_room()

    def get_central_public_room(self) -> str:
        for sett in self.settlements.values():
            for bldg in sett.buildings.values():
                for r in bldg.rooms.values():
                    arch = getattr(r, "archetype", "").upper()
                    if arch in ("MARKET_PLAZA", "TOWN_SQUARE", "CIRCULATION"):
                        return r.id
        for sett in self.settlements.values():
            for bldg in sett.buildings.values():
                if getattr(bldg, "category", "").upper() in ("CIVIC", "CIRCULATION") and bldg.rooms:
                    return list(bldg.rooms.keys())[0]
        for sett in self.settlements.values():
            for bldg in sett.buildings.values():
                if bldg.rooms:
                    return list(bldg.rooms.keys())[0]
        if hasattr(self, "spatial_graph") and getattr(self.spatial_graph, "adj_list", None):
            return list(self.spatial_graph.adj_list.keys())[0]
        if hasattr(self, "rooms") and self.rooms:
            return list(self.rooms.keys())[0]
        return "room_village_square"

    def find_rooms_by_archetype(self, archetype: str) -> List[str]:
        res: List[str] = []
        for sett in self.settlements.values():
            for bldg in sett.buildings.values():
                for r in bldg.rooms.values():
                    if getattr(r, "archetype", "").upper() == archetype.upper():
                        res.append(r.id)
        return res

    def find_rooms_by_keyword(self, keyword: str) -> List[str]:
        kw_l = keyword.lower()
        res: List[str] = []
        for sett in self.settlements.values():
            for bldg in sett.buildings.values():
                for r in bldg.rooms.values():
                    r_id = r.id.lower()
                    r_arch = getattr(r, "archetype", "").lower()
                    r_name = getattr(r, "name", "").lower()
                    if kw_l in r_id or kw_l in r_arch or kw_l in r_name:
                        res.append(r.id)
        return res

    def find_rooms_by_building_category(self, category: str) -> List[str]:
        cat_u = category.upper()
        res: List[str] = []
        for sett in self.settlements.values():
            for bldg in sett.buildings.values():
                if getattr(bldg, "category", "").upper() == cat_u:
                    res.extend(bldg.rooms.keys())
        return res

    def find_sacred_sanctuary_room(self) -> str:
        sanctuary_rooms = self.find_rooms_by_keyword("chapel") or self.find_rooms_by_keyword("church") or self.find_rooms_by_keyword("sanctuary")
        if sanctuary_rooms:
            return sanctuary_rooms[0]
        return self.get_central_public_room()

    def find_underworld_room(self) -> str:
        shadow_rooms = self.find_rooms_by_keyword("underworld") or self.find_rooms_by_keyword("ancillary_drive") or self.find_rooms_by_keyword("den") or self.find_rooms_by_keyword("cellar")
        if shadow_rooms:
            return shadow_rooms[0]
        return self.get_central_public_room()

    def get_stream(self, domain_id: str, entity_id: str = "") -> SeededRandom:

        import hashlib
        master_seed = getattr(self.random, "seed", None) if self.random else None
        if master_seed is None:
            master_seed = generate_master_seed()
        stream_key = f"{master_seed}:{domain_id}:{entity_id}".encode("utf-8")
        stream_hash = int.from_bytes(hashlib.sha256(stream_key).digest()[:8], "big") & 0x7FFFFFFFFFFFFFFF
        from src.core.randomness import SeededRandom
        return SeededRandom(seed=stream_hash, stream_name=f"{domain_id}:{entity_id}")
