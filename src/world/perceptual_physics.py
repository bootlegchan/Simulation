
from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

@dataclass
class SoundEvent:
    sound_id: str
    source_room_id: str
    source_npc_id: Optional[str]
    event_type: str
    decibels_at_source: float = 60.0
    description: str = ""
    tick: int = 0

@dataclass
class ScentParticleField:
    scent_id: str
    source_room_id: str
    aroma_type: str = "BREAD_BAKING"
    intensity: float = 100.0
    somatic_utility_boost: float = 25.0
    tick: int = 0

@dataclass
class VisualObservation:
    observation_id: str
    observer_id: str
    target_id: str
    observation_type: str = "ATTIRE_PRESTIGE"
    description: str = ""
    lux_level: float = 100.0
    tick: int = 0

@dataclass
class GustatoryExperience:
    experience_id: str
    consumer_id: str
    item_def_id: str
    flavor_profile: str = "SAVORY"
    craftsmanship_quality: float = 0.85
    pleasure_shift: float = 0.20
    tick: int = 0

@dataclass
class HapticTouchExperience:
    experience_id: str
    npc_id: str
    contact_type: str = "INTERPERSONAL_AFFECTION"
    surface_or_partner_id: str = ""
    intensity: float = 100.0
    description: str = ""
    tick: int = 0

