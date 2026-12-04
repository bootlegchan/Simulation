"""
Visual Translation Adapter & Multi-Subscriber Machine-Readable Stream Layer.
Translates human-readable simulation metrics into 3D Cartesian vectors, quaternions,
and packed byte payloads for 3D visual renderers (Unity, Unreal Engine 5, WebGL).
"""

from dataclasses import dataclass, field
from enum import Enum
import json
import math
import threading
from typing import Any, Dict, List, Optional
from pathlib import Path


class VisualStreamMode(str, Enum):
    CONTINUOUS_REALTIME = "CONTINUOUS_REALTIME"  # 30–60+ Hz live rendering
    EVENT_DRIVEN_STEP = "EVENT_DRIVEN_STEP"      # Per-tick / step inspector
    HEADLESS_WARP = "HEADLESS_WARP"              # 0 Hz completely disabled (0% CPU waste)


@dataclass
class VisualStreamConfig:
    enabled: bool = True
    mode: VisualStreamMode = VisualStreamMode.CONTINUOUS_REALTIME
    frequency_hz: float = 60.0
    coordinate_system: str = "RIGHT_HANDED_Y_UP"  # OpenGL/Unity Y-Up or Unreal Z-Up
    unit_scale: str = "METERS"
    enable_dirty_bitmask: bool = True


@dataclass
class VisualTransformPayload:
    id: str
    type: str  # CHARACTER, FIXTURE, ITEM
    pos_m: List[float]  # [X, Y, Z]
    rot_quat: List[float]  # [Qx, Qy, Qz, Qw]
    heading_deg: float
    speed_mps: float
    bounds_extent_m: List[float]  # [Length, Width, Height]
    parent_id: str
    dirty_mask: int = 0xFF  # 0x01 Pos, 0x02 Rot, 0x04 Temp, 0x08 Gear
    affective_state: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        res = {
            "id": self.id,
            "type": self.type,
            "pos_m": [round(v, 3) for v in self.pos_m],
            "rot_quat": [round(v, 4) for v in self.rot_quat],
            "heading_deg": round(self.heading_deg, 1),
            "speed_mps": round(self.speed_mps, 2),
            "bounds_m": [round(v, 3) for v in self.bounds_extent_m],
            "parent_id": self.parent_id,
            "dirty_mask": self.dirty_mask
        }
        if self.affective_state:
            res["affective_state"] = self.affective_state
        return res


