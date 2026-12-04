"""Habituation loops, ancillary_drive tolerance/withdrawal dynamics, and subjective cognitive appraisals."""
from typing import Any, Dict, List, Optional, Set, Tuple

class HabituationEngine:
    """
    Central Habituation & Addiction Engine.
    Models daily ancillary_drive tolerance accumulation, withdrawal friction, and behavioral conditioning
    for risk_wager, alcohol, and illicit pursuits.
    """
    _instance: Optional["HabituationEngine"] = None

    @classmethod
    def get_instance(cls) -> "HabituationEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.total_withdrawal_crises: int = 0
        self.total_tolerance_cycles: int = 0

    def clear(self) -> None:
        self.total_withdrawal_crises = 0
        self.total_tolerance_cycles = 0

    def process_daily_habit_decay_and_withdrawal(self, npc: Any, tick: int = 0, context: Optional[Any] = None) -> Dict[str, Any]:
        """
        Evaluates daily habituation:
        1. Tolerance decay: Unused tolerances decay slowly toward baseline.
        2. AncillaryDrive withdrawal: Characters with high ancillary_drive drives (risk_wager, alcohol) who haven't indulged
           experience somatic/emotional withdrawal strain (elevated stress, depressed contentment).
        3. Habit reinforcement: Indulgence updates conditioning.
        """
        ancillary_drives = getattr(npc, "ancillary_drives", {}) or {}
        feelings = getattr(npc, "feelings", {}) or {}
        time_iso = context.clock.current_virtual_time_iso if (context and hasattr(context, "clock") and context.clock) else f"Tick {tick}"

        # 1. RiskWager ancillary_drive withdrawal
        gambling_drive = float(ancillary_drives.get("gambling_drive", 0.0))
        recent_bio = getattr(npc, "biographical_log", [])[-20:]
        recent_gambled = any("dice_hazard" in e.get("description", "").lower() or "wager" in e.get("description", "").lower() for e in recent_bio)

        withdrawal_triggered = False
        stress_gain = 0.0
        contentment_drop = 0.0

        if gambling_drive >= 40.0 and not recent_gambled:
            # Craving unfulfilled: withdrawal agitation
            stress_gain += min(15.0, gambling_drive * 0.15)
            contentment_drop += min(12.0, gambling_drive * 0.12)
            withdrawal_triggered = True

        # 2. Alcohol tolerance decay and craving
        alcohol_tol = float(ancillary_drives.get("alcohol_tolerance", 0.0))
        recent_drank = any("ale" in e.get("description", "").lower() or "tavern" in e.get("description", "").lower() for e in recent_bio)

        if alcohol_tol > 5.0 and not recent_drank:
            # Tolerance naturally wanes without drinking
            ancillary_drives["alcohol_tolerance"] = max(0.0, round(alcohol_tol - 1.5, 2))
            self.total_tolerance_cycles += 1
        elif recent_drank:
            # Tolerance increases slightly with regular drinking
            ancillary_drives["alcohol_tolerance"] = min(100.0, round(alcohol_tol + 0.8, 2))
            self.total_tolerance_cycles += 1

        if withdrawal_triggered:
            self.total_withdrawal_crises += 1
            if hasattr(npc, "adjust_feeling"):
                npc.adjust_feeling("stress", stress_gain)
                npc.adjust_feeling("contentment", -contentment_drop)

            if gambling_drive >= 60.0 and tick > 0:
                npc.record_biographical_entry(
                    tick, time_iso, "VICE_WITHDRAWAL_STRAIN",
                    f"Suffered irritable restlessness and ancillary_drive withdrawal cravings; longing for high-stakes games."
                )

        return {
            "npc_id": getattr(npc, "id", ""),
            "withdrawal_active": withdrawal_triggered,
            "stress_delta": round(stress_gain, 1),
            "contentment_delta": round(-contentment_drop, 1)
        }


