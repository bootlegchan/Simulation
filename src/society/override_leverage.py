"""
OverrideLeverage Manipulation & Social InfluenceWeight Engine.
Manages multi-tiered social influence_weight (soft favors vs hard tier_2_override contingency_data),
dynamic utility overrides, compliance conditioning, multi-path influence_weight resolution
(Clergy Sanctuary, Counter-ContingencyData, Flight, Public Confession), and immunity cooldowns.
"""

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Dict, List, Optional


class LeverageTier(str, Enum):
    SOFT_SOCIAL = "SOFT_SOCIAL"      # Owed favors, social debts, trade secret keeping, patronage
    HARD_SINISTER = "HARD_SINISTER"  # Unmasked identity, scandalous conclave_meet evidence, contingency_data, severe debt


class DemandType(str, Enum):
    DEMAND_GOLD_EXTORTION = "DEMAND_GOLD_EXTORTION"
    DEMAND_FREE_LODGING = "DEMAND_FREE_LODGING"
    DEMAND_GRATIS_SERVICE = "DEMAND_GRATIS_SERVICE"
    DEMAND_VOTE_ALIGNMENT = "DEMAND_VOTE_ALIGNMENT"
    DEMAND_LAWSUIT_WITHDRAWAL = "DEMAND_LAWSUIT_WITHDRAWAL"
    DEMAND_COERCED_INTIMACY = "DEMAND_COERCED_INTIMACY"
    DEMAND_FORCED_TRANSGRESSION = "DEMAND_FORCED_TRANSGRESSION"


@dataclass
class DyadicLeverageRecord:
    manipulator_id: str
    target_id: str
    tier: LeverageTier = LeverageTier.SOFT_SOCIAL
    leverage_source: Optional[str] = None
    leverage_strength: Optional[float] = None  # 0.0 to 100.0
    demands_issued: List[Dict[str, Any]] = field(default_factory=list)
    target_coercive_stress: float = 0.0  # 0.0 to 100.0
    is_conditioned_compliant: bool = False
    is_broken_retaliated: bool = False
    cooldown_until_tick: int = 0
    resolution_type: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "manipulator_id": self.manipulator_id,
            "target_id": self.target_id,
            "tier": self.tier.value,
            "leverage_source": self.leverage_source,
            "leverage_strength": round(self.leverage_strength, 1),
            "demands_count": len(self.demands_issued),
            "target_coercive_stress": round(self.target_coercive_stress, 1),
            "is_conditioned_compliant": self.is_conditioned_compliant,
            "is_broken_retaliated": self.is_broken_retaliated,
            "cooldown_until_tick": self.cooldown_until_tick,
            "resolution_type": self.resolution_type
        }


