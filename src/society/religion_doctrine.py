"""Dynamic Religion, DoctrinalVariance, Secret Cults, and Inquisitions Engine."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from src.configuration.settings import SettingsRegistry

class ReligiousSect(str, Enum):
    SACRED_HEARTH = "SACRED_HEARTH"    # Mainstream orthodoxy (St. Jude Chapel)
    ECLIPSE_SECT = "ECLIPSE_SECT"      # Esoteric underground clandestine_sect
    UNCOMMITTED = "UNCOMMITTED"

@dataclass
class HeresyInquisitionRecord:
    inquisition_id: str
    accused_id: str
    accused_name: str
    informant_id: Optional[str]
    charges: str
    verdict: str
    penalty_gold: float
    tick: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "inquisition_id": self.inquisition_id,
            "accused_id": self.accused_id,
            "accused_name": self.accused_name,
            "informant_id": self.informant_id,
            "charges": self.charges,
            "verdict": self.verdict,
            "penalty_gold": round(self.penalty_gold, 2),
            "tick": self.tick
        }

class ReligionDoctrineEngine:
    """
    Central Religious Sects, Secret ClandestineSect Meetings, and DoctrinalVariance Inquisitions Engine.
    Tracks religious affiliations, secret nocturnal clandestine_sect gatherings,
    and judicial doctrinal_variance prosecutions.
    """
    _instance: Optional["ReligionDoctrineEngine"] = None

    @classmethod
    def get_instance(cls) -> "ReligionDoctrineEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        # npc_id -> ReligiousSect
        self.agent_sects: Dict[str, ReligiousSect] = {}
        self.secret_cult_members: Set[str] = set()
        self.inquisitions: List[HeresyInquisitionRecord] = []
        self.total_secret_gatherings_count: int = 0
        self.total_heresy_trials_count: int = 0

    def clear(self) -> None:
        self.agent_sects.clear()
        self.secret_cult_members.clear()
        self.inquisitions.clear()
        self.total_secret_gatherings_count = 0
        self.total_heresy_trials_count = 0

    def assign_sect(self, npc_id: str, sect: ReligiousSect) -> None:
        self.agent_sects[npc_id] = sect
        if sect == ReligiousSect.ECLIPSE_SECT:
            self.secret_cult_members.add(npc_id)

    def get_sect(self, npc_id: str) -> ReligiousSect:
        return self.agent_sects.get(npc_id, ReligiousSect.SACRED_HEARTH)

    def auto_discover_sects(self, context: Any) -> None:
        if not hasattr(context, "npcs") or not context.npcs:
            return
        for npc_id, npc in context.npcs.items():
            if npc_id not in self.agent_sects:
                occ = (getattr(npc, "occupation", "") or "").lower()
                ancillary_drives = getattr(npc, "ancillary_drives", {}) or {}
                crime_prop = float(ancillary_drives.get("crime_propensity", 0.0))
                if npc.has_capability("PASTORAL"):
                    self.assign_sect(npc_id, ReligiousSect.SACRED_HEARTH)
                elif crime_prop >= 35.0 or npc.has_capability("OUTLAW"):
                    # Secret clandestine_sect inclination
                    self.assign_sect(npc_id, ReligiousSect.ECLIPSE_SECT)
                else:
                    self.assign_sect(npc_id, ReligiousSect.SACRED_HEARTH)

    def evaluate_secret_cult_meeting(self, context: Any, current_tick: int) -> Dict[str, Any]:
        """
        Evaluates nocturnal secret clandestine_sect gatherings in secluded cellars/catacombs.
        If witnessed by guards or orthodox citizens, emits telemetry_alert and triggers doctrinal_variance dispute_case.
        """
        self.auto_discover_sects(context)
        if len(self.secret_cult_members) < 2:
            return {"success": False, "reason": "Insufficient clandestine_sect members"}

        hour = (current_tick // 60) % 24
        if not (22.0 <= hour or hour <= 4.0):
            return {"success": False, "reason": "Outside nocturnal hours"}

        # Gather in secluded location
        lodgings = context.find_rooms_by_archetype("LODGING") if hasattr(context, "find_rooms_by_archetype") else []
        cult_room = lodgings[0] if lodgings else (context.get_central_public_room() if hasattr(context, "get_central_public_room") else None)
        cultists = [context.npcs[m_id] for m_id in self.secret_cult_members if m_id in context.npcs and getattr(context.npcs[m_id], "is_alive", True)]

        if not cultists:
            return {"success": False, "reason": "No active cultists"}

        self.total_secret_gatherings_count += 1
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"

        for c in cultists:
            c.adjust_feeling("drive_p", 15.0)
            c.adjust_feeling("stress", -15.0)
            c.adjust_feeling("contentment", 10.0)
            c.record_biographical_entry(
                current_tick, time_iso, "SECRET_CULT_RITE",
                f"Attended nocturnal secret rite of the Eclipse Sect at {cult_room}."
            )

        # Check for orthodox witness detection
        witnesses = [
            n for n in context.npcs.values()
            if n.id not in self.secret_cult_members and n.location_id == cult_room and getattr(n, "is_alive", True)
        ]

        if witnesses:
            informant = witnesses[0]
            # Submit doctrinal_variance dispute_case to court
            court = context.get_service("arbitration_dispute_engine")
            if court and hasattr(court, "file_lawsuit"):
                leader = cultists[0]
                suit = court.file_lawsuit(
                    plaintiff=informant,
                    defendant=leader,
                    lawsuit_type="HERESY_AND_ILLEGAL_ASSEMBLY",
                    evidence_score=50.0,
                    context=context,
                    current_tick=current_tick
                )
                self.total_heresy_trials_count += 1
                rec = HeresyInquisitionRecord(
                    inquisition_id=f"inq_{current_tick}",
                    accused_id=leader.id,
                    accused_name=leader.name,
                    informant_id=informant.id,
                    charges="Esoteric DoctrinalVariance & Unlawful Nocturnal ClandestineSect Rite",
                    verdict="PROSECUTED",
                    penalty_gold=25.0,
                    tick=current_tick
                )
                self.inquisitions.append(rec)
                return {"success": True, "action": "SECRET_CULT_RITE", "exposed": True, "informant": informant.name}

        return {"success": True, "action": "SECRET_CULT_RITE", "exposed": False}