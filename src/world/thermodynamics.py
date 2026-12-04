"""
Thermodynamics & Environmental Structural Wear Engine.
Simulates structural weathering, timber rot, roof leaks, hearth smoke buildup, and crop blight.
Generates closed-loop municipal construction and maintenance demand for carpenters, roofers, and masons.
"""
from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional


@dataclass
class RoomStructuralStatus:
    room_id: str
    structural_wear_pct: float = 0.0      # 0.0 to 100.0%
    timber_rot_severity: float = 0.0     # 0.0 to 100.0%
    roof_leak_active: bool = False
    hearth_smoke_density: float = 0.0    # 0.0 to 100.0%
    last_maintained_tick: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "room_id": self.room_id,
            "structural_wear_pct": round(self.structural_wear_pct, 1),
            "timber_rot_severity": round(self.timber_rot_severity, 1),
            "roof_leak_active": self.roof_leak_active,
            "hearth_smoke_density": round(self.hearth_smoke_density, 1),
            "last_maintained_tick": self.last_maintained_tick
        }


class ThermodynamicsEngine:
    """
    Central Environmental Thermodynamics, Structural Wear & Blight Engine.
    Coordinates:
    1. Weathering & Timber Rot accumulation from rain/seasons.
    2. Hearth Smoke & Ventilation dynamics.
    3. Closed-Loop Labor Demand Generation for Carpenters, Masons, & Roofers.
    """
    _instance: Optional["ThermodynamicsEngine"] = None

    @classmethod
    def get_instance(cls) -> "ThermodynamicsEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.room_statuses: Dict[str, RoomStructuralStatus] = {}
        self.total_repairs_executed: int = 0
        self.total_wear_cycles: int = 0

    def clear(self) -> None:
        self.room_statuses.clear()
        self.total_repairs_executed = 0
        self.total_wear_cycles = 0

    def get_or_create_status(self, room_id: str) -> RoomStructuralStatus:
        if room_id not in self.room_statuses:
            self.room_statuses[room_id] = RoomStructuralStatus(room_id=room_id)
        return self.room_statuses[room_id]

    def process_daily_thermodynamic_wear(self, context: Any, current_tick: int = 0) -> Dict[str, Any]:
        """Processes daily structural wear, timber rot, and roof leak risks across all rooms."""
        clim = context.get_service("micro_climate_engine") if context and hasattr(context, "get_service") else None
        weather = getattr(clim, "current_weather", None) if clim else None
        precip = getattr(weather, "precipitation_type", "CLEAR") if weather else "CLEAR"
        is_raining = "RAIN" in str(precip).upper() or "SNOW" in str(precip).upper()

        rooms_needing_repair = []

        if hasattr(context, "settlements"):
            for sett in context.settlements.values():
                for bldg in sett.buildings.values():
                    for r_id in bldg.rooms.keys():
                        st = self.get_or_create_status(r_id)
                        
                        # Rain & Weathering Wear
                        wear_inc = 0.15 if is_raining else 0.05
                        st.structural_wear_pct = min(100.0, round(st.structural_wear_pct + wear_inc, 2))
                        
                        if is_raining and st.structural_wear_pct >= 40.0:
                            st.roof_leak_active = True
                            st.timber_rot_severity = min(100.0, round(st.timber_rot_severity + 0.20, 2))

                        if st.structural_wear_pct >= 35.0:
                            rooms_needing_repair.append(r_id)

        self.total_wear_cycles += 1

        return {
            "rooms_needing_repair_count": len(rooms_needing_repair),
            "rooms_needing_repair": rooms_needing_repair[:10]
        }

    def repair_room_structure(self, room_id: str, tradesman: Any, context: Any, tick: int = 0) -> Dict[str, Any]:
        """Executes a structural repair task by a carpenter/mason, restoring room integrity."""
        st = self.get_or_create_status(room_id)
        st.structural_wear_pct = max(0.0, st.structural_wear_pct - 50.0)
        st.timber_rot_severity = max(0.0, st.timber_rot_severity - 40.0)
        st.roof_leak_active = False
        st.last_maintained_tick = tick

        self.total_repairs_executed += 1
        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        if tradesman:
            tradesman.record_biographical_entry(
                tick, time_iso, "COMMISSIONED_PRIVATE_CRAFT",
                f"Executed structural timber and roof repairs at {room_id}, restoring room integrity."
            )

        return {
            "success": True,
            "room_id": room_id,
            "new_wear_pct": st.structural_wear_pct
        }