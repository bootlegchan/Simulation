"""
Somatic Memory Engine (Antonio Damasio's Somatic Marker Hypothesis).
Attaches 3D PAD bodily valence tags [P, A, D] to places, peers, and action types.
Re-activates visceral somatic signals upon recall to inject utility friction into Softmax choice paths.
Moddable via data/settings/cognitive_architecture.json.
"""

from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Tuple
from src.configuration.settings import SettingsRegistry


@dataclass
class SomaticMarker:
    entity_id: str             # Location ID, Peer NPC ID, or Action Type
    association_type: str      # LOCATION, PEER, ACTION
    pleasure: float            # [-1.0, +1.0]
    arousal: float             # [-1.0, +1.0]
    dominance: float           # [-1.0, +1.0]
    recall_frequency: int = 1
    last_recalled_tick: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "association_type": self.association_type,
            "somatic_pad": [round(self.pleasure, 3), round(self.arousal, 3), round(self.dominance, 3)],
            "recall_frequency": self.recall_frequency,
            "last_recalled_tick": self.last_recalled_tick
        }


class SomaticMemoryEngine:
    """
    Central Somatic Memory Subsystem.
    Manages Damasio somatic markers and calculates visceral utility biases for UtilityEvaluator.
    """

    _instance: Optional["SomaticMemoryEngine"] = None

    @classmethod
    def get_instance(cls) -> "SomaticMemoryEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        # agent_id -> { entity_id -> SomaticMarker }
        self.somatic_index: Dict[str, Dict[str, SomaticMarker]] = {}

    def _get_cfg(self) -> Dict[str, Any]:
        cog_cfg = SettingsRegistry.get_instance().get("cognitive_architecture") or {}
        return cog_cfg.get("cognitive_architecture", {}).get("somatic_markers", {})

    def register_somatic_marker(
        self,
        agent_id: str,
        entity_id: str,
        pad_valence: Tuple[float, float, float],
        association_type: str = "LOCATION",
        tick: int = 0
    ) -> SomaticMarker:
        if agent_id not in self.somatic_index:
            self.somatic_index[agent_id] = {}

        cfg = self._get_cfg()
        w_new = float(cfg.get("moving_average_weight_new", 0.40))
        w_old = float(cfg.get("moving_average_weight_old", 0.60))

        p, a, d = pad_valence
        markers = self.somatic_index[agent_id]

        if entity_id not in markers:
            markers[entity_id] = SomaticMarker(
                entity_id=entity_id,
                association_type=association_type,
                pleasure=max(-1.0, min(1.0, p)),
                arousal=max(-1.0, min(1.0, a)),
                dominance=max(-1.0, min(1.0, d)),
                recall_frequency=1,
                last_recalled_tick=tick
            )
        else:
            m = markers[entity_id]
            m.pleasure = max(-1.0, min(1.0, (m.pleasure * w_old) + (p * w_new)))
            m.arousal = max(-1.0, min(1.0, (m.arousal * w_old) + (a * w_new)))
            m.dominance = max(-1.0, min(1.0, (m.dominance * w_old) + (d * w_new)))
            m.recall_frequency += 1
            m.last_recalled_tick = tick

        return markers[entity_id]

    def get_somatic_marker(self, agent_id: str, entity_id: str) -> Optional[SomaticMarker]:
        return self.somatic_index.get(agent_id, {}).get(entity_id)

    def calculate_somatic_utility_bias(self, agent: Any, target_entity_id: str) -> float:
        """
        Calculates visceral somatic utility friction or boost (U_somatic) for a choice target.
        Negative pleasure/dominance (fear/resource_claim memories) injects utility friction (e.g. -25.0).
        Positive pleasure/dominance injects utility boost (e.g. +20.0).
        """
        marker = self.get_somatic_marker(getattr(agent, "id", str(agent)), target_entity_id)
        if not marker:
            return 0.0

        cfg = self._get_cfg()
        mult_p = float(cfg.get("pleasure_utility_multiplier", 20.0))
        mult_d = float(cfg.get("dominance_utility_multiplier", 15.0))
        mult_a = float(cfg.get("anxiety_arousal_penalty", 10.0))

        p, a, d = marker.pleasure, marker.arousal, marker.dominance

        # Visceral friction formula: positive when pleasant & controlled; negative when distressing & helpless
        bias = (p * mult_p) + (d * mult_d) - (a * mult_a if p < 0 else 0.0)
        return round(bias, 2)

    def process_sleep_consolidation_and_somatic_rewiring(self, agent: Any, current_tick: int) -> Dict[str, Any]:
        """Subconscious dream consolidation & Damasio somatic marker rewiring during sleep."""
        agent_id = getattr(agent, "id", str(agent))
        markers = self.somatic_index.get(agent_id, {})
        if not markers:
            return {"consolidated_count": 0, "nightmare": False}

        hunger = float(getattr(agent, "needs", {}).get("hunger", 0.0))
        stress = float(getattr(agent, "needs", {}).get("fatigue", 0.0))
        is_nightmare = (stress > 65.0 or hunger > 50.0)

        consolidated = 0
        for entity_id, marker in list(markers.items()):
            consolidated += 1
            if is_nightmare:
                # Nightmares lock in visceral fear marker
                marker.arousal = min(1.0, round(marker.arousal + 0.15, 2))
                marker.pleasure = max(-1.0, round(marker.pleasure - 0.10, 2))
            else:
                # Restful sleep decays acute anxiety toward baseline
                marker.arousal = max(0.0, round(marker.arousal * 0.85, 2))
                marker.pleasure = round(marker.pleasure * 0.90, 2)

        return {"consolidated_count": consolidated, "nightmare": is_nightmare}
