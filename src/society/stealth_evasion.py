"""
Stealth, Blind-Spot Evasion, and Covert Transgressive Utility Engine.
Models opportunistic line-of-sight evasion, blind-spot positioning, smoke/fog concealment,
and detection risk evaluation for covert/transgressive actions.
"""

from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Tuple

from src.configuration.settings import SettingsRegistry


class StealthEvasionEngine:
    """
    Central Stealth, Evasion, and Covert Opportunity Subsystem.
    Evaluates observer visual cones, environmental smoke concealment, and subterfuge skill
    to calculate stealth advantage and detection probability during covert actions.
    """
    _instance: Optional["StealthEvasionEngine"] = None

    @classmethod
    def get_instance(cls) -> "StealthEvasionEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.covert_executions_count: int = 0
        self.successful_evasions_count: int = 0
        self.detections_count: int = 0

    def clear(self) -> None:
        self.covert_executions_count = 0
        self.successful_evasions_count = 0
        self.detections_count = 0

    def calculate_stealth_opportunity(
        self,
        actor: Any,
        target_room_id: str,
        context: Any
    ) -> Dict[str, Any]:
        """
        Evaluates stealth viability for an actor in a room:
        1. Checks co-located room occupants.
        2. Checks if actor is in occupants' blind spots (behind 120° visual cone) or concealed by smoke/fog.
        3. Scales stealth score by actor's subterfuge skill and dark hooded cloak attire.
        """
        if not context or not hasattr(context, "npcs"):
            return {"stealth_score": 100.0, "detection_risk": 0.0, "unobserved": True, "co_located_count": 0}

        occupants = [n for n in context.npcs.values() if n.location_id == target_room_id and n.id != actor.id and getattr(n, "is_alive", True)]
        if not occupants:
            return {"stealth_score": 100.0, "detection_risk": 0.0, "unobserved": True, "co_located_count": 0}

        kin_eng = context.get_service("spatial_kinematics_engine") if hasattr(context, "get_service") else None
        if not kin_eng or not hasattr(kin_eng, "calculate_line_of_sight"):
            return {"stealth_score": 50.0, "detection_risk": 0.30, "unobserved": False, "co_located_count": len(occupants)}

        actor_transform = kin_eng.get_transform(actor.id, target_room_id)
        subterfuge_skill = float(getattr(actor, "skills", {}).get("subterfuge", 15.0)) / 100.0
        attire_style = getattr(actor, "attire_style_id", "") or ""

        cloak_bonus = 0.35 if attire_style == "SMUGGLER_HOODED_CLOAK" else 0.0

        alert_observers = 0
        blind_spot_observers = 0

        for obs in occupants:
            obs_transform = kin_eng.get_transform(obs.id, target_room_id)
            los_res = kin_eng.calculate_line_of_sight(
                obs_transform.position_m,
                actor_transform.position_m,
                observer_heading_deg=obs_transform.heading_deg,
                room_id=target_room_id,
                context=context
            )

            if los_res.get("has_line_of_sight", True):
                alert_observers += 1
            elif los_res.get("in_blind_spot", False):
                blind_spot_observers += 1

        unobserved = (alert_observers == 0)
        base_risk = (alert_observers * 0.25) / max(1, len(occupants))
        mitigated_risk = max(0.05, base_risk * (1.0 - (subterfuge_skill * 0.50 + cloak_bonus)))

        stealth_score = round(max(0.0, min(100.0, (1.0 - mitigated_risk) * 100.0)), 1)
        detection_risk = round(mitigated_risk, 2)

        return {
            "stealth_score": stealth_score,
            "detection_risk": detection_risk,
            "unobserved": unobserved,
            "alert_observers_count": alert_observers,
            "blind_spot_observers_count": blind_spot_observers,
            "co_located_count": len(occupants)
        }

    def execute_covert_action_check(
        self,
        actor: Any,
        action_name: str,
        target_room_id: str,
        context: Any,
        tick: int = 0
    ) -> Dict[str, Any]:
        """
        Executes a probabilistic stealth check for a covert/transgressive action.
        If detected, logs a witness forensic clue atom in EpistemicEngine and notifies the Town Watch.
        """
        self.covert_executions_count += 1
        opp = self.calculate_stealth_opportunity(actor, target_room_id, context)

        risk = opp["detection_risk"]
        rng = context.get_stream("stealth_check", actor.id) if (context and hasattr(context, "get_stream")) else (context.random if context else None)
        roll = rng.random() if rng else 0.50

        detected = (roll < risk) and not opp["unobserved"]

        time_iso = context.clock.current_virtual_time_iso if (context and hasattr(context, "clock")) else ""

        if detected:
            self.detections_count += 1
            # Log forensic witness clue atoms for co-located observers
            subj_eng = context.get_service("subjective_perception_engine") if (context and hasattr(context, "get_service")) else None
            if not subj_eng:
                from src.society.subjective_perception import SubjectivePerceptionEngine
                subj_eng = SubjectivePerceptionEngine.get_instance()

            occupants = [n for n in context.npcs.values() if n.location_id == target_room_id and n.id != actor.id and getattr(n, "is_alive", True)]
            for obs in occupants:
                subj_eng.log_witness_forensic_clue_atom(obs, actor, action_name, context, tick=tick)

            actor.record_biographical_entry(
                tick, time_iso, "COVERT_ACTION_DETECTED",
                f"Attempted covert {action_name} at {target_room_id} but was spotted by witnesses (risk: {risk:.2f})."
            )

            return {
                "detected": True,
                "stealth_score": opp["stealth_score"],
                "detection_risk": risk,
                "witness_count": len(occupants)
            }
        else:
            self.successful_evasions_count += 1
            actor.record_biographical_entry(
                tick, time_iso, "COVERT_ACTION_SUCCESSFUL",
                f"Successfully executed covert {action_name} at {target_room_id} undetected (stealth score: {opp['stealth_score']:.1f})."
            )

            return {
                "detected": False,
                "stealth_score": opp["stealth_score"],
                "detection_risk": risk,
                "witness_count": 0
            }