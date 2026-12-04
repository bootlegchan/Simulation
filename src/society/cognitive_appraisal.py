"""
Cognitive Appraisal Engine (Ortony-Clore-Collins OCC & Lazarus Model).
Evaluates sensory events against an agent's active goals, moral standards,
and relational attitudes to calculate 3D PAD emotion spikes.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
import math

from src.entities.affective_state import AffectiveState


@dataclass
class EventAppraisalResult:
    event_type: str
    goal_desirability: float     # [-1.0, +1.0]
    moral_praiseworthiness: float # [-1.0, +1.0]
    relational_attitude: float   # [-1.0, +1.0]
    delta_pad: Tuple[float, float, float]
    intensity: float
    emergent_emotion: str


class CognitiveAppraisalEngine:
    """
    Central Cognitive Appraisal Subsystem.
    Evaluates events dynamically to elicit tailored emotion spikes.
    """

    _instance: Optional["CognitiveAppraisalEngine"] = None

    @classmethod
    def get_instance(cls) -> "CognitiveAppraisalEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.appraisal_history: List[Dict[str, Any]] = []

    def appraise_event(
        self,
        agent: Any,
        event_type: str,
        actor: Optional[Any] = None,
        goal_impact: float = 0.0,
        moral_impact: float = 0.0,
        context: Any = None,
        tick: int = 0
    ) -> EventAppraisalResult:
        """
        Appraises an incoming event against agent's Big Five personality, active goals, and dyadic relationships.
        """
        # Get or create agent's AffectiveState
        if not hasattr(agent, "affective_state") or agent.affective_state is None:
            p_profile = getattr(agent, "personality", {}) or {}
            agent.affective_state = AffectiveState(
                npc_id=agent.id,
                openness=float(p_profile.get("openness", 0.5)),
                conscientiousness=float(p_profile.get("conscientiousness", 0.5)),
                extraversion=float(p_profile.get("extraversion", 0.5)),
                agreeableness=float(p_profile.get("agreeableness", 0.5)),
                neuroticism=float(p_profile.get("neuroticism", 0.5))
            )

        aff_state: AffectiveState = agent.affective_state

        # 1. Relational Attitude
        rel_attitude = 0.0
        if actor and actor.id != agent.id:
            from src.society.subjective_perception import SubjectivePerceptionEngine
            subj_eng = SubjectivePerceptionEngine.get_instance()
            imp = subj_eng.get_impression(agent.id, actor.id)
            rel_attitude = (imp.moral_purity - 50.0) / 50.0 - (imp.criminal_association / 100.0)

        # 2. Personality Appraisal Adjustments
        adjusted_goal = goal_impact
        if goal_impact < 0.0:
            adjusted_goal *= (1.0 + aff_state.neuroticism * 0.6)

        adjusted_moral = moral_impact
        if moral_impact < 0.0:
            adjusted_moral *= (1.0 + aff_state.agreeableness * 0.4)

        # 3. Calculate 3D PAD Delta Vector
        delta_p = (adjusted_goal * 0.6) + (rel_attitude * 0.4)
        delta_a = (abs(adjusted_goal) * 0.5) + (abs(adjusted_moral) * 0.5)
        delta_d = (adjusted_moral * 0.5) + (adjusted_goal * 0.3) + (rel_attitude * 0.2)

        delta_p = max(-1.0, min(1.0, delta_p))
        delta_a = max(-1.0, min(1.0, delta_a))
        delta_d = max(-1.0, min(1.0, delta_d))

        intensity = min(100.0, (abs(delta_p) + abs(delta_a) + abs(delta_d)) * 33.3)

        # 4. Map to emergent spike emotion label
        if delta_p > 0.3 and delta_d > 0.2:
            spike_label = "TRIUMPHANT_JOY"
        elif delta_p < -0.3 and delta_d < -0.3:
            spike_label = "HELPLESS_FEAR"
        elif delta_p < -0.3 and delta_d > 0.2:
            spike_label = "RIGHTEOUS_RAGE"
        elif delta_p < -0.4 and delta_a < 0.0:
            spike_label = "DEPRESSIVE_LOSS"
        else:
            spike_label = "AFFECTIVE_ALERT"

        aff_state.add_fleeting_spike(
            emotion_type=spike_label,
            intensity=intensity,
            pad_impact=(delta_p, delta_a, delta_d),
            current_tick=tick
        )

        res = EventAppraisalResult(
            event_type=event_type,
            goal_desirability=round(adjusted_goal, 2),
            moral_praiseworthiness=round(adjusted_moral, 2),
            relational_attitude=round(rel_attitude, 2),
            delta_pad=(round(delta_p, 3), round(delta_a, 3), round(delta_d, 3)),
            intensity=round(intensity, 1),
            emergent_emotion=spike_label
        )

        self.appraisal_history.append({
            "tick": tick,
            "agent_id": agent.id,
            "event_type": event_type,
            "spike": spike_label,
            "intensity": round(intensity, 1)
        })

        return res