class PerceptualPhysicsEngine:

    _instance: Optional["PerceptualPhysicsEngine"] = None

    @classmethod
    def get_instance(cls) -> "PerceptualPhysicsEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.active_scent_fields: List[ScentParticleField] = []
        self.recent_visual_observations: List[VisualObservation] = []
        self.gustatory_history: List[GustatoryExperience] = []
        self.haptic_history: List[HapticTouchExperience] = []

        self.total_sounds_propagated: int = 0
        self.total_scents_diffused: int = 0
        self.total_visual_observations: int = 0
        self.total_tastes_evaluated: int = 0
        self.total_touches_evaluated: int = 0

    def clear(self) -> None:
        self.active_scent_fields.clear()
        self.recent_visual_observations.clear()
        self.gustatory_history.clear()
        self.haptic_history.clear()
        self.total_sounds_propagated = 0
        self.total_scents_diffused = 0
        self.total_visual_observations = 0
        self.total_tastes_evaluated = 0
        self.total_touches_evaluated = 0

    def evaluate_visual_perception(
        self,
        observer_npc: Any,
        room_id: str,
        context: Any,
        tick: int = 0
    ) -> List[VisualObservation]:

        if not observer_npc or not room_id or not context or not hasattr(context, "npcs"):
            return []

        observations: List[VisualObservation] = []

        for target in context.npcs.values():
            if target.id == observer_npc.id or not getattr(target, "is_alive", True):
                continue
            if target.location_id != room_id:
                continue

            inv = getattr(target, "inventory", [])
            has_prestige_gear = any("toolkit" in getattr(i, "item_def_id", str(i)) or "seal" in getattr(i, "item_def_id", str(i)) or "gown" in getattr(i, "item_def_id", str(i)) for i in inv)

            if has_prestige_gear:
                obs_id = f"vis_{uuid.uuid4().hex[:8]}"
                desc = f"Observed {target.name} wearing fine prestige attire and carrying specialized tools in {room_id}."
                obs = VisualObservation(
                    observation_id=obs_id,
                    observer_id=observer_npc.id,
                    target_id=target.id,
                    observation_type="ATTIRE_PRESTIGE",
                    description=desc,
                    lux_level=100.0,
                    tick=tick
                )
                observations.append(obs)
                self.recent_visual_observations.append(obs)
                self.total_visual_observations += 1

                if hasattr(observer_npc, "affective_state") and observer_npc.affective_state:
                    observer_npc.affective_state.apply_impulse(0.10, 0.05, 0.05)

        return observations

    def emit_sound_event(
        self,
        source_room_id: str,
        event_type: str,
        decibels: float,
        description: str,
        source_npc_id: Optional[str] = None,
        context: Any = None,
        tick: int = 0
    ) -> List[str]:

        if not source_room_id or not context or not hasattr(context, "spatial_graph"):
            return [source_room_id]

        graph = context.spatial_graph
        perceived_rooms = [source_room_id]
        neighbors = graph.adj_list.get(source_room_id, set()) if hasattr(graph, "adj_list") else set()

        for n_id in neighbors:
            r_low = n_id.lower()
            attenuation = 25.0 if "fortress" in r_low or "hall" in r_low or "chapel" in r_low else 12.0
            perceived_dB = decibels - attenuation

            if perceived_dB >= 40.0:
                perceived_rooms.append(n_id)
                self.total_sounds_propagated += 1

                if hasattr(context, "npcs"):
                    for npc in context.npcs.values():
                        if npc.location_id == n_id and getattr(npc, "is_alive", True):
                            time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"
                            npc.record_biographical_entry(
                                tick, time_iso, "ACOUSTIC_PERCEPTION",
                                f"Heard acoustic sound event '{description}' ({perceived_dB:.0f}dB) echoing from adjacent {source_room_id}."
                            )

        return perceived_rooms

    def emit_scent_field(
        self,
        source_room_id: str,
        aroma_type: str,
        intensity: float = 100.0,
        somatic_utility_boost: float = 25.0,
        context: Any = None,
        tick: int = 0
    ) -> ScentParticleField:

        scent = ScentParticleField(
            scent_id=f"scent_{uuid.uuid4().hex[:8]}",
            source_room_id=source_room_id,
            aroma_type=aroma_type,
            intensity=intensity,
            somatic_utility_boost=somatic_utility_boost,
            tick=tick
        )
        self.active_scent_fields.append(scent)
        self.total_scents_diffused += 1

        if context and hasattr(context, "spatial_graph") and hasattr(context, "npcs"):
            neighbors = context.spatial_graph.adj_list.get(source_room_id, set()) if hasattr(context.spatial_graph, "adj_list") else set()
            affected_rooms = {source_room_id}.union(neighbors)

            for npc in context.npcs.values():
                if npc.location_id in affected_rooms and getattr(npc, "is_alive", True):
                    hunger = float(npc.needs.get("hunger", 0.0))
                    if hunger >= 30.0:
                        npc.needs["social"] = min(100.0, npc.needs.get("social", 50.0) + 5.0)
                        if hasattr(npc, "affective_state") and npc.affective_state:
                            npc.affective_state.apply_impulse(0.15, 0.10, 0.05)

        return scent

    def evaluate_gustatory_taste(
        self,
        consumer_npc: Any,
        item_def_id: str,
        flavor_profile: str = "SAVORY",
        quality: float = 0.85,
        context: Any = None,
        tick: int = 0
    ) -> GustatoryExperience:

        exp_id = f"gust_{uuid.uuid4().hex[:8]}"
        p_shift = 0.25 * quality
        if flavor_profile in ("SPICED", "SWEET"):
            p_shift += 0.10

        exp = GustatoryExperience(
            experience_id=exp_id,
            consumer_id=consumer_npc.id,
            item_def_id=item_def_id,
            flavor_profile=flavor_profile,
            craftsmanship_quality=quality,
            pleasure_shift=p_shift,
            tick=tick
        )
        self.gustatory_history.append(exp)
        self.total_tastes_evaluated += 1

        if hasattr(consumer_npc, "affective_state") and consumer_npc.affective_state:
            consumer_npc.affective_state.apply_impulse(p_shift, 0.05, 0.05)
        consumer_npc.adjust_feeling("contentment", 15.0 * quality)

        return exp

    def evaluate_tactile_touch(
        self,
        npc: Any,
        contact_type: str,
        surface_or_partner_id: str,
        intensity: float = 100.0,
        description: str = "",
        context: Any = None,
        tick: int = 0
    ) -> HapticTouchExperience:

        exp_id = f"hap_{uuid.uuid4().hex[:8]}"
        exp = HapticTouchExperience(
            experience_id=exp_id,
            npc_id=npc.id,
            contact_type=contact_type,
            surface_or_partner_id=surface_or_partner_id,
            intensity=intensity,
            description=description,
            tick=tick
        )
        self.haptic_history.append(exp)
        self.total_touches_evaluated += 1

        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"

        if contact_type == "INTERPERSONAL_AFFECTION":
            npc.adjust_feeling("tenderness", 20.0)
            npc.adjust_feeling("stress", -15.0)
            if hasattr(npc, "affective_state") and npc.affective_state:
                npc.affective_state.apply_impulse(0.30, 0.10, 0.10)
        elif contact_type == "THERMAL_CHILL":
            npc.adjust_feeling("stress", 10.0)
            npc.adjust_feeling("contentment", -10.0)
        elif contact_type == "PHYSICAL_STRIKE":
            npc.adjust_feeling("stress", 30.0)
            npc.adjust_feeling("resentment", 25.0)

        npc.record_biographical_entry(tick, time_iso, "HAPTIC_TOUCH_PERCEPTION", description or f"Experienced {contact_type} with {surface_or_partner_id}.")
        return exp
