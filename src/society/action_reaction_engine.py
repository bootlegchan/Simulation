"""
Universal Declarative Trait-Driven Action Reaction Engine.
Evaluates experienced or witnessed actions against declarative rules (data/settings/action_reactions.json)
or fallback continuous trait models (OCEAN traits, moral values, composure, emotional baselines, and ancillary_drives):
1. EXPLOSIVE_CONFRONTATION (High Neuroticism/Volatility, Low Agreeableness, Low Composure, Intoxicated -> verbal/physical altercation)
2. DEPRESSIVE_WITHDRAWAL (Low Extraversion, High Neuroticism, High Grief -> isolation, crying, melancholic withdrawal)
3. PARANOID_HYPERVIGILANCE (High Neuroticism, High Anxiety -> suspicious tracking, spying, investigating)
4. CALCULATED_LITIGATION (High Composure, High Conscientiousness, High Shrewdness -> cold estrangement, lawsuits, evidence gathering)
5. VOYEURISTIC_AMUSEMENT (High Openness, High Voyeurism -> amusement, titillation, rumor sharing)
6. MORAL_INDIGNATION (High Conscientiousness, High Honor -> moral disapproval, social shunning)
"""

from dataclasses import dataclass, field
from enum import Enum
import math
import logging
from typing import Any, Dict, List, Optional, Tuple

from src.configuration.settings import SettingsRegistry

logger = logging.getLogger(__name__)


class ReactionType(str, Enum):
    EXPLOSIVE_CONFRONTATION = "EXPLOSIVE_CONFRONTATION"
    DEPRESSIVE_WITHDRAWAL = "DEPRESSIVE_WITHDRAWAL"
    PARANOID_HYPERVIGILANCE = "PARANOID_HYPERVIGILANCE"
    CALCULATED_LITIGATION = "CALCULATED_LITIGATION"
    VOYEURISTIC_AMUSEMENT = "VOYEURISTIC_AMUSEMENT"
    MORAL_INDIGNATION = "MORAL_INDIGNATION"


@dataclass
class ReactionResult:
    reaction_type: ReactionType
    observer_id: str
    target_id: Optional[str]
    event_type: str
    emotional_deltas: Dict[str, float]
    biographical_summary: str
    executed_action: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "reaction_type": self.reaction_type.value if hasattr(self.reaction_type, "value") else str(self.reaction_type),
            "observer_id": self.observer_id,
            "target_id": self.target_id,
            "event_type": self.event_type,
            "emotional_deltas": self.emotional_deltas,
            "biographical_summary": self.biographical_summary,
            "executed_action": self.executed_action,
            "metadata": self.metadata
        }


class EntityScopeProxy:
    """Helper wrapper providing attribute access for condition string evaluations."""
    def __init__(self, entity: Any):
        self.entity = entity
        self.name = getattr(entity, "name", "Unknown") if entity else "Unknown"
        self.location_id = getattr(entity, "location_id", "town") if entity else "town"
        
        p = getattr(entity, "personality", {}) or {} if entity else {}
        m = getattr(entity, "mental_attributes", {}) or {} if entity else {}
        sp = getattr(entity, "social_profile", {}) or {} if entity else {}
        v = getattr(entity, "ancillary_drives", {}) or {} if entity else {}

        self.moral_honor = float(sp.get("moral_values", {}).get("honor", 0.5)) if isinstance(sp, dict) else 0.5
        self.conscientiousness = float(p.get("conscientiousness", 0.5))
        self.neuroticism = float(p.get("neuroticism", 0.5))
        self.extraversion = float(p.get("extraversion", 0.5))
        self.agreeableness = float(p.get("agreeableness", 0.5))
        self.openness = float(p.get("openness", 0.5))
        self.composure = float(m.get("composure", 50.0))
        self.shrewdness = float(m.get("shrewdness", 50.0))
        self.alcohol_dependence = float(v.get("alcohol_dependence", 0.0))
        self.voyeurism = float(v.get("voyeurism", 0.0))