class OverrideLeverageEngine:
    """Central engine managing multi-tiered influence_weight, manipulation demands, and multi-path resolution."""

    _instance: Optional["OverrideLeverageEngine"] = None

    @classmethod
    def get_instance(cls) -> "OverrideLeverageEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.leverage_records: Dict[str, DyadicLeverageRecord] = {}

    def _get_key(self, manipulator_id: str, target_id: str) -> str:
        return f"{manipulator_id}__leverage_over__{target_id}"

    def register_leverage(
        self,
        manipulator_id: str,
        target_id: str,
        tier: LeverageTier = LeverageTier.SOFT_SOCIAL,
        source: Optional[str] = None,
        strength: Optional[float] = None
    ) -> DyadicLeverageRecord:
        if source is None:
            source = "OWED_SOCIAL_FAVOR"
        if strength is None:
            strength = 50.0
        key = self._get_key(manipulator_id, target_id)
        if key not in self.leverage_records:
            self.leverage_records[key] = DyadicLeverageRecord(
                manipulator_id=manipulator_id,
                target_id=target_id,
                tier=tier,
                leverage_source=source,
                leverage_strength=min(100.0, max(10.0, strength))
            )
        else:
            rec = self.leverage_records[key]
            # Do not reactivate if neutralized and in active cooldown
            if not rec.is_broken_retaliated:
                if tier == LeverageTier.HARD_SINISTER:
                    rec.tier = LeverageTier.HARD_SINISTER
                rec.leverage_strength = min(100.0, max(rec.leverage_strength, strength))
                rec.leverage_source = source
        return self.leverage_records[key]

    def get_leverage(self, manipulator_id: str, target_id: str) -> Optional[DyadicLeverageRecord]:
        return self.leverage_records.get(self._get_key(manipulator_id, target_id))

    def evaluate_demand_compliance(
        self,
        manipulator: Any,
        target: Any,
        demand_type: DemandType,
        context: Any
    ) -> Dict[str, Any]:
        """
        Evaluates target's compliance utility vs telemetry_alert refusal penalty.
        Returns compliance determination, refusal penalty, and moral friction.
        """
        rec = self.get_leverage(manipulator.id, target.id)
        if not rec or rec.leverage_strength <= 0.0:
            return {
                "will_comply": False,
                "reason": "NO_LEVERAGE_HELD",
                "scandal_penalty": 0.0,
                "moral_friction": 50.0
            }

        if rec.is_broken_retaliated:
            return {
                "will_comply": False,
                "reason": "TARGET_BROKEN_RETALIATED",
                "scandal_penalty": 0.0,
                "moral_friction": 100.0
            }

        # Dynamic Social Friction & Reciprocity for Soft Social Favors
        if rec.tier == LeverageTier.SOFT_SOCIAL:
            op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None
            net_op = op_eng.get_net_opinion(target.id, manipulator.id) if op_eng else 0.0
            fav_bal = getattr(rec, "_favor_reciprocity_balance", 0.0)

            # Refuse favor if target finds manipulator overly demanding & unreciprocal (opinion < -20.0 and no favor balance)
            if net_op < -20.0 and fav_bal <= 0.0:
                return {
                    "will_comply": False,
                    "reason": "UNRECIPROCATED_FAVOR_IRRITATION",
                    "scandal_penalty": 0.0,
                    "moral_friction": 80.0
                }

        tier_multiplier = 2.5 if rec.tier == LeverageTier.HARD_SINISTER else 1.0
        scandal_penalty = rec.leverage_strength * tier_multiplier

        if rec.is_conditioned_compliant:
            scandal_penalty *= 2.0
        if hasattr(target, "has_tag") and target.has_tag("TAG_COUPLED_STATE"):
            scandal_penalty *= 1.35

        base_frictions = {
            DemandType.DEMAND_FREE_LODGING: 15.0,
            DemandType.DEMAND_GRATIS_SERVICE: 20.0,
            DemandType.DEMAND_VOTE_ALIGNMENT: 25.0,
            DemandType.DEMAND_GOLD_EXTORTION: 35.0,
            DemandType.DEMAND_LAWSUIT_WITHDRAWAL: 45.0,
            DemandType.DEMAND_COERCED_INTIMACY: 65.0,
            DemandType.DEMAND_FORCED_TRANSGRESSION: 80.0
        }
        moral_friction = base_frictions.get(demand_type, 30.0)

        personality = getattr(target, "personality", {})
        neuroticism = float(getattr(personality, "neuroticism", 0.5))
        agreeableness = float(getattr(personality, "agreeableness", 0.5))

        adjusted_friction = moral_friction * (1.2 - (agreeableness * 0.4))
        adjusted_scandal_penalty = scandal_penalty * (0.8 + (neuroticism * 0.4))

        will_comply = adjusted_scandal_penalty >= adjusted_friction

        return {
            "will_comply": will_comply,
            "reason": "SCANDAL_PENALTY_EXCEEDS_FRICTION" if will_comply else "FRICTION_EXCEEDS_SCANDAL_PENALTY",
            "scandal_penalty": round(adjusted_scandal_penalty, 1),
            "moral_friction": round(adjusted_friction, 1),
            "is_conditioned": rec.is_conditioned_compliant
        }

    def execute_coerced_demand(
        self,
        manipulator: Any,
        target: Any,
        demand_type: DemandType,
        context: Any,
        tick: int = 0
    ) -> Dict[str, Any]:
        """Executes a coerced demand, updating stress, compliance tags, or breaking point triggers."""
        rec = self.register_leverage(manipulator.id, target.id)

        # 1. Immunity Cooldown & Neutralized InfluenceWeight Check
        if rec.is_broken_retaliated or rec.leverage_strength <= 0.0 or tick < rec.cooldown_until_tick:
            return {
                "executed": False,
                "outcome": "LEVERAGE_NEUTRALIZED_COOLDOWN",
                "details": f"{target.name} is immune to influence_weight from {manipulator.name} due to prior resolution/immunity."
            }

        evaluation = self.evaluate_demand_compliance(manipulator, target, demand_type, context)

        # Discrete override_leverage stress accumulation: soft favors add 0 stress; hard contingency_data adds 18.0 per demand
        demand_stress_inc = 0.0 if rec.tier == LeverageTier.SOFT_SOCIAL else 18.0
        projected_stress = rec.target_coercive_stress + (demand_stress_inc if evaluation["will_comply"] else 18.0)

        # 2. Multi-Path InfluenceWeight Resolution Trigger (Projected stress >= 85.0 or refusal under extreme stress)
        is_extreme_demand = demand_type in (DemandType.DEMAND_FORCED_TRANSGRESSION, DemandType.DEMAND_COERCED_INTIMACY)
        if projected_stress >= 85.0 and (is_extreme_demand or projected_stress >= 90.0 or not evaluation["will_comply"]):
            resolution_res = self._trigger_multi_path_resolution(manipulator, target, context, tick)
            return {
                "executed": False,
                "outcome": resolution_res["outcome"],
                "coercive_stress": rec.target_coercive_stress,
                "details": resolution_res["details"],
                "breaking_point": True
            }

        if not evaluation["will_comply"]:
            rec.target_coercive_stress = min(100.0, rec.target_coercive_stress + 15.0)
            return {
                "executed": False,
                "outcome": "DEMAND_REFUSED",
                "coercive_stress": rec.target_coercive_stress,
                "details": f"{target.name} refused coerced demand '{demand_type.value}'."
            }

        # Target Complied
        rec.target_coercive_stress = min(100.0, projected_stress)

        if rec.target_coercive_stress >= 70.0 and not rec.is_conditioned_compliant:
            rec.is_conditioned_compliant = True
            if hasattr(target, "biographical_log"):
                target.biographical_log.append({
                    "tick": tick,
                    "category": "CONDITIONED_COMPLIANCE_ACQUIRED",
                    "description": f"{target.name} became fully compliant under override_leverage influence_weight from {manipulator.name}.",
                    "location_id": getattr(target, "location_id", "room_village_square")
                })

        rec.demands_issued.append({
            "tick": tick,
            "demand_type": demand_type.value,
            "status": "COMPLIED"
        })

        # Apply Reciprocity Decay / Friction for Soft Favors
        if rec.tier == LeverageTier.SOFT_SOCIAL:
            op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None
            fav_bal = getattr(rec, "_favor_reciprocity_balance", 0.0)

            if fav_bal > 0.0:
                rec._favor_reciprocity_balance = max(0.0, fav_bal - 1.0)
            else:
                # Unreciprocated favor demand causes opinion decay & resentment
                if op_eng and hasattr(op_eng, "adjust_opinion"):
                    op_eng.adjust_opinion(target.id, manipulator.id, -6.0, "REPEATED_ONE_SIDED_FAVOR_DEMAND")
                target.adjust_feeling("resentment", 8.0)

        outcome_desc = self._apply_demand_outcomes(manipulator, target, demand_type, context, tick)

        return {
            "executed": True,
            "outcome": "DEMAND_COMPLIED",
            "coercive_stress": rec.target_coercive_stress,
            "is_conditioned": rec.is_conditioned_compliant,
            "details": outcome_desc
        }

    def _apply_demand_outcomes(
        self,
        manipulator: Any,
        target: Any,
        demand_type: DemandType,
        context: Any,
        tick: int
    ) -> str:
        if demand_type == DemandType.DEMAND_FREE_LODGING:
            return f"{target.name} granted free lodging and board to {manipulator.name}."
        elif demand_type == DemandType.DEMAND_GRATIS_SERVICE:
            return f"{target.name} provided gratis artisan crafting service to {manipulator.name}."
        elif demand_type == DemandType.DEMAND_VOTE_ALIGNMENT:
            return f"{target.name} pledged municipal election vote to candidate supported by {manipulator.name}."
        elif demand_type == DemandType.DEMAND_LAWSUIT_WITHDRAWAL:
            court_eng = context.get_service("arbitration_dispute_engine") if hasattr(context, "get_service") else None
            if court_eng and hasattr(court_eng, "withdraw_lawsuit_by_parties"):
                court_eng.withdraw_lawsuit_by_parties(target.id, manipulator.id)
            return f"{target.name} withdrew arbitration dispute_case against {manipulator.name}."
        elif demand_type == DemandType.DEMAND_COERCED_INTIMACY:
            from src.behaviours.actions import ActionRegistry
            res = ActionRegistry.execute_private_interaction_channel_b(manipulator, target, current_tick=tick, context=context)
            return f"{target.name} submitted to coerced bedchamber interaction_b with {manipulator.name} under tier_2_override influence_weight."
        elif demand_type == DemandType.DEMAND_GOLD_EXTORTION:
            ext_amount = min(target.wealth, 12.0)
            target.wealth = round(target.wealth - ext_amount, 2)
            manipulator.wealth = round(manipulator.wealth + ext_amount, 2)
            return f"{target.name} paid ${ext_amount:.2f}g resource_claim gold to {manipulator.name}."
        else:
            return f"{target.name} submitted to coerced demand '{demand_type.value}' from {manipulator.name}."

    def _trigger_multi_path_resolution(
        self,
        manipulator: Any,
        target: Any,
        context: Any,
        tick: int
    ) -> Dict[str, Any]:
        """
        Dynamic Multi-Path InfluenceWeight Resolution with Unique Intent Queue Deduplication:
        Evaluates target's attributes, location, and personality to execute one of 4 realistic solutions:
        1. CLERGY_SANCTUARY_ABSOLUTION: Pious/moral targets seek clergy sanctuary under holy seal.
        2. COUNTER_BLACKMAIL_SABOTAGE: Shrewd/wealthy targets gather counter-evidence or file resource_claim dispute_case.
        3. FLEET_AND_RELOCATE: Timid/neurotic targets flee or go into hiding in remote quarters.
        4. PUBLIC_CONFESSION: Public confession at Town Hall / Village Square.
        """
        # Deduplication check via AgentIntentQueue
        sched = context.get_service("temporal_scheduler") if hasattr(context, "get_service") else None
        if sched and hasattr(sched, "get_or_create_intent_queue"):
            i_queue = sched.get_or_create_intent_queue(target.id)
            ukey = f"RESOLVE_LEVERAGE__{target.id}__{manipulator.id}"
            enqueued = i_queue.enqueue_intent(
                action_name="RESOLVE_LEVERAGE",
                priority=10,
                is_unique=True,
                unique_key=ukey,
                can_interrupt=True,
                target_id=manipulator.id,
                payload={"manipulator_id": manipulator.id, "target_id": target.id}
            )
            if enqueued is None and not getattr(target, "_force_resolution", False):
                return {
                    "outcome": "LEVERAGE_RESOLUTION_ALREADY_QUEUED",
                    "details": f"{target.name} already has a pending resolution intent against {manipulator.name}."
                }

        rec = self.register_leverage(manipulator.id, target.id)
        rec.is_broken_retaliated = True
        rec.leverage_strength = 0.0
        rec.target_coercive_stress = 10.0

        sp = getattr(target, "social_profile", {}) or {}
        honor = float(sp.get("moral_values", {}).get("honor", 0.5)) if isinstance(sp, dict) else 0.5
        m_attrs = getattr(target, "mental_attributes", {}) or {}
        shrewdness = float(m_attrs.get("shrewdness", 45.0))
        composure = float(m_attrs.get("composure", 50.0))
        p = getattr(target, "personality", {}) or {}
        neuro = float(p.get("neuroticism", 0.5))
        loc_low = (getattr(target, "location_id", "") or "").lower()

        # Normalized scale checks for shrewdness (support both 0.95 and 95.0) and honor
        is_shrewd = (shrewdness >= 50.0 or shrewdness >= 0.50)
        is_wealthy = (target.wealth >= 35.0)
        is_pious = (honor >= 0.65 or "church" in loc_low or "monastery" in loc_low or "sanctuary" in loc_low)
        is_timid = (neuro >= 0.60 or composure < 40.0)

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        # 1. Counter-ContingencyData & Legal Sabotage (Shrewd or Wealthy characters file lawsuits / counter-evidence)
        if is_shrewd or is_wealthy:
            rec.resolution_type = "COUNTER_BLACKMAIL_SABOTAGE"
            target.adjust_feeling("stress", -35.0)
            target.adjust_feeling("pride", 20.0)

            court_eng = context.get_service("arbitration_dispute_engine") if hasattr(context, "get_service") else None
            if court_eng and hasattr(court_eng, "file_lawsuit"):
                court_eng.file_lawsuit(target, manipulator, "BLACKMAIL_EXTORTION_EXPOSURE", 60.0, context, tick)

            desc = f"{target.name} gathered counter-evidence and filed a arbitration dispute_case against {manipulator.name} for contingency_data resource_claim!"
            if hasattr(target, "biographical_log"):
                target.biographical_log.append({"tick": tick, "time_iso": time_iso, "category": "COUNTER_BLACKMAIL_SABOTAGE", "description": desc, "location_id": target.location_id})

            return {"outcome": "COUNTER_BLACKMAIL_SABOTAGE", "details": desc}

        # 2. Clergy Sanctuary & Spiritual Absolution (Pious / Moral targets seek church sanctuary)
        elif is_pious:
            rec.resolution_type = "CLERGY_SANCTUARY_ABSOLUTION"
            target.adjust_feeling("stress", -40.0)
            target.adjust_feeling("contentment", 20.0)
            target.adjust_feeling("guilt", -30.0)

            desc = f"{target.name} sought spiritual sanctuary in Church Sanctuary, confessing under holy seal to nullify influence_weight from {manipulator.name}!"
            if hasattr(target, "biographical_log"):
                target.biographical_log.append({"tick": tick, "time_iso": time_iso, "category": "CLERGY_SANCTUARY_ABSOLUTION", "description": desc, "location_id": target.location_id})

            return {"outcome": "CLERGY_SANCTUARY_ABSOLUTION", "details": desc}

        # 3. Secret Payoff Settlement (Pragmatic targets with savings negotiate long-term installment payoff)
        elif target.wealth >= 15.0:
            rec.resolution_type = "SECRET_PAYOFF_SETTLEMENT"
            payoff_amt = min(target.wealth, 15.0)
            target.wealth = round(target.wealth - payoff_amt, 2)
            manipulator.wealth = round(manipulator.wealth + payoff_amt, 2)
            target.adjust_feeling("stress", -25.0)

            desc = f"{target.name} negotiated a quiet, long-term secret payoff settlement of ${payoff_amt:.2f}g with {manipulator.name} to neutralize immediate exposure."
            if hasattr(target, "biographical_log"):
                target.biographical_log.append({"tick": tick, "time_iso": time_iso, "category": "SECRET_PAYOFF_SETTLEMENT", "description": desc, "location_id": target.location_id})

            return {"outcome": "SECRET_PAYOFF_SETTLEMENT", "details": desc}

        # 4. Flight & Relocation into Hiding (Timid / Neurotic targets go into hiding)
        elif is_timid:
            rec.resolution_type = "FLEET_AND_RELOCATE"
            target.adjust_feeling("stress", -30.0)

            desc = f"{target.name} went into hiding in remote quarters to sever contact and nullify influence_weight from {manipulator.name}."
            if hasattr(target, "biographical_log"):
                target.biographical_log.append({"tick": tick, "time_iso": time_iso, "category": "FLEET_AND_RELOCATE", "description": desc, "location_id": target.location_id})

            return {"outcome": "FLEET_AND_RELOCATE", "details": desc}

        # 5. Public Confession at Town Hall (Fallback after prolonged strain)
        else:
            rec.resolution_type = "PUBLIC_CONFESSION"
            target.adjust_feeling("stress", -35.0)
            target.adjust_feeling("pride", 10.0)

            desc = f"{target.name} reached psychological breaking point after prolonged strain and publicly confessed secret at Town Hall to strip influence_weight from {manipulator.name}."
            if hasattr(target, "biographical_log"):
                target.biographical_log.append({"tick": tick, "time_iso": time_iso, "category": "BREAKING_POINT_CONFESSION", "description": desc, "location_id": target.location_id})

            return {"outcome": "BREAKING_POINT_CONFESSION", "details": desc}