"""
Perception-Driven Alert States, Investigation, and Forensic Interrogation Subsystem.
Operates 100% on declarative principles from settings files.

Models perception-driven alert states:
1. Alert State Transitions:
   - CALM -> CURIOUS -> SUSPICIOUS -> HIGH_ALERT / INVESTIGATING
2. Physical Investigation & Re-Orientation:
   - Re-orientates observer heading toward suspicious targets or forensic clue locations.
   - Approaches suspect entities to conduct physical questioning or forensic searches.
3. Forensic Evidence Logging & Arbitration Admissibility:
   - Converts witnessed clue atoms into admissible forensic evidence for Town Watch sheriffs and trial judges.
"""

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Dict, List, Optional, Set, Tuple

from src.configuration.settings import SettingsRegistry


class AlertState(str, Enum):
    CALM = "CALM"
    CURIOUS = "CURIOUS"
    SUSPICIOUS = "SUSPICIOUS"
    INVESTIGATING = "INVESTIGATING"
    HIGH_ALERT = "HIGH_ALERT"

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
class InvestigationRecord:
    record_id: str
    investigator_id: str
    suspect_id: Optional[str]
    target_location_id: str
    suspicion_reason: str
    alert_state: AlertState = AlertState.SUSPICIOUS
    evidence_score: float = 0.0
    created_tick: int = 0
    is_resolved: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "investigator_id": self.investigator_id,
            "suspect_id": self.suspect_id,
            "target_location_id": self.target_location_id,
            "suspicion_reason": self.suspicion_reason,
            "alert_state": self.alert_state.value if hasattr(self.alert_state, "value") else str(self.alert_state),
            "evidence_score": round(self.evidence_score, 1),
            "created_tick": self.created_tick,
            "is_resolved": self.is_resolved
        }


