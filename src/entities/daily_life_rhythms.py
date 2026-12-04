from src.society.somatic_memory import SomaticMemoryEngine
"""Personalized Dynamic Chronotypes, Vocational Shifts, and Sleep Memory Consolidation."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

class Chronotype(Enum):
    EARLY_LARK = "EARLY_LARK"
    BALANCED_SOLAR = "BALANCED_SOLAR"
    NIGHT_OWL = "NIGHT_OWL"

class DailyRhythmPhase(Enum):
    DAWN_DOMESTIC_AWAKENING = "DAWN_DOMESTIC_AWAKENING"
    COMMUTE_TO_WORK = "COMMUTE_TO_WORK"
    PRODUCTIVE_LABOR_SHIFT = "PRODUCTIVE_LABOR_SHIFT"
    MIDDAY_RESPITE = "MIDDAY_RESPITE"
    AFTERNOON_SHIFT = "AFTERNOON_SHIFT"
    DUSK_COMMUTE_HOME = "DUSK_COMMUTE_HOME"
    EVENING_COMMUNAL_LEISURE = "EVENING_COMMUNAL_LEISURE"
    NOCTURNAL_WIND_DOWN = "NOCTURNAL_WIND_DOWN"
    SOMATIC_SLEEP_CONSOLIDATION = "SOMATIC_SLEEP_CONSOLIDATION"

@dataclass
class NPCPersonalRhythmProfile:
    npc_id: str
    chronotype: Chronotype
    preferred_wake_hour: float
    preferred_sleep_hour: float
    active_phase: DailyRhythmPhase = DailyRhythmPhase.PRODUCTIVE_LABOR_SHIFT
    overtime_active: bool = False

class DynamicDailyRhythmEngine:
    """
    Central Dynamic Circadian Rhythm & Vocational Shift Engine.
    Coordinates personalized wake/sleep chronotypes, shift transitions,
    surge work adaptation, and nocturnal sleep memory consolidation.
    """
    _instance: Optional["DynamicDailyRhythmEngine"] = None

    @classmethod
    def get_instance(cls) -> "DynamicDailyRhythmEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.profiles: Dict[str, NPCPersonalRhythmProfile] = {}
        self.total_consolidation_cycles: int = 0

    def get_or_create_profile(self, npc: Any) -> NPCPersonalRhythmProfile:
        if npc.id in self.profiles:
            return self.profiles[npc.id]
        from src.entities.occupations import OccupationRegistry
        occ_reg = OccupationRegistry.get_instance()
        shift = occ_reg.get_shift_window(getattr(npc, "occupation", ""))
        bias = occ_reg.get_chronotype_bias(getattr(npc, "occupation", ""))
        chrono = Chronotype(bias) if bias in Chronotype._value2member_map_ else Chronotype.BALANCED_SOLAR

        # Calculate wake and sleep hours dynamically from vocational shift
        wake_h = (shift.base_start_hour - 1.5) % 24.0
        sleep_h = (shift.base_start_hour + shift.standard_duration_hours + 4.5) % 24.0

        prof = NPCPersonalRhythmProfile(
            npc_id=npc.id,
            chronotype=chrono,
            preferred_wake_hour=round(wake_h, 1),
            preferred_sleep_hour=round(sleep_h, 1)
        )
        self.profiles[npc.id] = prof
        return prof

    def evaluate_current_phase(self, npc: Any, current_tick: int, context: Optional[Any] = None) -> DailyRhythmPhase:
        prof = self.get_or_create_profile(npc)
        hour = context.clock.current_virtual_time.hour if context and hasattr(context, "clock") and context.clock else (current_tick // 60) % 24
        energy = npc.needs.get("energy", 100.0) if hasattr(npc, "needs") else 100.0

        # 1. Biological Emergency Exhaustion override
        if energy < 15.0:
            prof.active_phase = DailyRhythmPhase.SOMATIC_SLEEP_CONSOLIDATION
            return prof.active_phase

        from src.entities.occupations import OccupationRegistry
        occ_reg = OccupationRegistry.get_instance()
        shift = occ_reg.get_shift_window(getattr(npc, "occupation", ""))

        # 2. Check Active Surge Requisitions (e.g. Extra Bartender, Emergency Deputy Watchman)
        demand_eng = context.get_service("workplace_labor_demand_engine") if context and hasattr(context, "get_service") else None
        if demand_eng and hasattr(demand_eng, "active_requisitions"):
            for req in demand_eng.active_requisitions.values():
                if req.is_active and req.assigned_npc_id == npc.id:
                    if energy >= 20.0:
                        prof.active_phase = DailyRhythmPhase.PRODUCTIVE_LABOR_SHIFT
                        return prof.active_phase

        # 3. Scheduled Vocational Shift: Dynamic Shift Attendance vs Absenteeism / Sick Leave Choice
        if shift.is_within_shift(hour):
            # Evaluate Shift Attendance Utility vs Absenteeism Motives
            p_profile = getattr(npc, "personality", {}) or {}
            conscientiousness = float(p_profile.get("conscientiousness", 0.5))
            wealth = float(getattr(npc, "wealth", 0.0))
            grief_val = float(npc.get_feeling("grief")) if hasattr(npc, "get_feeling") else 0.0
            resentment_val = float(npc.get_feeling("resentment")) if hasattr(npc, "get_feeling") else 0.0

            # Work Shift Utility: Driven by conscientiousness, financial need, and stamina
            u_work = (conscientiousness * 40.0) + max(0.0, (30.0 - wealth) * 1.5) + (energy * 0.30)

            # Absenteeism Utility: Driven by exhaustion (energy < 30), grief/family care, or wage resentment
            u_absent = 15.0  # Base leisure preference
            if energy < 30.0:
                u_absent += (30.0 - energy) * 2.5  # Physical fatigue strain
            if grief_val > 25.0:
                u_absent += grief_val * 0.8  # Emotional grief / family bereavement care
            if resentment_val > 35.0:
                u_absent += resentment_val * 0.6  # Wage grievance / hostile workplace friction

            if u_work >= u_absent:
                prof.active_phase = DailyRhythmPhase.PRODUCTIVE_LABOR_SHIFT
                return prof.active_phase
            else:
                # Agent actively chooses absenteeism / sick leave
                if not getattr(prof, "_logged_shift_absence_today", False):
                    prof._logged_shift_absence_today = True
                    time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
                    reason_str = "somatic fatigue" if energy < 30.0 else ("emotional grief" if grief_val > 25.0 else "wage grievance")
                    npc.record_biographical_entry(
                        current_tick, time_iso, "WORK_SHIFT_ABSENTEEISM",
                        f"Decided to take absent leave from scheduled {getattr(npc, 'occupation', 'labor')} shift due to {reason_str}."
                    )
                prof.active_phase = DailyRhythmPhase.EVENING_COMMUNAL_LEISURE if energy >= 50.0 else DailyRhythmPhase.SOMATIC_SLEEP_CONSOLIDATION
                return prof.active_phase

        # 4. Overtime Window
        if shift.is_overtime_window(hour) and energy >= 30.0:
            if demand_eng:
                wants_ot, mult, _ = demand_eng.evaluate_worker_overtime_choice(npc, shift, context, is_surge_job=False)
                if wants_ot:
                    prof.overtime_active = True
                    prof.active_phase = DailyRhythmPhase.PRODUCTIVE_LABOR_SHIFT
                    return prof.active_phase
            prof.overtime_active = False

        # 5. Commute / Awakening Window (1 to 2 hours before shift start)
        hours_before_shift = (shift.base_start_hour - hour) % 24.0
        if 0.0 < hours_before_shift <= 1.0:
            prof.active_phase = DailyRhythmPhase.COMMUTE_TO_WORK
            return prof.active_phase
        elif 1.0 < hours_before_shift <= 2.0:
            prof.active_phase = DailyRhythmPhase.DAWN_DOMESTIC_AWAKENING
            return prof.active_phase

        # 6. Post-Shift Decompression & Communal Leisure
        hours_after_shift = (hour - shift.end_hour) % 24.0
        if 0.0 <= hours_after_shift < 3.0:
            prof.active_phase = DailyRhythmPhase.EVENING_COMMUNAL_LEISURE if hours_after_shift >= 1.0 else DailyRhythmPhase.MIDDAY_RESPITE
            return prof.active_phase

        # 7. Sleep Window (when off-duty and stamina depleted)
        hours_to_next_shift = (shift.base_start_hour - hour) % 24.0
        if 2.0 < hours_to_next_shift <= 10.0 and energy <= 80.0:
            prof.active_phase = DailyRhythmPhase.SOMATIC_SLEEP_CONSOLIDATION
            return prof.active_phase

        prof.active_phase = DailyRhythmPhase.NOCTURNAL_WIND_DOWN
        return prof.active_phase

    def process_sleep_memory_consolidation(self, npc: Any, tick: int, context: Any) -> Dict[str, Any]:
        """
        Hippocampal-Neocortical Sleep Memory Consolidation & Affective Processing:
        1. Accelerates 3D PAD mood decay toward Big Five baseline anchors.
        2. Consolidates high-salience / emotional memory traces into permanent semantic beliefs.
        3. Registers permanent Damasio somatic markers against extortionists / rivals.
        4. Prunes low-salience perceptual noise (< 0.12 salience) into dormancy.
        """
        # 1. Affective Mood Consolidation
        aff_state = getattr(npc, "affective_state", None)
        if aff_state:
            aff_state.apply_decay(tick, mood_half_life_ticks=1440)

        # 2. Somatic Memory & Semantic Belief Formation from OverrideLeverage Transactions
        som_eng = SomaticMemoryEngine.get_instance()
        bio_log = getattr(npc, "biographical_log", [])
        coercion_count = 0
        for entry in bio_log:
            cat = str(entry.get("category", ""))
            if "COERCED" in cat or "RESOURCE_CLAIM" in cat:
                coercion_count += 1

        if coercion_count >= 2:
            sp = getattr(npc, "social_profile", {}) or {}
            facets = sp.setdefault("reputation_facets", {})
            facets["coercive_victimization_risk"] = "HIGH"

        ep_eng = context.get_service("epistemic_engine") if context and hasattr(context, "get_service") else None
        consolidated_count = 0
        pruned_count = 0

        if ep_eng and hasattr(ep_eng, "npc_memories") and npc.id in ep_eng.npc_memories:
            traces = ep_eng.npc_memories[npc.id]
            for t_id, trace in list(traces.items()):
                atom = trace.atom
                if atom.emotional_relevance >= 1.5 or trace.salience >= 0.70:
                    trace.repetition_count += 1
                    trace.salience = min(1.0, trace.salience + 0.15)
                    consolidated_count += 1

                    # Register somatic marker for emotional memories
                    if atom.subject_id and atom.subject_id != npc.id:
                        pad_val = (-0.8, 0.6, -0.8) if atom.emotional_relevance > 2.0 else (0.6, 0.3, 0.5)
                        som_eng.register_somatic_marker(npc.id, atom.subject_id, pad_val, association_type="PEER", tick=tick)
                    if atom.location_id:
                        pad_val = (-0.6, 0.5, -0.6) if atom.emotional_relevance > 2.0 else (0.5, 0.2, 0.4)
                        som_eng.register_somatic_marker(npc.id, atom.location_id, pad_val, association_type="LOCATION", tick=tick)

                elif atom.emotional_relevance <= 1.0 and trace.salience < 0.12:
                    trace.salience = 0.0
                    pruned_count += 1

        mind_eng = context.get_service("attentional_mindspace_engine") if context and hasattr(context, "get_service") else None
        if mind_eng and hasattr(mind_eng, "agent_spotlights") and npc.id in mind_eng.agent_spotlights:
            spotlight = mind_eng.agent_spotlights[npc.id]
            retained = [th for th in spotlight if getattr(th, "domain", "") in ("VOCATIONAL_LABOR", "ROMANCE_AND_CRUSH", "COMMUNITY_LEISURE")]
            mind_eng.agent_spotlights[npc.id] = retained

        
        # System 2 Asynchronous Reflection Engine (Abstract Belief Synthesis & 2nd-Order ToM)
        from src.society.reflection_engine import ReflectionEngine
        refl_res = ReflectionEngine.get_instance().process_sleep_reflection(npc, tick, context)

        self.total_consolidation_cycles += 1
        return {
            "npc_id": npc.id,
            "consolidated_count": consolidated_count,
            "pruned_count": pruned_count
        }

        if ep_eng and hasattr(ep_eng, "npc_memories") and npc.id in ep_eng.npc_memories:
            traces = ep_eng.npc_memories[npc.id]
            for t_id, trace in list(traces.items()):
                atom = trace.atom
                # 1. High-salience / emotional consolidation
                if atom.emotional_relevance >= 1.5 or trace.salience >= 0.70:
                    trace.repetition_count += 1
                    trace.salience = min(1.0, trace.salience + 0.15)
                    consolidated_count += 1
                # 2. Trivial perceptual noise pruning (< 0.12 salience and low emotional relevance)
                elif atom.emotional_relevance <= 1.0 and trace.salience < 0.12:
                    trace.salience = 0.0  # Put into deep dormancy
                    pruned_count += 1

        # 3. Cleanse acute cognitive fixation in mindspace
        mind_eng = context.get_service("attentional_mindspace_engine") if context and hasattr(context, "get_service") else None
        if mind_eng and hasattr(mind_eng, "agent_spotlights") and npc.id in mind_eng.agent_spotlights:
            spotlight = mind_eng.agent_spotlights[npc.id]
            retained = [th for th in spotlight if getattr(th, "domain", "") in ("VOCATIONAL_LABOR", "ROMANCE_AND_CRUSH", "COMMUNITY_LEISURE")]
            mind_eng.agent_spotlights[npc.id] = retained

        
        # System 2 Asynchronous Reflection Engine (Abstract Belief Synthesis & 2nd-Order ToM)
        from src.society.reflection_engine import ReflectionEngine
        refl_res = ReflectionEngine.get_instance().process_sleep_reflection(npc, tick, context)

        self.total_consolidation_cycles += 1
        return {
            "npc_id": npc.id,
            "consolidated_count": consolidated_count,
            "pruned_count": pruned_count
        }