class ActionReactionEngine:
    """
    Central Action Reaction Engine evaluating events across living citizens.
    Supports 100% declarative reaction rules from data/settings/action_reactions.json
    and fallback continuous trait-driven multi-path dynamics.
    """
    _instance: Optional["ActionReactionEngine"] = None

    @classmethod
    def get_instance(cls) -> "ActionReactionEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.total_reactions_processed: int = 0
        self.declarative_rules: Dict[str, Any] = {}
        self._load_from_settings()

    def _load_from_settings(self) -> None:
        cfg = SettingsRegistry.get_instance().get("action_reactions")
        if isinstance(cfg, dict):
            self.declarative_rules = cfg.get("action_reactions", {})

    def evaluate_declarative_rule(
        self,
        observer: Any,
        actor: Any,
        event_type: str,
        details: Dict[str, Any],
        context: Any,
        current_tick: int
    ) -> Optional[ReactionResult]:
        """Evaluates declarative reaction rules defined in action_reactions.json."""
        if not self.declarative_rules:
            self._load_from_settings()

        if event_type not in self.declarative_rules:
            return None

        event_cfg = self.declarative_rules[event_type]
        rules_list = event_cfg.get("rules", []) if isinstance(event_cfg, dict) else []

        obs_proxy = EntityScopeProxy(observer)
        act_proxy = EntityScopeProxy(actor)
        sp_obs = getattr(observer, "social_profile", {}) or {}
        is_spouse = (sp_obs.get("spouse_id") == actor.id) if (sp_obs and actor) else False

        eval_scope = {
            "observer": obs_proxy,
            "actor": act_proxy,
            "details": details,
            "is_spouse": is_spouse,
            "honor": obs_proxy.moral_honor
        }

        for rule in rules_list:
            cond_expr = rule.get("condition", "True")
            try:
                # Safe evaluation without builtins
                match = bool(eval(cond_expr, {"__builtins__": {}}, eval_scope))
            except Exception as e:
                logger.warning(f"Error evaluating reaction rule condition '{cond_expr}': {e}")
                match = False

            if match:
                self.total_reactions_processed += 1
                r_type_str = rule.get("reaction_type", "VOYEURISTIC_AMUSEMENT")
                try:
                    r_type = ReactionType(r_type_str)
                except Exception:
                    r_type = ReactionType.VOYEURISTIC_AMUSEMENT

                # 1. Apply feelings deltas
                deltas = rule.get("feelings_delta", {})
                for k, v in deltas.items():
                    if hasattr(observer, "adjust_feeling"):
                        observer.adjust_feeling(k, float(v))

                # 2. Append memory tags
                tags = rule.get("memory_tags", [])
                if tags and context and actor:
                    from src.society.subjective_perception import SubjectivePerceptionEngine
                    subj_eng = SubjectivePerceptionEngine.get_instance()
                    imp = subj_eng.get_impression(observer.id, actor.id)
                    for t in tags:
                        if t not in imp.perceived_tags:
                            imp.perceived_tags.append(t)
                    if "EXPOSED_HYPOCRITE" in tags:
                        imp.moral_purity = 0.0
                        imp.vice_association = 100.0

                # 3. Format biographical summary
                tmpl = rule.get("biographical_summary_template", "{actor_name} performed action ({event_type}) in {location_id}.")
                summary = tmpl.format(
                    actor_name=getattr(actor, "name", "Actor") if actor else "Actor",
                    observer_name=getattr(observer, "name", "Observer") if observer else "Observer",
                    location_id=getattr(observer, "location_id", "town") if observer else "town",
                    event_type=event_type
                )

                exec_act = rule.get("executed_action")
                return ReactionResult(
                    reaction_type=r_type,
                    observer_id=observer.id,
                    target_id=actor.id if actor else None,
                    event_type=event_type,
                    emotional_deltas=deltas,
                    biographical_summary=summary,
                    executed_action=exec_act,
                    metadata=rule.get("metadata", {})
                )

        return None

    def evaluate_reaction(
        self,
        observer: Any,
        actor: Any,
        event_type: str,
        details: Dict[str, Any],
        context: Any,
        current_tick: int = 0
    ) -> ReactionResult:
        # 1. Evaluate Declarative Rules First
        decl_res = self.evaluate_declarative_rule(observer, actor, event_type, details, context, current_tick)
        if decl_res:
            return decl_res

        # 2. Fallback Continuous Trait Evaluation (Spousal Infidelity & Unlisted Events)
        p = getattr(observer, "personality", {}) or {}
        p_neuro = float(p.get("neuroticism", 0.5))
        p_extra = float(p.get("extraversion", 0.5))
        p_agree = float(p.get("agreeableness", 0.5))
        p_cons = float(p.get("conscientiousness", 0.5))
        p_open = float(p.get("openness", 0.5))

        m = getattr(observer, "mental_attributes", {}) or {}
        composure = float(m.get("composure", 50.0))
        shrewdness = float(m.get("shrewdness", 50.0))

        ancillary_drives = getattr(observer, "ancillary_drives", {}) or {}
        alcohol = float(ancillary_drives.get("alcohol_dependence", 0.0))
        voyeurism = float(ancillary_drives.get("voyeurism", 0.0))

        sp = getattr(observer, "social_profile", {}) or {}
        honor = float(sp.get("moral_values", {}).get("honor", 0.5))

        feelings = getattr(observer, "feelings", {}) or {}
        cur_stress = float(feelings.get("stress", 0.0))
        cur_grief = float(feelings.get("grief", 0.0))

        is_spouse = (sp.get("spouse_id") == actor.id) if (sp and actor) else False
        is_betrayed_spouse = (is_spouse and event_type in ("INFIDELITY_BETRAYAL", "SECRET_RENDEZVOUS_EXPOSED"))

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"

        confrontation_score = (p_neuro * 40.0) + ((1.0 - p_agree) * 30.0) + (alcohol * 1.2) - (composure * 0.4)
        if is_betrayed_spouse:
            confrontation_score += 35.0

        withdrawal_score = ((1.0 - p_extra) * 35.0) + (p_neuro * 35.0) + (cur_grief * 0.5) - (composure * 0.2)
        if is_betrayed_spouse:
            withdrawal_score += 30.0

        litigation_score = (composure * 0.40) + (p_cons * 30.0) + (shrewdness * 0.30) + (honor * 20.0)
        if is_betrayed_spouse:
            litigation_score += 25.0

        rng = context.get_stream("action_reaction", f"{observer.id}_{actor.id}") if hasattr(context, "get_stream") else context.random
        noise = (rng.random() - 0.5) * 15.0

        confrontation_score += noise
        withdrawal_score += noise
        litigation_score += noise

        self.total_reactions_processed += 1

        if is_betrayed_spouse:
            if confrontation_score >= max(withdrawal_score, litigation_score):
                deltas = {"resentment": 65.0, "jealousy": 60.0, "stress": 40.0, "contentment": -45.0, "pride": -20.0}
                observer.adjust_feeling("resentment", deltas["resentment"])
                observer.adjust_feeling("jealousy", deltas["jealousy"])
                observer.adjust_feeling("stress", deltas["stress"])
                observer.adjust_feeling("contentment", deltas["contentment"])

                summary = f"Erupted in explosive anger upon discovering {actor.name}'s betrayal in {observer.location_id}, triggering a heated confrontation!"
                observer.record_biographical_entry(current_tick, time_iso, "EXPLOSIVE_INFIDELITY_CONFRONTATION", summary)
                return ReactionResult(
                    reaction_type=ReactionType.EXPLOSIVE_CONFRONTATION,
                    observer_id=observer.id,
                    target_id=actor.id,
                    event_type=event_type,
                    emotional_deltas=deltas,
                    biographical_summary=summary,
                    executed_action="EXPLOSIVE_CONFRONTATION"
                )

            elif withdrawal_score >= litigation_score:
                deltas = {"grief": 70.0, "resentment": 45.0, "jealousy": 45.0, "loneliness": 50.0, "contentment": -60.0, "stress": 30.0}
                observer.adjust_feeling("grief", deltas["grief"])
                observer.adjust_feeling("resentment", deltas["resentment"])
                observer.adjust_feeling("jealousy", deltas["jealousy"])
                observer.adjust_feeling("loneliness", deltas["loneliness"])
                observer.adjust_feeling("contentment", deltas["contentment"])

                summary = f"Collapsed into profound grief and melancholic withdrawal upon learning of spouse {actor.name}'s unfaithfulness."
                observer.record_biographical_entry(current_tick, time_iso, "DEPRESSIVE_INFIDELITY_WITHDRAWAL", summary)
                return ReactionResult(
                    reaction_type=ReactionType.DEPRESSIVE_WITHDRAWAL,
                    observer_id=observer.id,
                    target_id=actor.id,
                    event_type=event_type,
                    emotional_deltas=deltas,
                    biographical_summary=summary,
                    executed_action="DEPRESSIVE_WITHDRAWAL"
                )

            else:
                deltas = {"resentment": 45.0, "jealousy": 45.0, "contempt": 50.0, "composure": 10.0, "contentment": -25.0}
                observer.adjust_feeling("resentment", deltas["resentment"])
                observer.adjust_feeling("jealousy", deltas["jealousy"])
                observer.adjust_feeling("contentment", deltas["contentment"])

                summary = f"Maintained cold, calculated composure upon uncovering spouse {actor.name}'s infidelity, initiating formal legal estrangement."
                observer.record_biographical_entry(current_tick, time_iso, "CALCULATED_INFIDELITY_LITIGATION", summary)
                return ReactionResult(
                    reaction_type=ReactionType.CALCULATED_LITIGATION,
                    observer_id=observer.id,
                    target_id=actor.id,
                    event_type=event_type,
                    emotional_deltas=deltas,
                    biographical_summary=summary,
                    executed_action="CALCULATED_LITIGATION"
                )

        deltas = {"contentment": 2.0}
        act_name = getattr(actor, "name", "Actor") if actor else "Actor"
        summary = f"Observed {act_name}'s action ({event_type}) in {getattr(observer, 'location_id', 'town')}."
        return ReactionResult(
            reaction_type=ReactionType.VOYEURISTIC_AMUSEMENT,
            observer_id=observer.id,
            target_id=actor.id if actor else None,
            event_type=event_type,
            emotional_deltas=deltas,
            biographical_summary=summary
        )