class SpatialTelemetryAdapter:
    """
    Central Visual Translation Adapter.
    Translates human simulation metrics into 3D render engine payloads.
    Protects deterministic simulation kernel with thread-safe read locks and 0 PRNG draws.
    """

    _instance: Optional["SpatialTelemetryAdapter"] = None
    _lock = threading.RLock()

    @classmethod
    def get_instance(cls) -> "SpatialTelemetryAdapter":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[VisualStreamConfig] = None):
        self.config = config or VisualStreamConfig()
        self.subscribers: Dict[str, Dict[str, Any]] = {}
        self.last_emitted_tick: int = -1
        self.total_telemetry_frames_emitted: int = 0

    def register_client_handshake(
        self,
        client_id: str,
        client_type: str = "UNITY_3D",
        requested_frequency_hz: float = 60.0,
        coordinate_system: str = "RIGHT_HANDED_Y_UP"
    ) -> Dict[str, Any]:
        """Handles client handshake and frequency negotiation."""
        with self._lock:
            self.subscribers[client_id] = {
                "client_type": client_type,
                "requested_frequency_hz": requested_frequency_hz,
                "coordinate_system": coordinate_system,
                "active": True
            }
            # Adjust global frequency mode based on highest active subscriber
            if requested_frequency_hz > 0.0:
                self.config.mode = VisualStreamMode.CONTINUOUS_REALTIME
                self.config.frequency_hz = max(self.config.frequency_hz, requested_frequency_hz)
            return {
                "status": "NEGOTIATED",
                "client_id": client_id,
                "negotiated_frequency_hz": self.config.frequency_hz,
                "engine_mode": self.config.mode.value
            }

    def heading_to_quaternion(self, heading_deg: float, coord_system: str = "RIGHT_HANDED_Y_UP") -> List[float]:
        """Converts human compass heading degrees into 3D unit quaternions [Qx, Qy, Qz, Qw]."""
        rad = math.radians(heading_deg)
        half_rad = rad / 2.0
        # Yaw around Y-axis (Up axis)
        qx = 0.0
        qy = math.sin(half_rad)
        qz = 0.0
        qw = math.cos(half_rad)
        return [qx, qy, qz, qw]

    def build_telemetry_frame(self, context: Any, current_tick: int) -> Optional[Dict[str, Any]]:
        """
        Thread-safe telemetry frame assembly.
        Consumes ZERO PRNG draws and does NOT mutate simulation state.
        """
        if not self.config.enabled or self.config.mode == VisualStreamMode.HEADLESS_WARP:
            return None  # 0 Hz Headless Mode -> Zero CPU Waste

        with self._lock:
            from src.core.spatial_kinematics import SpatialKinematicsEngine
            from src.entities.physical_profile import PhysicalProfileRegistry

            kin_eng = SpatialKinematicsEngine.get_instance()
            phys_reg = PhysicalProfileRegistry.get_instance()

            payloads: List[Dict[str, Any]] = []

            # 1. Process NPCs
            if hasattr(context, "npcs") and context.npcs:
                for npc_id, npc in context.npcs.items():
                    if not getattr(npc, "is_alive", True):
                        continue
                    t = kin_eng.get_transform(npc_id, default_room=npc.location_id)
                    prof = phys_reg.get_npc_profile(npc_id)
                    quat = self.heading_to_quaternion(t.heading_deg, self.config.coordinate_system)

                    aff_data = npc.affective_state.to_dict() if hasattr(npc, "affective_state") and npc.affective_state else None
                    if aff_data:
                        pad_vec = aff_data.get("pad_mood", [0.0, 0.0, 0.0])
                        p_val, a_val, d_val = pad_vec[0], pad_vec[1], pad_vec[2]
                        if a_val > 0.40 and p_val < -0.20:
                            aff_data["body_language_symptom"] = "BODY_LANGUAGE_TREMBLING_PANIC"
                        elif d_val > 0.40 and p_val < -0.20:
                            aff_data["body_language_symptom"] = "BODY_LANGUAGE_AGITATED_PACING"
                        elif p_val > 0.40 and d_val > 0.40:
                            aff_data["body_language_symptom"] = "BODY_LANGUAGE_CONFIDENT_STRIDE"
                        elif p_val < -0.30 and d_val < -0.30:
                            aff_data["body_language_symptom"] = "BODY_LANGUAGE_SLUMPED_GRIEF"
                        else:
                            aff_data["body_language_symptom"] = "BODY_LANGUAGE_RELAXED_COMPOSED" 
                    payloads.append(VisualTransformPayload(
                        id=npc_id,
                        type="CHARACTER",
                        pos_m=t.position_m.to_list(),
                        rot_quat=quat,
                        heading_deg=t.heading_deg,
                        speed_mps=t.speed_mps,
                        bounds_extent_m=[prof.shoulder_width_m, prof.height_m, prof.shoulder_width_m],
                        parent_id=npc.location_id,
                        dirty_mask=0x0F if t.dirty else 0x00,
                        affective_state=aff_data
                    ).to_dict())
                    t.dirty = False

            # 2. Process Interactive Objects
            if hasattr(context, "objects") and context.objects:
                for obj_id, obj in context.objects.items():
                    spec = phys_reg.get_object_spec(obj_id)
                    loc = getattr(obj, "location_id", "room_village_square")
                    payloads.append(VisualTransformPayload(
                        id=obj_id,
                        type="FIXTURE",
                        pos_m=[0.0, 0.0, 0.0],
                        rot_quat=[0.0, 0.0, 0.0, 1.0],
                        heading_deg=0.0,
                        speed_mps=0.0,
                        bounds_extent_m=[spec.length_m, spec.height_m, spec.width_m],
                        parent_id=loc,
                        dirty_mask=0x01
                    ).to_dict())

            self.last_emitted_tick = current_tick
            self.total_telemetry_frames_emitted += 1

            return {
                "tick": current_tick,
                "stream_mode": self.config.mode.value,
                "frequency_hz": self.config.frequency_hz,
                "coordinate_system": self.config.coordinate_system,
                "entity_count": len(payloads),
                "entities": payloads
            }