class SubjectiveCognitionEngine:
    """
    Models cognitive framing, subjective appraisals, optimism/pessimism biases,
    and perceived risk discounting under emotional stress.
    """
    _instance: Optional["SubjectiveCognitionEngine"] = None

    @classmethod
    def get_instance(cls) -> "SubjectiveCognitionEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}

    def calculate_subjective_risk_discount(self, npc: Any) -> float:
        """
        Under high desperation, panic, or acute stress, agents underestimate risks
        and overestimate success probabilities (Tunnel Vision).
        """
        stress = float(getattr(npc, "feelings", {}).get("stress", 0.0))
        hunger = float(getattr(npc, "needs", {}).get("hunger", 0.0))

        risk_discount = 1.0
        if stress > 60.0 or hunger > 70.0:
            urgency = max((stress - 60.0) / 40.0, (hunger - 70.0) / 30.0)
            risk_discount = max(0.25, 1.0 - (urgency * 0.70))
        return round(risk_discount, 3)

    def evaluate_subjective_framing(self, npc: Any, objective_utility: float, action_category: str) -> float:
        """Applies character subjective framing biases to an objective action utility."""
        p = getattr(npc, "personality", {}) or {}
        ext = float(p.get("extraversion", 0.5))
        neu = float(p.get("neuroticism", 0.5))

        # Extraverts have optimistic appraisal of social/leisure opportunities
        if "social" in action_category.lower() or "dining" in action_category.lower():
            return objective_utility * (0.85 + (ext * 0.30))

        # High neuroticism inflates perceived threat and avoidance
        if "risk" in action_category.lower() or "illicit" in action_category.lower():
            return objective_utility * (1.20 - (neu * 0.40))

        return objective_utility



# -----------------------------------------------------------------------------
# HIERARCHICAL TASK NETWORK (HTN) PLANNER & UTILITY FUSION
# -----------------------------------------------------------------------------
from dataclasses import dataclass, field
import uuid
from src.core.temporal_scheduler import ConditionGate, TaskStage, MultiPartTaskChain

@dataclass
class HTNPlanBranch:
    branch_id: str
    branch_name: str
    strategy_type: str                   # POPULIST_CAMPAIGN, LEGAL_SABOTAGE, GUILD_PRESSURE, LEVERAGE_EXPOSURE
    base_feasibility: float = 0.5        # 0.0 to 1.0
    required_wealth: float = 0.0
    required_min_shrewdness: float = 0.0
    required_min_honor: float = 0.0
    stages: List[TaskStage] = field(default_factory=list)

    def calculate_branch_utility(self, npc: Any, context: Any = None) -> float:
        """Evaluates Softmax utility potential of this plan sub-tree based on NPC attributes, wealth, and mood."""
        if float(getattr(npc, "wealth", 0.0)) < self.required_wealth:
            return 0.0
            
        m_attrs = getattr(npc, "mental_attributes", {}) or {}
        shrewdness = float(m_attrs.get("shrewdness", 45.0))
        if shrewdness < self.required_min_shrewdness:
            return 0.0
            
        sp = getattr(npc, "social_profile", {}) or {}
        honor = float(sp.get("moral_values", {}).get("honor", 0.5)) if isinstance(sp, dict) else 0.5
        if honor < self.required_min_honor:
            return 0.0

        p = getattr(npc, "personality", {}) or {}
        ext = float(p.get("extraversion", 0.5))
        cons = float(p.get("conscientiousness", 0.5))

        u = self.base_feasibility * 40.0 + (ext * 20.0) + (cons * 15.0)
        if hasattr(npc, "affective_state") and npc.affective_state:
            u += npc.affective_state.pleasure * 10.0 + npc.affective_state.dominance * 15.0

        return max(5.0, u)


