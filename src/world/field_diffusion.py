"""
Continuous Fluid & Environmental Field Diffusion Engine.
Operates 100% on declarative configurations from data/settings/field_diffusion.json.
Models continuous room-to-room spatial field propagation, edge occlusion attenuation,
dissipation decay, and hazard safety reactions for agents.
"""

from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Set, Tuple

from src.configuration.settings import SettingsRegistry


class FieldDiffusionEngine:
    """
    Central Continuous Environmental Field Diffusion Engine.
    Propagates heat, smoke, gas, fluids, radiation, and scents across spatial graph edges.
    """
    _instance: Optional["FieldDiffusionEngine"] = None

    @classmethod
    def get_instance(cls) -> "FieldDiffusionEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        # room_id -> { field_id -> float_intensity }
        self.room_fields: Dict[str, Dict[str, float]] = {}

    def clear(self) -> None:
        self.room_fields.clear()

    def get_field_config(self) -> Dict[str, Any]:
        return SettingsRegistry.get_instance().get("field_diffusion").get("field_diffusion", {})

    def emit_field(self, room_id: str, field_id: str, intensity: float, context: Optional[Any] = None) -> None:
        """Emits or injects field intensity into a room node."""
        if not room_id or not field_id:
            return
        fields = self.room_fields.setdefault(room_id, {})
        fields[field_id] = min(100.0, max(0.0, fields.get(field_id, 0.0) + float(intensity)))

    def get_field_intensity(self, room_id: str, field_id: str) -> float:
        return round(self.room_fields.get(room_id, {}).get(field_id, 0.0), 2)

    def process_continuous_field_diffusion(self, context: Any, delta_ticks: int = 1) -> Dict[str, Any]:
        """
        Executes continuous field propagation across SpatialGraph edges:
        1. Diffuses field fractions to connected adjacent rooms.
        2. Applies dissipation decay per tick.
        3. Clears negligible field remnants (< 0.5 intensity).
        """
        if not context or not hasattr(context, "spatial_graph"):
            return {"active_rooms_count": len(self.room_fields)}

        graph = context.spatial_graph
        cfg = self.get_field_config()
        field_specs = cfg.get("environmental_fields", {})

        next_fields: Dict[str, Dict[str, float]] = {}

        for rm_id, f_dict in list(self.room_fields.items()):
            for f_id, intensity in list(f_dict.items()):
                if intensity <= 0.5:
                    continue

                spec = field_specs.get(f_id, {})
                diff_rate = float(spec.get("diffusion_rate", 0.20))
                diss_rate = float(spec.get("dissipation_rate", 0.10))
                prop_rules = cfg.get("propagation_rules", {})
                def_atten = float(prop_rules.get("default_edge_occlusion_attenuation", 0.50))
                attenuation = float(spec.get("edge_occlusion_attenuation", def_atten))

                # Dissipate current room intensity
                retained_intensity = intensity * ((1.0 - diss_rate) ** delta_ticks)
                if retained_intensity > 0.5:
                    next_fields.setdefault(rm_id, {})[f_id] = next_fields.get(rm_id, {}).get(f_id, 0.0) + retained_intensity

                # Diffuse fraction to neighbors along SpatialGraph
                diffused_amount = (intensity * diff_rate * (1.0 - attenuation)) / max(1, len(graph.adj_list.get(rm_id, [])))
                if diffused_amount > 0.5:
                    for neighbor in graph.adj_list.get(rm_id, []):
                        next_fields.setdefault(neighbor, {})[f_id] = next_fields.get(neighbor, {}).get(f_id, 0.0) + (diffused_amount * delta_ticks)

        self.room_fields = next_fields
        return {"active_rooms_count": len(self.room_fields)}

    def evaluate_hazard_reactions(self, npc: Any, context: Optional[Any] = None) -> Optional[Dict[str, Any]]:
        """
        Evaluates somatic hazard discomfort for an NPC in their current room node.
        Triggers emergency evacuation or safety reactions when field intensity exceeds hazard thresholds.
        """
        curr_room = getattr(npc, "location_id", None)
        if not curr_room or curr_room not in self.room_fields:
            return None

        cfg = self.get_field_config()
        specs = cfg.get("environmental_fields", {})

        for f_id, intensity in self.room_fields[curr_room].items():
            spec = specs.get(f_id, {})
            thresh = float(spec.get("hazard_threshold", 40.0))
            if intensity >= thresh:
                # Inflict somatic discomfort & hazard reaction
                if hasattr(npc, "adjust_feeling"):
                    npc.adjust_feeling("stress", 12.0)
                    npc.adjust_feeling("contentment", -10.0)

                tick = context.clock.current_tick if (context and hasattr(context, "clock")) else 0
                time_iso = context.clock.current_virtual_time_iso if (context and hasattr(context, "clock")) else ""

                if hasattr(npc, "record_biographical_entry"):
                    npc.record_biographical_entry(
                        tick, time_iso, "ENVIRONMENTAL_HAZARD_REACTION",
                        f"Encountered hazardous airborne {spec.get('name', f_id)} (intensity: {intensity:.1f}) in {curr_room}; seeking fresh air."
                    )

                return {
                    "hazard_detected": True,
                    "field_id": f_id,
                    "intensity": round(intensity, 1),
                    "reaction_drive": spec.get("reaction_drive", "rest")
                }

        return None