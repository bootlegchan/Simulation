"""Prolonged Communal Gatherings, Tournaments, Conclaves, and Festivals."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Set, Any, Dict, List, Optional
import uuid

class GatheringType(str, Enum):
    GUILD_CONCLAVE = "GUILD_CONCLAVE"
    VILLAGE_TOURNAMENT = "VILLAGE_TOURNAMENT"
    THEATRICAL_PAGEANT = "THEATRICAL_PAGEANT"
    SOLSTICE_FESTIVAL = "SOLSTICE_FESTIVAL"

    @classmethod
    def _missing_(cls, value: object) -> Any:
        if isinstance(value, str):
            normalized = value.upper()
            pseudo = str.__new__(cls, normalized)
            pseudo._value_ = normalized
            pseudo._name_ = normalized
            return pseudo
        return None

@dataclass
class GatheringDefinition:
    gathering_type: str
    name: str
    description: str = ""
    duration_ticks: int = 240
    attendee_capacity: int = 50

    def to_dict(self) -> Dict[str, Any]:
        return {
            "gathering_type": self.gathering_type,
            "name": self.name,
            "description": self.description,
            "duration_ticks": self.duration_ticks,
            "attendee_capacity": self.attendee_capacity
        }

class GatheringRegistry:
    """Central registry of public gatherings and civic festivals."""
    _instance: Optional["GatheringRegistry"] = None

    @classmethod
    def get_instance(cls) -> "GatheringRegistry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.definitions: Dict[str, GatheringDefinition] = {
            "GUILD_CONCLAVE": GatheringDefinition("GUILD_CONCLAVE", "Quarterly Guildmasters Trade Conclave"),
            "VILLAGE_TOURNAMENT": GatheringDefinition("VILLAGE_TOURNAMENT", "Grand Settlement Athletics & Bocce Tournament"),
            "THEATRICAL_PAGEANT": GatheringDefinition("THEATRICAL_PAGEANT", "Epic Folk Ballad & Theatrical Pageant"),
            "SOLSTICE_FESTIVAL": GatheringDefinition("SOLSTICE_FESTIVAL", "Midsummer Solstice Festival"),
        }

    def register_gathering(self, definition: GatheringDefinition) -> None:
        self.definitions[definition.gathering_type.upper()] = definition

    def get_gathering(self, g_type: Any) -> Optional[GatheringDefinition]:
        gt_str = g_type.value if hasattr(g_type, "value") else str(g_type)
        return self.definitions.get(gt_str.upper())
    def execute_gathering_benefits(self, gathering_type: str, attendee: Any, context: Any, current_tick: int) -> Dict[str, Any]:
        """Applies dynamic multi-attribute benefits when attending communal gatherings via DynamicMultiAttributeBenefitEngine."""
        gt_u = gathering_type.upper()
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
        room_id = getattr(attendee, "location_id", "room_village_square")

        from src.economy.dynamic_benefits import DynamicMultiAttributeBenefitEngine
        dyn_eng = context.get_service("dynamic_benefit_engine") if (context and hasattr(context, "get_service")) else DynamicMultiAttributeBenefitEngine.get_instance()
        resolved_b = dyn_eng.resolve_gathering_benefits(gathering_type, room_id, attendee, context) if dyn_eng else {}

        s_rel = float(resolved_b.get("social_relief", 30.0))
        c_boost = float(resolved_b.get("contentment_boost", 10.0))
        st_rel = float(resolved_b.get("stress_relief", 0.0))
        p_boost = float(resolved_b.get("pride_boost", 0.0))
        e_rec = float(resolved_b.get("energy_recovery", 0.0))
        h_rel = float(resolved_b.get("free_feast_hunger_relief", 0.0))
        xp_gain = float(resolved_b.get("trade_skill_xp", 0.0))
        pad_imp = float(resolved_b.get("pad_pleasure_impulse", 0.0))

        attendee.needs["social"] = min(100.0, float(attendee.needs.get("social", 50.0)) + s_rel)
        if c_boost != 0:
            attendee.adjust_feeling("contentment", c_boost)
        if st_rel != 0:
            attendee.adjust_feeling("stress", st_rel)
        if p_boost != 0:
            attendee.adjust_feeling("pride", p_boost)
        if e_rec != 0:
            attendee.needs["energy"] = min(100.0, float(attendee.needs.get("energy", 80.0)) + e_rec)
        if h_rel != 0:
            attendee.needs["hunger"] = max(0.0, float(attendee.needs.get("hunger", 0.0)) - h_rel)
        if xp_gain > 0 and hasattr(attendee, "skills") and isinstance(attendee.skills, dict):
            p_skill = attendee.get_primary_skill() if hasattr(attendee, "get_primary_skill") else "crafting"
            attendee.skills[p_skill] = min(100.0, attendee.skills.get(p_skill, 50.0) + xp_gain)
        if pad_imp != 0 and hasattr(attendee, "affective_state") and hasattr(attendee.affective_state, "apply_impulse"):
            attendee.affective_state.apply_impulse(pad_imp, -0.10, 0.10)

        g_def = self.get_gathering(gathering_type)
        g_name = g_def.name if g_def else gathering_type
        summary = f"Participated in {g_name} at {room_id} (Dynamic Benefits: social +{s_rel:.1f}, contentment +{c_boost:.1f})."

        if hasattr(attendee, "record_biographical_entry"):
            attendee.record_biographical_entry(current_tick, time_iso, "COMMUNAL_GATHERING_ATTENDED", summary)

        return {"success": True, "gathering_type": gt_u, "summary": summary}

        if hasattr(attendee, "record_biographical_entry"):
            attendee.record_biographical_entry(current_tick, time_iso, "COMMUNAL_GATHERING_ATTENDED", summary)

        return {"success": True, "gathering_type": gt_u, "summary": summary}