class HTNPlanner:
    """
    Hierarchical Task Network (HTN) & Softmax Utility Fusion Engine.
    Decomposes high-level strategic goals into competing plan sub-trees
    and registers the winning branch as an active MultiPartTaskChain in AgentIntentQueue.
    """
    _instance: Optional["HTNPlanner"] = None

    @classmethod
    def get_instance(cls) -> "HTNPlanner":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.registered_goals: Dict[str, List[HTNPlanBranch]] = {}
        self.total_htn_plans_generated: int = 0
        self._initialize_default_htn_trees()

    def _initialize_default_htn_trees(self) -> None:
        # Goal: OUST_CIVIC_RIVAL / MUNICIPAL_CAMPAIGN
        b1 = HTNPlanBranch(
            branch_id="plan_populist_campaign",
            branch_name="Populist Civic Campaign",
            strategy_type="POPULIST_CAMPAIGN",
            base_feasibility=0.75,
            required_wealth=15.0,
            required_min_honor=0.55,
            stages=[
                TaskStage(0, "Sponsor Municipal Infrastructure Work", "commission_public_works"),
                TaskStage(1, "Sponsor Communal Feast at Tavern", "sponsor_communal_feast", condition_gate=ConditionGate(min_energy=30.0, max_hunger=50.0)),
                TaskStage(2, "Solicit Civic Election Votes", "campaign_for_election")
            ]
        )
        b2 = HTNPlanBranch(
            branch_id="plan_legal_sabotage",
            branch_name="Legal ResourceClaim Exposure",
            strategy_type="LEGAL_SABOTAGE",
            base_feasibility=0.65,
            required_wealth=25.0,
            required_min_shrewdness=50.0,
            stages=[
                TaskStage(0, "Gather Forensic Evidence / Dossier", "inspect_rendezvous_clues"),
                TaskStage(1, "File Arbitration ResourceClaim DisputeCase", "file_lawsuit", condition_gate=ConditionGate(required_location="town_hall")),
                TaskStage(2, "Expose Public TelemetryAlert at Plaza", "expose_public_scandal")
            ]
        )
        b3 = HTNPlanBranch(
            branch_id="plan_guild_cartel_pressure",
            branch_name="Guild Cartel Economic Lockout",
            strategy_type="GUILD_PRESSURE",
            base_feasibility=0.70,
            required_wealth=35.0,
            stages=[
                TaskStage(0, "Convene Merchant Guild Cartel Assembly", "convene_guild_assembly"),
                TaskStage(1, "Set Cartel Monopoly Price Floor", "set_cartel_price_floor"),
                TaskStage(2, "Cut Supply Lines to Opponent", "cut_supply_lines")
            ]
        )
        self.registered_goals["OUST_CIVIC_RIVAL"] = [b1, b2, b3]

    def decompose_strategic_goal(self, npc: Any, goal_name: str, context: Any) -> Optional[MultiPartTaskChain]:
        """Decomposes strategic goal using HTN utility fusion and enqueues winning branch."""
        branches = self.registered_goals.get(goal_name, [])
        if not branches:
            return None

        # Evaluate Softmax utilities for all candidate plan branches
        branch_utils = {b.branch_id: b.calculate_branch_utility(npc, context) for b in branches}
        valid_branches = {k: v for k, v in branch_utils.items() if v > 0.0}
        if not valid_branches:
            return None

        # Select winning branch via max utility
        winning_id = max(valid_branches.items(), key=lambda x: x[1])[0]
        winning_branch = next(b for b in branches if b.branch_id == winning_id)

        # Convert HTN branch into MultiPartTaskChain
        chain_id = f"htn_{goal_name.lower()}_{uuid.uuid4().hex[:8]}"
        chain = MultiPartTaskChain(
            chain_id=chain_id,
            chain_name=f"HTN Strategy: {winning_branch.branch_name}",
            unique_key=f"htn_goal__{goal_name}__{npc.id}",
            stages=list(winning_branch.stages),
            current_stage_index=0,
            status="IN_PROGRESS"
        )

        # Register in AgentIntentQueue
        sched = context.get_service("temporal_scheduler") if hasattr(context, "get_service") else None
        if sched and hasattr(sched, "get_or_create_intent_queue"):
            iq = sched.get_or_create_intent_queue(npc.id)
            iq.register_task_chain(chain)
            self.total_htn_plans_generated += 1
            
            time_iso = context.clock.current_virtual_time_iso if context and hasattr(context, "clock") and context.clock else f"Tick {context.clock.current_tick}"
            npc.record_biographical_entry(
                context.clock.current_tick, time_iso, "HTN_STRATEGIC_PLAN_DECOMPOSED",
                f"Decomposed strategic goal '{goal_name}' into HTN Branch Plan: {winning_branch.branch_name}."
            )
            return chain

        return None