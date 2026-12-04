"""
Multi-Sensory Hearing & Olfactory Intercept Re-Orientation Subsystem.
Models multi-sensory hearing (acoustic doorway broadcasts) and olfactory field intercepts (airborne scents).
Re-orientates agent heading toward acoustic/scent sources to restore Line-of-Sight!
"""

from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Set, Tuple

from src.configuration.settings import SettingsRegistry


class SensoryAwarenessEngine:
    """
    Central Multi-Sensory Hearing & Olfactory Intercept Engine.
    Processes acoustic doorway broadcasts and airborne scent diffusion,
    triggering heading re-orientation toward signal sources to break blind spots and restore LoS.
    """
    _instance: Optional["SensoryAwarenessEngine"] = None

    @classmethod
    def get_instance(cls) -> "SensoryAwarenessEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.acoustic_intercepts_count: int = 0
        self.olfactory_intercepts_count: int = 0

    def clear(self) -> None:
        self.acoustic_intercepts_count = 0
        self.olfactory_intercepts_count = 0

    def process_room_acoustic_and_scent_intercepts(
        self,
        listener: Any,
        context: Any,
        tick: int = 0
    ) -> Dict[str, Any]:
        """
        Evaluates room-level acoustic broadcasts and airborne scents:
        1. If acoustic noise or scent intensity >= 15.0 in an adjacent connected room:
        2. Re-orientates listener's heading (`heading_deg`) toward the source room direction!
        3. Restores visual Line-of-Sight by eliminating blind spot angle offset.
        """
        curr_room = getattr(listener, "location_id", None)
        if not curr_room or not context:
            return {"reoriented": False}

        kin_eng = context.get_service("spatial_kinematics_engine") if hasattr(context, "get_service") else None
        if not kin_eng or not hasattr(kin_eng, "project_spatial_range_intercept"):
            return {"reoriented": False}

        # Query range intercepts for acoustic broadcasts and scent fields
        intercepts = kin_eng.project_spatial_range_intercept(
            source_room=curr_room,
            signal_type="ACOUSTIC_BROADCAST",
            base_intensity=100.0,
            max_range_m=30.0,
            context=context
        )

        field_eng = context.get_service("field_diffusion_engine") if hasattr(context, "get_service") else None

        strongest_source_room = None
        highest_intensity = 0.0
        signal_type = "ACOUSTIC"

        for inter in intercepts:
            rm_id = inter.get("room_id")
            if rm_id == curr_room:
                continue

            intensity = float(inter.get("perceived_intensity", 0.0))
            if field_eng and hasattr(field_eng, "get_field_intensity"):
                scent_val = field_eng.get_field_intensity(rm_id, "scent")
                if scent_val > intensity:
                    intensity = scent_val
                    signal_type = "OLFACTORY"

            if intensity >= 15.0 and intensity > highest_intensity:
                highest_intensity = intensity
                strongest_source_room = rm_id

        if not strongest_source_room:
            return {"reoriented": False}

        # Re-orientate listener heading toward strongest source room direction!
        t_list = kin_eng.get_transform(listener.id, curr_room)
        layout = getattr(kin_eng, "town_layout", None)

        if layout and hasattr(layout, "buildings"):
            # Calculate heading angle toward source building / room position
            source_pos = None
            for bldg in layout.buildings.values():
                if bldg.building_id in strongest_source_room or strongest_source_room in bldg.building_id:
                    source_pos = bldg.position_m
                    break

            if source_pos:
                dx = source_pos.x - t_list.position_m.x
                dy = source_pos.y - t_list.position_m.y
                if dx != 0.0 or dy != 0.0:
                    t_list.heading_deg = math.degrees(math.atan2(dx, dy)) % 360.0

        if signal_type == "ACOUSTIC":
            self.acoustic_intercepts_count += 1
        else:
            self.olfactory_intercepts_count += 1

        time_iso = context.clock.current_virtual_time_iso if (context and hasattr(context, "clock")) else ""
        if hasattr(listener, "record_biographical_entry") and highest_intensity >= 30.0:
            listener.record_biographical_entry(
                tick, time_iso, "SENSORY_REORIENTATION",
                f"Detected multi-sensory {signal_type.lower()} signal (intensity: {highest_intensity:.1f}) from {strongest_source_room}; turned heading toward source."
            )

        return {
            "reoriented": True,
            "signal_type": signal_type,
            "source_room": strongest_source_room,
            "intensity": round(highest_intensity, 1),
            "new_heading_deg": round(t_list.heading_deg, 1)
        }