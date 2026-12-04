"""
Generational Lifecycle, Aging Curves, and Child Development Subsystem.
Models developmental stages (INFANT, CHILD, YOUTH, ADULT), parish schooling,
vocational apprenticeship skill transmission, and estate inheritance.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

class DevelopmentStage(str, Enum):
    INFANT = "INFANT"        # 0 - 3 years (0 - 4320 ticks)
    CHILD = "CHILD"          # 3 - 12 years (4320 - 17280 ticks)
    YOUTH = "YOUTH"          # 12 - 18 years (17280 - 25920 ticks)
    ADULT = "ADULT"          # 18+ years (25920+ ticks)

@dataclass
class ChildRecord:
    npc_id: str
    parent_ids: List[str] = field(default_factory=list)
    age_ticks: int = 0
    development_stage: DevelopmentStage = DevelopmentStage.INFANT
    schooling_progress: float = 0.0
    apprentice_master_id: Optional[str] = None
    apprenticeship_skill: str = "crafting"
    apprenticeship_skill_level: float = 10.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "npc_id": self.npc_id,
            "parent_ids": list(self.parent_ids),
            "age_ticks": self.age_ticks,
            "development_stage": self.development_stage.value,
            "schooling_progress": round(self.schooling_progress, 1),
            "apprentice_master_id": self.apprentice_master_id,
            "apprenticeship_skill": self.apprenticeship_skill,
            "apprenticeship_skill_level": round(self.apprenticeship_skill_level, 1)
        }

class ChildDevelopmentEngine:
    _instance: Optional["ChildDevelopmentEngine"] = None

    @classmethod
    def get_instance(cls) -> "ChildDevelopmentEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.children: Dict[str, ChildRecord] = {}
        self.total_graduations_count: int = 0

    def clear(self) -> None:
        self.children.clear()
        self.total_graduations_count = 0

    def register_child(self, npc_id: str, parent_ids: List[str], current_age_ticks: int = 0) -> ChildRecord:
        rec = ChildRecord(npc_id=npc_id, parent_ids=parent_ids, age_ticks=current_age_ticks)
        self.update_stage(rec)
        self.children[npc_id] = rec
        return rec

    def update_stage(self, rec: ChildRecord) -> None:
        if rec.age_ticks < 4320:
            rec.development_stage = DevelopmentStage.INFANT
        elif rec.age_ticks < 17280:
            rec.development_stage = DevelopmentStage.CHILD
        elif rec.age_ticks < 25920:
            rec.development_stage = DevelopmentStage.YOUTH
        else:
            rec.development_stage = DevelopmentStage.ADULT

    def process_aging_and_development(self, context: Any, current_tick: int, delta_ticks: int = 1) -> Dict[str, Any]:
        if not hasattr(context, "npcs") or not context.npcs:
            return {"graduations": 0}

        graduations = 0
        for npc in context.npcs.values():
            if not getattr(npc, "is_alive", True):
                continue

            rec = self.children.get(npc.id)
            if rec:
                rec.age_ticks += delta_ticks
                prev_stage = rec.development_stage
                self.update_stage(rec)

                # Youth Parish Schooling & Apprenticeship Learning
                if rec.development_stage == DevelopmentStage.YOUTH:
                    rec.schooling_progress = min(100.0, round(rec.schooling_progress + 0.10 * (delta_ticks / 1440.0 * 24.0), 1))
                    if rec.apprentice_master_id:
                        master = context.npcs.get(rec.apprentice_master_id)
                        if master and getattr(master, "is_alive", True) and master.location_id == npc.location_id:
                            rec.apprenticeship_skill_level = min(100.0, round(rec.apprenticeship_skill_level + 0.25 * (delta_ticks / 1440.0 * 24.0), 1))
                            if hasattr(npc, "skills"):
                                npc.skills[rec.apprenticeship_skill] = max(npc.skills.get(rec.apprenticeship_skill, 0.0), rec.apprenticeship_skill_level)

                if prev_stage != DevelopmentStage.ADULT and rec.development_stage == DevelopmentStage.ADULT:
                    graduations += 1
                    self.total_graduations_count += 1
                    time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
                    npc.record_biographical_entry(
                        current_tick, time_iso, "ADULTHOOD_GRADUATION",
                        f"Reached full adulthood (18 years), mastering trade skill '{rec.apprenticeship_skill}' ({rec.apprenticeship_skill_level:.1f})."
                    )

        return {"graduations": graduations}

    def execute_estate_inheritance(self, deceased_npc: Any, heir_npc: Any, context: Any, tick: int = 0) -> Dict[str, Any]:
        estate_gold = deceased_npc.wealth
        if estate_gold <= 0.0:
            return {"success": False, "reason": "No estate wealth to inherit."}

        deceased_npc.wealth = 0.0
        heir_npc.wealth = round(heir_npc.wealth + estate_gold, 2)

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"
        heir_npc.record_biographical_entry(
            tick, time_iso, "ESTATE_INHERITANCE",
            f"Inherited estate of {estate_gold:.2f}g following the demise of parent {deceased_npc.name}."
        )

        return {"success": True, "inherited_gold": estate_gold}