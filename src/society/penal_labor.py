"""
Penal Labor, Compulsory Work Servitude, and Victim Restitution Engine.
Sentences convicted lawbreakers to mandatory penal labor shifts (mining, timber clearing, road repair)
to earn wages that directly pay off court-ordered victim restitution judgments.
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

@dataclass
class PenalSentenceRecord:
    convict_id: str
    victim_id: Optional[str]
    total_restitution_gold: float
    restitution_paid_gold: float = 0.0
    penal_labor_type: str = "MINING_ORE"
    sentence_tick: int = 0
    is_completed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "convict_id": self.convict_id,
            "victim_id": self.victim_id,
            "total_restitution_gold": round(self.total_restitution_gold, 2),
            "restitution_paid_gold": round(self.restitution_paid_gold, 2),
            "penal_labor_type": self.penal_labor_type,
            "is_completed": self.is_completed
        }

class PenalLaborEngine:
    _instance: Optional["PenalLaborEngine"] = None

    @classmethod
    def get_instance(cls) -> "PenalLaborEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.sentences: Dict[str, PenalSentenceRecord] = {}
        self.total_restitution_collected_gold: float = 0.0

    def clear(self) -> None:
        self.sentences.clear()
        self.total_restitution_collected_gold = 0.0

    def sentence_convict(
        self,
        convict_id: str,
        victim_id: Optional[str],
        restitution_gold: float,
        penal_labor_type: str = "MINING_ORE",
        tick: int = 0
    ) -> PenalSentenceRecord:
        rec = PenalSentenceRecord(
            convict_id=convict_id,
            victim_id=victim_id,
            total_restitution_gold=restitution_gold,
            penal_labor_type=penal_labor_type,
            sentence_tick=tick
        )
        self.sentences[convict_id] = rec
        return rec

    def is_serving_penal_sentence(self, npc_id: str) -> bool:
        rec = self.sentences.get(npc_id)
        return rec is not None and not rec.is_completed

    def execute_penal_labor_shift(self, convict: Any, context: Any, tick: int = 0) -> Dict[str, Any]:
        rec = self.sentences.get(convict.id)
        if not rec or rec.is_completed:
            return {"success": False, "reason": "Convict has no active penal sentence."}

        # Work labor value produced
        labor_value = 1.80
        convict.needs["energy"] = max(0.0, round(convict.needs.get("energy", 50.0) - 15.0, 1))
        convict.adjust_feeling("stress", 5.0)

        # Pay off restitution to victim or municipal treasury
        payment = min(labor_value, rec.total_restitution_gold - rec.restitution_paid_gold)
        rec.restitution_paid_gold = round(rec.restitution_paid_gold + payment, 2)
        self.total_restitution_collected_gold += payment

        victim = context.npcs.get(rec.victim_id) if (rec.victim_id and context and hasattr(context, "npcs")) else None
        if victim and getattr(victim, "is_alive", True):
            victim.wealth = round(victim.wealth + payment, 2)
        elif hasattr(context, "municipal_treasury") and context.municipal_treasury:
            context.municipal_treasury.balance = round(context.municipal_treasury.balance + payment, 2)

        if rec.restitution_paid_gold >= rec.total_restitution_gold:
            rec.is_completed = True
            time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"
            convict.record_biographical_entry(
                tick, time_iso, "PENAL_SENTENCE_COMPLETED",
                f"Fulfilled compulsory penal labor sentence ({rec.total_restitution_gold:.2f}g paid in full), completing judicial rehabilitation."
            )
            # Remove criminal probation tag if present
            if hasattr(convict, "remove_tag"):
                convict.remove_tag("TAG_CONVICTED_CRIMINAL")

        return {
            "success": True,
            "labor_value": labor_value,
            "restitution_paid": rec.restitution_paid_gold,
            "is_completed": rec.is_completed
        }