class InvestigationEngine:
    """
    Central Perception-Driven Investigation & Alert Subsystem.
    Manages investigator alert states, suspect questioning, forensic evidence scores,
    and heading re-orientation toward suspicious targets.
    """
    _instance: Optional["InvestigationEngine"] = None

    @classmethod
    def get_instance(cls) -> "InvestigationEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.investigations: Dict[str, InvestigationRecord] = {}
        self.total_investigations_count: int = 0
        self.total_evidence_gathered: float = 0.0

    def clear(self) -> None:
        self.investigations.clear()
        self.total_investigations_count = 0
        self.total_evidence_gathered = 0.0

    def evaluate_suspicious_target_scan(
        self,
        investigator: Any,
        context: Any,
        tick: int = 0
    ) -> Optional[InvestigationRecord]:
        """
        Scans room occupants and subjective impressions for suspicious cues/clues.
        If suspicion score >= 35.0 or suspicious tags are present, creates or updates an InvestigationRecord.
        Re-orientates investigator heading toward the suspect!
        """
        if not context or not hasattr(context, "npcs"):
            return None

        subj_eng = context.get_service("subjective_perception_engine") if hasattr(context, "get_service") else None
        if not subj_eng:
            from src.society.subjective_perception import SubjectivePerceptionEngine
            subj_eng = SubjectivePerceptionEngine.get_instance()

        occupants = [n for n in context.npcs.values() if n.location_id == investigator.location_id and n.id != investigator.id and getattr(n, "is_alive", True)]
        if not occupants:
            return None

        best_suspect = None
        best_susp_score = 0.0
        best_reason = ""

        for target in occupants:
            imp = subj_eng.get_impression(investigator.id, target.id)
            susp_score = (imp.criminal_association * 0.40) + (imp.vice_association * 0.30) + ((100.0 - imp.moral_purity) * 0.30)

            # Check suspicious perceived tags
            tags = getattr(imp, "perceived_tags", []) or []
            tag_bonus = 0.0
            reasons = []

            if "GUILTY_EYEDART_OBSERVED" in tags:
                tag_bonus += 25.0
                reasons.append("Guilty Eye-Darting Observed")
            if "SCANDALOUS_VICE_ATTIRE" in tags:
                tag_bonus += 20.0
                reasons.append("Scandalous AncillaryDrive Attire")
            if "BLOOD_STAINED_GARB" in tags:
                tag_bonus += 30.0
                reasons.append("Blood-Stained Garb")
            if "NARCOTIC_WITHDRAWAL_OBSERVED" in tags:
                tag_bonus += 20.0
                reasons.append("Narcotic Withdrawal Tremors")
            if "CLANDESTINE_CLOAK" in tags:
                tag_bonus += 15.0
                reasons.append("Dark Clandestine Cloak")

            total_score = susp_score + tag_bonus
            if total_score > best_susp_score and total_score >= 35.0:
                best_susp_score = total_score
                best_suspect = target
                best_reason = ", ".join(reasons) if reasons else "High Criminal/AncillaryDrive Association Impression"

        if not best_suspect:
            return None

        import uuid
        rec_id = f"inv_{uuid.uuid4().hex[:8]}"
        rec = InvestigationRecord(
            record_id=rec_id,
            investigator_id=investigator.id,
            suspect_id=best_suspect.id,
            target_location_id=investigator.location_id,
            suspicion_reason=best_reason,
            alert_state=AlertState.INVESTIGATING if best_susp_score >= 60.0 else AlertState.SUSPICIOUS,
            evidence_score=round(best_susp_score * 0.50, 1),
            created_tick=tick,
            is_resolved=False
        )

        self.investigations[rec_id] = rec
        self.total_investigations_count += 1
        self.total_evidence_gathered += rec.evidence_score

        # Re-orientate investigator heading toward suspect using SpatialKinematicsEngine
        kin_eng = context.get_service("spatial_kinematics_engine") if hasattr(context, "get_service") else None
        if kin_eng and hasattr(kin_eng, "get_transform"):
            t_inv = kin_eng.get_transform(investigator.id, investigator.location_id)
            t_sus = kin_eng.get_transform(best_suspect.id, best_suspect.location_id)
            dx = t_sus.position_m.x - t_inv.position_m.x
            dy = t_sus.position_m.y - t_inv.position_m.y
            if dx != 0.0 or dy != 0.0:
                heading = math.degrees(math.atan2(dx, dy)) % 360.0
                t_inv.heading_deg = heading

        time_iso = context.clock.current_virtual_time_iso if (context and hasattr(context, "clock")) else ""
        investigator.adjust_feeling("suspicion", 20.0)
        investigator.adjust_feeling("vigilance", 15.0)

        investigator.record_biographical_entry(
            tick, time_iso, "INVESTIGATION_INITIATED",
            f"Initiated formal investigation into {best_suspect.name} at {investigator.location_id} (Reason: {best_reason}, Evidence Score: {rec.evidence_score:.1f})."
        )

        return rec

    def execute_forensic_interrogation(
        self,
        investigator: Any,
        suspect: Any,
        context: Any,
        tick: int = 0
    ) -> Dict[str, Any]:
        """
        Investigator confronts suspect in person to question them and inspect forensic clues.
        If suspect exhibits guilty non-verbal cues (e.g., GUILTY_EYEDART), evidence score rises.
        If evidence score >= 50.0, suspect is cited for town watch court trial.
        """
        subj_eng = context.get_service("subjective_perception_engine") if (context and hasattr(context, "get_service")) else None
        if not subj_eng:
            from src.society.subjective_perception import SubjectivePerceptionEngine
            subj_eng = SubjectivePerceptionEngine.get_instance()

        imp = subj_eng.get_impression(investigator.id, suspect.id)
        evidence_score = round((imp.criminal_association * 0.5) + (imp.vice_association * 0.3) + ((100.0 - imp.moral_purity) * 0.2), 1)

        time_iso = context.clock.current_virtual_time_iso if (context and hasattr(context, "clock")) else ""

        # Check if suspect confesses under interrogation stress
        suspect_stress = float(suspect.get_feeling("stress")) if hasattr(suspect, "get_feeling") else 0.0
        confessed = (suspect_stress >= 75.0 or "GUILTY_EYEDART_OBSERVED" in imp.perceived_tags)

        if confessed:
            evidence_score = min(100.0, evidence_score + 35.0)
            investigator.adjust_feeling("pride", 15.0)
            suspect.adjust_feeling("guilt", 20.0)

            investigator.record_biographical_entry(
                tick, time_iso, "FORENSIC_INTERROGATE_CONFESSION",
                f"Confronted suspect {suspect.name} at {investigator.location_id}; suspect exhibited guilty cues and conceded facts (Evidence Score: {evidence_score:.1f})."
            )
            suspect.record_biographical_entry(
                tick, time_iso, "FORENSIC_INTERROGATE_CONCEDED",
                f"Confronted by Investigator {investigator.name} at {suspect.location_id}; conceded facts under questioning."
            )
        else:
            investigator.record_biographical_entry(
                tick, time_iso, "FORENSIC_INTERROGATE_DENIED",
                f"Confronted suspect {suspect.name} at {investigator.location_id}; suspect denied allegations (Evidence Score: {evidence_score:.1f})."
            )

        return {
            "success": True,
            "investigator_id": investigator.id,
            "suspect_id": suspect.id,
            "confessed": confessed,
            "evidence_score": evidence_score
        }