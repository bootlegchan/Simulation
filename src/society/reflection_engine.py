"""
System 2 Asynchronous Reflection Engine & 2nd-Order Theory of Mind (ToM).
Synthesizes low-level biographical logs and memory traces into higher-order abstract beliefs
and 2nd-order Theory of Mind belief networks ("A knows that B knows C's secret").
"""
from dataclasses import dataclass, field
import uuid
from typing import Any, Dict, List, Optional, Set

from src.society.epistemic_engine import EpistemicEngine, EpistemicAtom, EpistemicStatus, VisibilityTier, CarrierType


@dataclass
class TheoryOfMindBelief:
    tom_id: str
    observer_id: str          # A (holding agent)
    target_id: str            # B (agent A is thinking about)
    subject_id: str           # C (agent the secret is about)
    fact_title: str
    fact_content: str
    confidence: float = 0.85
    created_tick: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tom_id": self.tom_id,
            "observer_id": self.observer_id,
            "target_id": self.target_id,
            "subject_id": self.subject_id,
            "fact_title": self.fact_title,
            "fact_content": self.fact_content,
            "confidence": round(self.confidence, 2),
            "created_tick": self.created_tick
        }


class ReflectionEngine:
    """
    System 2 Asynchronous Reflection & Higher-Order Epistemic Synthesis Engine.
    Coordinates:
    1. Higher-Order Memory Abstraction (System 2 Sleep Reflection)
    2. 2nd-Order Epistemic Theory of Mind (ToM Belief Networks)
    3. Strategic Vulnerability & Trust Synthesis
    """
    _instance: Optional["ReflectionEngine"] = None

    @classmethod
    def get_instance(cls) -> "ReflectionEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        # observer_id -> List[TheoryOfMindBelief]
        self.tom_beliefs: Dict[str, List[TheoryOfMindBelief]] = {}
        self.total_reflections_synthesized: int = 0
        self.total_tom_beliefs_formed: int = 0

    def clear(self) -> None:
        self.tom_beliefs.clear()
        self.total_reflections_synthesized = 0
        self.total_tom_beliefs_formed = 0

    def register_tom_belief(
        self,
        observer_id: str,
        target_id: str,
        subject_id: str,
        fact_title: str,
        fact_content: str,
        confidence: float = 0.85,
        tick: int = 0
    ) -> TheoryOfMindBelief:
        """Registers a 2nd-Order Theory of Mind belief ("A knows that B knows C's secret")."""
        beliefs = self.tom_beliefs.setdefault(observer_id, [])
        for b in beliefs:
            if b.target_id == target_id and b.subject_id == subject_id and b.fact_title == fact_title:
                b.confidence = min(1.0, max(b.confidence, confidence))
                return b

        b_id = f"tom_{uuid.uuid4().hex[:8]}"
        tom_obj = TheoryOfMindBelief(
            tom_id=b_id,
            observer_id=observer_id,
            target_id=target_id,
            subject_id=subject_id,
            fact_title=fact_title,
            fact_content=fact_content,
            confidence=confidence,
            created_tick=tick
        )
        beliefs.append(tom_obj)
        self.total_tom_beliefs_formed += 1
        return tom_obj

    def get_tom_beliefs_for_agent(self, observer_id: str) -> List[TheoryOfMindBelief]:
        return self.tom_beliefs.get(observer_id, [])

    def process_sleep_reflection(self, npc: Any, tick: int, context: Any) -> Dict[str, Any]:
        """
        Executes System 2 Asynchronous Reflection during sleep consolidation:
        Synthesizes recent biographical logs and memory traces into high-level abstract beliefs.
        """
        ep_eng = EpistemicEngine.get_instance()
        bio_log = getattr(npc, "biographical_log", [])
        if not bio_log:
            return {"reflections_count": 0, "tom_beliefs_formed": 0}

        time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {tick}"
        reflections_count = 0

        # 1. Synthesize PriorityOverride / Mistrust Reflections
        extort_sources = set()
        for entry in bio_log[-20:]:
            cat = str(entry.get("category", ""))
            desc = str(entry.get("description", ""))
            if any(k in cat or k in desc for k in ("COERCED", "RESOURCE_CLAIM", "CONTINGENCY_DATA", "INFLUENCE_WEIGHT")):
                for other_npc in getattr(context, "npcs", {}).values():
                    if other_npc.id != npc.id and other_npc.name in desc:
                        extort_sources.add(other_npc)

        for source_npc in extort_sources:
            title = f"System 2 Reflection: Deep Mistrust of {source_npc.name}"
            content = f"Synthesized Abstract Belief: {source_npc.name} is an active override_leverage threat. Must maintain extreme vigilance and seek legal or spiritual sanctuary counter-measures."
            
            # Write to EpistemicEngine
            atom = ep_eng.create_knowledge_atom(
                title=title,
                content=content,
                status=EpistemicStatus.PRESUMPTION,
                visibility=VisibilityTier.INTERNAL_MIND,
                subject_id=source_npc.id,
                actor_id=npc.id,
                location_id=npc.location_id,
                emotional_relevance=1.8,
                created_tick=tick,
                tags=["synthesized_reflection", "system2_reflection", "mistrust", "coercion_threat"]
            )
            ep_eng.ingest_knowledge_atom(npc, atom, tick=tick, initial_salience=0.95)
            reflections_count += 1
            self.total_reflections_synthesized += 1

            # 2nd-Order Theory of Mind: "I know that source_npc knows my secret"
            self.register_tom_belief(
                observer_id=npc.id,
                target_id=source_npc.id,
                subject_id=npc.id,
                fact_title=f"OverrideLeverage Secret InfluenceWeight",
                fact_content=f"{source_npc.name} holds override_leverage secret influence_weight over me.",
                confidence=0.95,
                tick=tick
            )

        # 2. Synthesize Vocational Burnout / Strain Reflection
        stress = float(getattr(npc, "feelings", {}).get("stress", 0.0))
        if stress >= 60.0:
            title = f"System 2 Reflection: Vocational Burnout & Exhaustion"
            content = f"Synthesized Abstract Belief: My current vocational workload and strain are unsustainable. Must prioritize rest, leisure, and domestic sanctuary recovery."
            atom = ep_eng.create_knowledge_atom(
                title=title,
                content=content,
                status=EpistemicStatus.INTERNAL_THOUGHT,
                visibility=VisibilityTier.INTERNAL_MIND,
                actor_id=npc.id,
                location_id=npc.location_id,
                emotional_relevance=1.5,
                created_tick=tick,
                tags=["synthesized_reflection", "system2_reflection", "vocational_burnout", "rest_priority"]
            )
            ep_eng.ingest_knowledge_atom(npc, atom, tick=tick, initial_salience=0.90)
            reflections_count += 1
            self.total_reflections_synthesized += 1

        # 3. Synthesize Somatic Thermal & Attire Upgrade Reflection
        felt_t = float(getattr(npc, "_felt_body_temperature", 18.0))
        comfort = float(getattr(npc, "feelings", {}).get("somatic_comfort", 50.0))
        if felt_t < 10.0 or comfort < 30.0:
            title = "System 2 Reflection: Somatic Cold & Attire Upgrade Need"
            content = f"Synthesized Abstract Belief: Current clothing is worn/cold ({felt_t:.1f}°C felt). Prioritizing purchasing upgraded attire with higher thermal insulation from tailor."
            atom = ep_eng.create_knowledge_atom(
                title=title,
                content=content,
                status=EpistemicStatus.INTERNAL_THOUGHT,
                visibility=VisibilityTier.INTERNAL_MIND,
                actor_id=npc.id,
                location_id=npc.location_id,
                emotional_relevance=1.4,
                created_tick=tick,
                tags=["synthesized_reflection", "system2_reflection", "attire_upgrade", "thermal_comfort"]
            )
            ep_eng.ingest_knowledge_atom(npc, atom, tick=tick, initial_salience=0.85)
            reflections_count += 1
            self.total_reflections_synthesized += 1

        # 4. Psychological Resilience & Emotional Processing
        p_prof = getattr(npc, "personality", {}) or {}
        cons = float(p_prof.get("conscientiousness", 0.5))
        openness = float(p_prof.get("openness", 0.5))
        if (cons >= 0.50 or openness >= 0.50) and stress >= 40.0:
            resilience_relief = round(5.0 + (cons * 10.0) + (openness * 8.0), 1)
            npc.adjust_feeling("stress", -resilience_relief)
            npc.adjust_feeling("contentment", 6.0)

        if reflections_count > 0:
            npc.record_biographical_entry(
                tick, time_iso, "SYSTEM2_SLEEP_REFLECTION",
                f"Synthesized {reflections_count} higher-order abstract reflections during sleep consolidation."
            )

        return {"reflections_count": reflections_count, "tom_beliefs_formed": len(extort_sources)}