"""
Affective State Core Subsystem.
Implements the 4-Layer Affective Hierarchy:
1. Personality Baselines (OCEAN)
2. Continuous 3D Mood Space (PAD: Pleasure, Arousal, Dominance)
3. Fleeting Emotion Spikes & Emergent Blends
4. Exponential Differential Decay Dynamics
"""

from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class FleetingEmotionSpike:
    emotion_type: str
    intensity: float  # 0.0 to 100.0
    pad_impact: Tuple[float, float, float]  # (delta_P, delta_A, delta_D)
    tick_acquired: int
    decay_half_life_ticks: int = 30  # Default 30 ticks (30 minutes)

    def is_expired(self, current_tick: int) -> bool:
        return (current_tick - self.tick_acquired) > (self.decay_half_life_ticks * 4)

    def get_current_intensity(self, current_tick: int) -> float:
        dt = max(0, current_tick - self.tick_acquired)
        lambda_val = math.log(2) / max(1.0, float(self.decay_half_life_ticks))
        return self.intensity * math.exp(-lambda_val * dt)


@dataclass
class AffectiveState:
    """
    Continuous 3D PAD Affective State for an NPC.
    Translates Big Five personality traits into baseline mood anchors,
    processes dynamic PAD mood shifts, handles fleeting emotion spikes,
    and maps continuous PAD coordinates to 10 discrete legacy feeling scalars.
    """

    npc_id: str
    openness: float = 0.5
    conscientiousness: float = 0.5
    extraversion: float = 0.5
    agreeableness: float = 0.5
    neuroticism: float = 0.5

    # Continuous 3D PAD Mood Vector [-1.0, +1.0]
    pleasure: float = 0.0
    arousal: float = 0.0
    dominance: float = 0.0

    # Active fleeting impulse spikes
    active_spikes: List[FleetingEmotionSpike] = field(default_factory=list)
    last_decay_tick: int = 0

    def __post_init__(self):
        # Calculate default baseline mood anchor (P0, A0, D0) from Big Five personality traits
        self.p_baseline = self._clamp_pad((self.extraversion * 0.4) + (self.agreeableness * 0.3) - (self.neuroticism * 0.5))
        self.a_baseline = self._clamp_pad((self.extraversion * 0.5) + (self.neuroticism * 0.3) - (self.conscientiousness * 0.2))
        self.d_baseline = self._clamp_pad((self.extraversion * 0.4) + (self.conscientiousness * 0.3) - (self.neuroticism * 0.4))

        if self.pleasure == 0.0 and self.arousal == 0.0 and self.dominance == 0.0:
            self.pleasure = self.p_baseline
            self.arousal = self.a_baseline
            self.dominance = self.d_baseline

    @staticmethod
    def _clamp_pad(val: float) -> float:
        return max(-1.0, min(1.0, float(val)))

    def apply_impulse(self, delta_p: float, delta_a: float, delta_d: float) -> None:
        """Applies immediate impulse delta to current 3D PAD mood vector."""
        self.pleasure = self._clamp_pad(self.pleasure + delta_p)
        self.arousal = self._clamp_pad(self.arousal + delta_a)
        self.dominance = self._clamp_pad(self.dominance + delta_d)

    def add_fleeting_spike(
        self,
        emotion_type: str,
        intensity: float,
        pad_impact: Tuple[float, float, float],
        current_tick: int,
        decay_half_life_ticks: int = 30
    ) -> None:
        """Adds a fleeting impulse spike and applies immediate PAD mood shift."""
        spike = FleetingEmotionSpike(
            emotion_type=emotion_type,
            intensity=min(100.0, max(5.0, intensity)),
            pad_impact=pad_impact,
            tick_acquired=current_tick,
            decay_half_life_ticks=decay_half_life_ticks
        )
        self.active_spikes.append(spike)
        # Scale impulse by intensity / 100.0
        weight = intensity / 100.0
        self.apply_impulse(pad_impact[0] * weight, pad_impact[1] * weight, pad_impact[2] * weight)

    def apply_decay(self, current_tick: int, mood_half_life_ticks: int = 2880) -> None:
        """
        Executes exponential differential decay of PAD mood toward baseline anchor (P0, A0, D0)
        and evicts/decays expired fleeting impulse spikes.
        """
        if current_tick <= self.last_decay_tick:
            return

        dt = current_tick - self.last_decay_tick
        self.last_decay_tick = current_tick

        # Exponential decay rate for background mood (default half-life 48 hours = 2880 ticks)
        lambda_mood = math.log(2) / max(1.0, float(mood_half_life_ticks))
        decay_factor = math.exp(-lambda_mood * dt)

        self.pleasure = self._clamp_pad(self.p_baseline + (self.pleasure - self.p_baseline) * decay_factor)
        self.arousal = self._clamp_pad(self.a_baseline + (self.arousal - self.a_baseline) * decay_factor)
        self.dominance = self._clamp_pad(self.d_baseline + (self.dominance - self.d_baseline) * decay_factor)

        # Evict expired spikes
        self.active_spikes = [s for s in self.active_spikes if not s.is_expired(current_tick)]

    def get_emergent_label(self) -> str:
        """
        Maps continuous 3D PAD coordinates [P, A, D] and active spikes into an emergent human emotion label.
        """
        p, a, d = self.pleasure, self.arousal, self.dominance

        if p > 0.3 and a > 0.2 and d > 0.2:
            return "JOYFUL_EXUBERANCE"
        elif p > 0.2 and a < -0.1 and d > 0.1:
            return "CALM_CONTENTMENT"
        elif p < -0.2 and a > 0.2 and d > 0.2:
            return "ANGER_INDIGNATION"
        elif p < -0.2 and a > 0.2 and d < -0.2:
            return "FEAR_PANIC"
        elif p < -0.4 and a > 0.1 and d < -0.4:
            return "RESENTFUL_DREAD"
        elif p < -0.2 and a < -0.1 and d < -0.2:
            return "DEPRESSIVE_GRIEF"
        elif p > 0.1 and a < -0.2 and abs(d) <= 0.2:
            return "BITTERSWEET_NOSTALGIA"
        elif p < -0.3 and d < -0.3:
            return "GUILT_AND_REMORSES"
        elif p > 0.3 and d > 0.4:
            return "PRIDE_AND_TRIUMPH"
        elif a > 0.4 and p > 0.1:
            return "PASSIONATE_EXCITEMENT"
        else:
            return "NEUTRAL_EQUILIBRIUM"

    def get_feelings_dict(self) -> Dict[str, float]:
        """
        Maps continuous 3D PAD vector coordinates to the legacy 10-scalar NPC feelings dictionary (0.0 to 100.0)
        for 100% backward compatibility with legacy drive strategies and UI views.
        """
        p, a, d = self.pleasure, self.arousal, self.dominance

        pos_p = max(0.0, p)
        neg_p = max(0.0, -p)
        pos_a = max(0.0, a)
        neg_a = max(0.0, -a)
        pos_d = max(0.0, d)
        neg_d = max(0.0, -d)

        contentment = (p + 1.0) * 50.0
        tenderness = (self.agreeableness * 40.0) + (pos_p * 60.0)
        drive_p = (pos_a * 50.0) + (pos_p * 50.0)
        loneliness = (neg_p * 40.0) + (neg_d * 30.0) + (self.extraversion * 30.0)
        stress = (neg_p * 40.0) + (pos_a * 40.0) + (neg_d * 20.0)
        jealousy = (neg_p * 40.0) + (pos_a * 30.0) + (neg_d * 30.0)
        guilt = (neg_p * 40.0) + (neg_d * 60.0)
        grief = (neg_p * 60.0) + (neg_a * 40.0)
        pride = (pos_p * 40.0) + (pos_d * 60.0)
        resentment = (neg_p * 50.0) + (pos_d * 30.0) + (pos_a * 20.0)

        return {
            "contentment": round(max(0.0, min(100.0, contentment)), 1),
            "tenderness": round(max(0.0, min(100.0, tenderness)), 1),
            "drive_p": round(max(0.0, min(100.0, drive_p)), 1),
            "loneliness": round(max(0.0, min(100.0, loneliness)), 1),
            "stress": round(max(0.0, min(100.0, stress)), 1),
            "jealousy": round(max(0.0, min(100.0, jealousy)), 1),
            "guilt": round(max(0.0, min(100.0, guilt)), 1),
            "grief": round(max(0.0, min(100.0, grief)), 1),
            "pride": round(max(0.0, min(100.0, pride)), 1),
            "resentment": round(max(0.0, min(100.0, resentment)), 1),
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "npc_id": self.npc_id,
            "pad_mood": [round(self.pleasure, 3), round(self.arousal, 3), round(self.dominance, 3)],
            "emergent_label": self.get_emergent_label(),
            "active_spikes_count": len(self.active_spikes),
            "legacy_feelings": self.get_feelings_dict()
        }