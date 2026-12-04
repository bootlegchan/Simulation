
from typing import Any, Dict, List, Optional
import uuid

class CrimeDecisionEngine:

    _instance: Optional["CrimeDecisionEngine"] = None

    @classmethod
    def get_instance(cls) -> "CrimeDecisionEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.total_crimes_evaluated: int = 0
        self.total_blackmails_executed: int = 0

    def evaluate_risk_and_modus_operandi(self, perpetrator: Any, location_id: str, is_hotspot: bool, has_lantern: bool, has_watch: bool, context: Any) -> str:
        self.total_crimes_evaluated += 1
        sp = getattr(perpetrator, "social_profile", {}) or {}
        crime_p = float(sp.get("crime_propensity", 0.0)) if isinstance(sp, dict) else 0.0
        hunger_val = float(perpetrator.needs.get("hunger", 0.0))
        poverty_strain = max(0.0, (20.0 - float(getattr(perpetrator, "wealth", 0.0))) * 2.0)

        cur_tick = getattr(context.clock, "current_tick", 0) if (hasattr(context, "clock") and context.clock) else 0
        probation_until = getattr(perpetrator, "criminal_probation_until_tick", 0)
        is_on_probation = cur_tick < probation_until
        has_crim_tag = hasattr(perpetrator, "has_tag") and perpetrator.has_tag("TAG_CONVICTED_CRIMINAL")
        suspicion_val = float(perpetrator.get_feeling("suspicion")) if hasattr(perpetrator, "get_feeling") else 0.0

        suspicion_caution_penalty = (suspicion_val * 0.45) + (30.0 if is_on_probation else 0.0) + (15.0 if has_crim_tag else 0.0)

        risk_penalty = (35.0 if has_watch else 5.0) + (15.0 if is_hotspot else 0.0) - (10.0 if has_lantern else 0.0) + suspicion_caution_penalty
        desperation_drive = (hunger_val * 0.50) + poverty_strain + (crime_p * 40.0)

        u_proceed = desperation_drive - risk_penalty
        u_lay_low = 15.0

        return "PROCEED" if u_proceed >= u_lay_low else "LAY_LOW"

    def select_target(self, perpetrator: Any, candidates: List[Any], context: Any) -> Any:
        if not candidates:
            return None

        sorted_c = sorted(candidates, key=lambda c: float(getattr(c, "wealth", 0.0)), reverse=True)
        return sorted_c[0]

    def select_crime_type(self, perpetrator: Any, victim: Any, context: Any, tick: int) -> str:
        sp = getattr(perpetrator, "social_profile", {}) or {}
        crime_p = float(sp.get("crime_propensity", 0.0)) if isinstance(sp, dict) else 0.0
        ancillary_drives = getattr(perpetrator, "ancillary_drives", {}) or {}
        subterfuge = float(ancillary_drives.get("subterfuge", 10.0))

        u_pickpocket = (subterfuge * 1.2) + (crime_p * 20.0)
        u_direct_theft = (float(perpetrator.needs.get("hunger", 0.0)) * 0.4) + 15.0

        return "PICKPOCKET_BURGLARY" if u_pickpocket >= u_direct_theft else "THEFT"

    def calculate_stolen_gold(self, perpetrator: Any, victim: Any, crime_type: str, context: Any) -> float:
        if not victim:
            return 2.0
        v_wealth = float(getattr(victim, "wealth", 0.0))
        return min(8.0, round(v_wealth * 0.25, 2))

    def execute_crime_with_clues(self, perpetrator: Any, victim: Any, context: Any, current_tick: int) -> Dict[str, Any]:

        stolen = self.calculate_stolen_gold(perpetrator, victim, "THEFT", context)
        if stolen <= 0.0 or victim.wealth < stolen:
            return {"success": False, "reason": "Target lacks stealable wealth"}

        victim.wealth = round(victim.wealth - stolen, 2)
        perpetrator.wealth = round(perpetrator.wealth + stolen, 2)
        perpetrator.record_stat("career_earnings_gold", stolen)

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
        perpetrator.record_biographical_entry(current_tick, time_iso, "THEFT_EXECUTED", f"Stole {stolen:.2f}g gold from {victim.name} at {perpetrator.location_id}.")
        victim.record_biographical_entry(current_tick, time_iso, "THEFT_VICTIM", f"Discovered {stolen:.2f}g gold missing at {victim.location_id}.")

        ep_eng = context.get_service("epistemic_engine") if hasattr(context, "get_service") else None
        if ep_eng:
            from src.society.epistemic_engine import EpistemicStatus, VisibilityTier, CarrierType
            clue_atom = ep_eng.create_atom(
                title=f"Forensic Clue: Larceny at {perpetrator.location_id}",
                content=f"Physical forensic evidence (footprints & forced lock) of larceny involving {stolen:.2f}g gold at {perpetrator.location_id}.",
                status=EpistemicStatus.FACT,
                visibility=VisibilityTier.PUBLIC_SETTLEMENT,
                carrier_type=CarrierType.PHYSICAL_CLUE,
                subject_id=victim.id,
                actor_id=perpetrator.id,
                location_id=perpetrator.location_id,
                credibility=0.90,
                created_tick=current_tick,
                tags=["crime", "clue", "theft", "evidence"]
            )
            ep_eng.room_clues.setdefault(perpetrator.location_id, []).append(clue_atom)

        return {"success": True, "stolen_gold": stolen, "perpetrator_id": perpetrator.id, "victim_id": victim.id}
