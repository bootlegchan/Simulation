
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from src.configuration.settings import SettingsRegistry

@dataclass
class LifeGoalSpec:
    goal_id: str
    name: str
    description: str
    goal_type: str = "ACHIEVEMENT"
    target_wealth_gold: float = 0.0
    target_primary_skill: float = 0.0
    target_crafted_goods: int = 0
    target_trades_count: int = 0
    target_civic_standing: float = 0.0
    target_piety_standing: float = 0.0
    target_spousal_affection: float = 0.0
    target_contentment: float = 0.0
    target_crimes_committed: int = 0
    target_career_earnings_gold: float = 0.0
    max_tolerated_spousal_resentment: float = 15.0
    daily_maintenance_pride: float = 8.0
    utility_modifiers: Dict[str, float] = field(default_factory=dict)
    fulfillment_points_on_completion: float = 30.0

    @property
    def id(self) -> str:
        return self.goal_id

class LifeGoalEngine:

    _instance: Optional["LifeGoalEngine"] = None

    @classmethod
    def get_instance(cls) -> "LifeGoalEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.goals: Dict[str, LifeGoalSpec] = {}
        self.agent_goals: Dict[str, str] = {}
        self.completed_milestones: Dict[str, Set[str]] = {}
        self.ongoing_days_maintained: Dict[str, int] = {}
        self.total_milestones_achieved: int = 0
        self.total_ongoing_cycles_maintained: int = 0
        self.total_aspiration_strains_count: int = 0
        self._load_from_settings()

    def _load_from_settings(self) -> None:
        cfg = SettingsRegistry.get_instance().get("life_goals")
        g_defs = cfg.get("life_goals", {})
        self.goals.clear()

        for g_id, data in g_defs.items():
            self.goals[g_id] = LifeGoalSpec(
                goal_id=g_id,
                name=data.get("name", "Life Aspiration"),
                description=data.get("description", ""),
                goal_type=data.get("goal_type", "ACHIEVEMENT"),
                target_wealth_gold=float(data.get("target_wealth_gold", 0.0)),
                target_primary_skill=float(data.get("target_primary_skill", 0.0)),
                target_crafted_goods=int(data.get("target_crafted_goods", 0)),
                target_trades_count=int(data.get("target_trades_count", 0)),
                target_civic_standing=float(data.get("target_civic_standing", 0.0)),
                target_piety_standing=float(data.get("target_piety_standing", 0.0)),
                target_spousal_affection=float(data.get("target_spousal_affection", 0.0)),
                target_contentment=float(data.get("target_contentment", 0.0)),
                target_crimes_committed=int(data.get("target_crimes_committed", 0)),
                target_career_earnings_gold=float(data.get("target_career_earnings_gold", 0.0)),
                max_tolerated_spousal_resentment=float(data.get("max_tolerated_spousal_resentment", 15.0)),
                daily_maintenance_pride=float(data.get("daily_maintenance_pride", 8.0)),
                utility_modifiers=dict(data.get("utility_modifiers", {})),
                fulfillment_points_on_completion=float(data.get("fulfillment_points_on_completion", 30.0))
            )

    def assign_goals(self, context: Any) -> None:

        if not hasattr(context, "npcs") or not context.npcs:
            return
        if not self.goals:
            self._load_from_settings()

        for npc in context.npcs.values():
            if not getattr(npc, "is_alive", True):
                continue
            if npc.id in self.agent_goals:
                continue

            cog = getattr(npc, "cognition", {}) or {}
            if isinstance(cog, dict):
                if "assigned_life_goals" in cog:
                    self.agent_goals[npc.id] = cog["assigned_life_goals"]
                    continue
                elif "assigned_life_goal" in cog:
                    self.agent_goals[npc.id] = cog["assigned_life_goal"]
                    continue

            occ = (getattr(npc, "occupation", "") or "").lower()
            ancillary_drives = getattr(npc, "ancillary_drives", {}) or {}
            sp = getattr(npc, "social_profile", {}) or {}
            crime_prop = float(ancillary_drives.get("crime_propensity", 0.0))
            has_partner = bool(sp.get("spouse_id") or sp.get("partner_id"))

            chosen_goal = "DEVOTED_SPOUSE" if has_partner else "PILLAR_OF_THE_COMMUNITY"

            if crime_prop >= 40.0 or npc.has_capability("OUTLAW"):
                chosen_goal = "OUTLAW_KINGPIN"
            elif getattr(npc, "economic_role", "") == "RETAIL_VENDOR":
                chosen_goal = "DYNASTIC_MERCHANT"
            elif getattr(npc, "economic_role", "") in ("WHOLESALE_PROCESSOR", "PRIMARY_PRODUCER") or getattr(npc, "skill_tier", "") == "MASTER_SPECIALIST":
                chosen_goal = "MASTER_ARTISAN"
            elif getattr(npc, "is_civic_role", False):
                chosen_goal = "CIVIC_PATRICIAN"
            elif npc.has_capability("PASTORAL") or npc.has_capability("HEALING"):
                chosen_goal = "PILLAR_OF_THE_COMMUNITY"
            elif has_partner:
                chosen_goal = "DEVOTED_SPOUSE"

            self.agent_goals[npc.id] = chosen_goal

    def get_agent_goal(self, npc_id: str) -> Optional[LifeGoalSpec]:
        g_id = self.agent_goals.get(npc_id)

        if g_id == "DEVOTED_HOUSEHOLD" and "DEVOTED_SPOUSE" in self.goals:
            return self.goals["DEVOTED_SPOUSE"]
        return self.goals.get(g_id) if g_id else None

    def calculate_progress(self, npc: Any, context: Optional[Any] = None) -> float:

        goal = self.get_agent_goal(npc.id)
        if not goal:
            return 0.0

        ratios: List[float] = []

        if goal.target_wealth_gold > 0:
            ratios.append(min(1.0, float(getattr(npc, "wealth", 0.0)) / goal.target_wealth_gold))

        if goal.target_career_earnings_gold > 0:
            earnings = float(getattr(npc, "career_statistics", {}).get("career_earnings_gold", 0.0))
            ratios.append(min(1.0, earnings / goal.target_career_earnings_gold))

        if goal.target_primary_skill > 0:
            skills = getattr(npc, "skills", {}) or {}
            top_skill = max(skills.values()) if skills else 15.0
            ratios.append(min(1.0, top_skill / goal.target_primary_skill))

        if goal.target_crafted_goods > 0:
            crafted = int(getattr(npc, "career_statistics", {}).get("goods_crafted_count", 0))
            ratios.append(min(1.0, crafted / goal.target_crafted_goods))

        if goal.target_crimes_committed > 0:
            crimes = int(getattr(npc, "career_statistics", {}).get("crimes_committed", 0))
            ratios.append(min(1.0, crimes / goal.target_crimes_committed))

        if goal.target_civic_standing > 0:
            sp = getattr(npc, "social_profile", {}) or {}
            standing = float(sp.get("reputation_facets", {}).get("civic_standing", 50.0))
            ratios.append(min(1.0, standing / goal.target_civic_standing))

        if goal.target_piety_standing > 0:
            sp = getattr(npc, "social_profile", {}) or {}
            piety = float(sp.get("reputation_facets", {}).get("moral_piety", 50.0))
            ratios.append(min(1.0, piety / goal.target_piety_standing))

        if goal.target_contentment > 0:
            cont = float(getattr(npc, "feelings", {}).get("contentment", 50.0))
            ratios.append(min(1.0, cont / goal.target_contentment))

        if goal.target_spousal_affection > 0:
            sp = getattr(npc, "social_profile", {}) or {}
            spouse_id = sp.get("spouse_id") or sp.get("partner_id")
            if context and hasattr(context, "npcs") and spouse_id and spouse_id in context.npcs:
                rom_eng = context.get_service("affinity_link_engine")
                if rom_eng and hasattr(rom_eng, "get_or_create_bond"):
                    bond = rom_eng.get_or_create_bond(npc.id, spouse_id, context=context)
                    affect_ratio = min(1.0, bond.affinity_metric_a / goal.target_spousal_affection)

                    spouse = context.npcs[spouse_id]
                    s_resent = float(spouse.get_feeling("resentment")) if hasattr(spouse, "get_feeling") else 0.0
                    if s_resent > goal.max_tolerated_spousal_resentment:
                        penalty = (s_resent - goal.max_tolerated_spousal_resentment) / 30.0
                        affect_ratio = max(0.0, affect_ratio - penalty)

                    s_grief = float(spouse.get_feeling("grief")) if hasattr(spouse, "get_feeling") else 0.0
                    if s_grief > 25.0:
                        affect_ratio *= 0.70

                    ratios.append(round(affect_ratio, 3))

                    harmony_ratio = max(0.0, 1.0 - (s_resent / 40.0))
                    ratios.append(round(harmony_ratio, 3))
                else:
                    ratios.append(0.50)
            else:

                ratios.append(0.0)

        if not ratios:
            return 0.50

        return round(sum(ratios) / len(ratios), 3)

    def get_utility_steering_modifiers(self, npc: Any) -> Dict[str, float]:

        g_entry = self.agent_goals.get(npc.id)
        if not g_entry:
            cog = getattr(npc, "cognition", {}) or {}
            if isinstance(cog, dict):
                g_entry = cog.get("assigned_life_goals") or cog.get("assigned_life_goal")

        if isinstance(g_entry, (list, tuple)):
            combined_mods: Dict[str, float] = {}
            for gid in g_entry:
                goal_spec = self.goals.get(gid)
                if goal_spec:
                    for k, mult in goal_spec.utility_modifiers.items():
                        combined_mods[k] = round(combined_mods.get(k, 1.0) * float(mult), 3)
            return combined_mods
        elif isinstance(g_entry, str):
            goal = self.goals.get(g_entry)
            return dict(goal.utility_modifiers) if goal else {}
        return {}

    def evaluate_milestones(self, context: Any, current_tick: int) -> List[Dict[str, Any]]:

        if not hasattr(context, "npcs") or not context.npcs:
            return []

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
        achievements = []

        cfg = SettingsRegistry.get_instance().get("life_goals").get("aspiration_dynamics", {})
        maint_thresh = float(cfg.get("ongoing_maintenance_threshold", 0.80))
        strain_thresh = float(cfg.get("ongoing_strain_threshold", 0.40))

        for npc in context.npcs.values():
            if not getattr(npc, "is_alive", True):
                continue
            goal = self.get_agent_goal(npc.id)
            if not goal:
                continue

            progress = self.calculate_progress(npc, context)
            milestones = self.completed_milestones.setdefault(npc.id, set())

            if goal.goal_type == "ONGOING_MAINTENANCE":
                if progress >= maint_thresh:

                    days = self.ongoing_days_maintained.get(npc.id, 0) + 1
                    self.ongoing_days_maintained[npc.id] = days
                    self.total_ongoing_cycles_maintained += 1

                    npc.adjust_feeling("pride", goal.daily_maintenance_pride)
                    npc.adjust_feeling("contentment", 6.0)
                    if hasattr(npc, "fulfillment") and hasattr(npc.fulfillment, "add_score"):
                        npc.fulfillment.add_score("legacy", 0.5)

                    if days % 7 == 0:
                        npc.record_biographical_entry(
                            current_tick, time_iso, "ONGOING_GOAL_MAINTAINED",
                            f"Faithfully maintained lifelong aspiration as '{goal.name}' for {days} days (progress: {progress * 100:.1f}%)."
                        )
                        achievements.append({"npc_id": npc.id, "type": "ONGOING_MAINTAINED", "goal": goal.name, "days": days})

                elif progress < strain_thresh:

                    basic_sustenance_met = float(getattr(npc, "wealth", 0.0)) >= 3.0 and float(npc.needs.get("hunger", 0.0)) < 40.0
                    stability_met = (getattr(npc, "home_location_id", None) is not None or getattr(npc, "rented_lodging_room_id", None) is not None)

                    consecutive_strains = self.ongoing_days_maintained.get(f"strain_days_{npc.id}", 0) + 1
                    self.ongoing_days_maintained[f"strain_days_{npc.id}"] = consecutive_strains

                    if basic_sustenance_met or stability_met:

                        npc.adjust_feeling("stress", 2.0)
                    else:
                        npc.adjust_feeling("stress", 8.0)
                        npc.adjust_feeling("guilt", 5.0)

                    if consecutive_strains >= 7:
                        self._pivot_agent_aspiration(npc, context, current_tick, time_iso)
                        self.ongoing_days_maintained[f"strain_days_{npc.id}"] = 0
                    elif consecutive_strains % 7 == 1:
                        self.total_aspiration_strains_count += 1
                        self.ongoing_days_maintained[npc.id] = 0
                        npc.record_biographical_entry(
                            current_tick, time_iso, "ASPIRATION_STRAIN",
                            f"Felt mild friction in lifelong aspiration '{goal.name}' (progress: {progress * 100:.1f}%); focusing on foundational security."
                        )
                        achievements.append({"npc_id": npc.id, "type": "ASPIRATION_STRAIN", "goal": goal.name, "progress": progress})

            else:

                if progress >= 0.50 and "HALFWAY" not in milestones:
                    milestones.add("HALFWAY")
                    npc.adjust_feeling("contentment", 15.0)
                    npc.adjust_feeling("pride", 15.0)
                    self.total_milestones_achieved += 1
                    npc.record_biographical_entry(
                        current_tick, time_iso, "LIFE_MILESTONE_ACHIEVED",
                        f"Surpassed halfway mark (50%) toward life aspiration '{goal.name}'."
                    )
                    achievements.append({"npc_id": npc.id, "milestone": "HALFWAY", "goal": goal.name})

                if progress >= 1.0 and "COMPLETED" not in milestones:
                    milestones.add("COMPLETED")
                    npc.adjust_feeling("contentment", 25.0)
                    npc.adjust_feeling("pride", 30.0)
                    if hasattr(npc, "fulfillment") and hasattr(npc.fulfillment, "add_score"):
                        npc.fulfillment.add_score("legacy", goal.fulfillment_points_on_completion)
                    self.total_milestones_achieved += 1
                    npc.record_biographical_entry(
                        current_tick, time_iso, "LIFE_GOAL_FULFILLED",
                        f"Triumphantly fulfilled lifelong aspiration '{goal.name}'! Awarded {goal.fulfillment_points_on_completion} fulfillment points."
                    )
                    achievements.append({"npc_id": npc.id, "milestone": "COMPLETED", "goal": goal.name})

        return achievements

    def _pivot_agent_aspiration(self, npc: Any, context: Any, current_tick: int, time_iso: str) -> None:

        occ_l = (getattr(npc, "occupation", "") or "").lower()
        sp = getattr(npc, "social_profile", {}) or {}
        partner_id = sp.get("partner_id") or sp.get("spouse_id")

        if partner_id:
            new_goal_id = "goal_homestead_guardian"
            new_goal_name = "Devoted Spouse & Homestead Guardian"
        elif getattr(npc, "economic_role", "") in ("WHOLESALE_PROCESSOR", "RETAIL_VENDOR", "PRIMARY_PRODUCER") or getattr(npc, "skill_tier", "") == "MASTER_SPECIALIST":
            new_goal_id = "goal_guildmaster_trade"
            new_goal_name = "Master Artisan of the Workshop"
        elif npc.has_capability("PASTORAL"):
            new_goal_id = "goal_parish_pillar"
            new_goal_name = "Pillar of Parish Faith & Charity"
        else:
            new_goal_id = "goal_patrician_legacy"
            new_goal_name = "Patrician Civic Legacy & Stability"

        cfg = SettingsRegistry.get_instance().get("life_goals")
        g_defs = cfg.get("life_goals", {})
        if new_goal_id in g_defs:
            new_spec = LifeGoalSpec.from_dict(g_defs[new_goal_id])
            self.agent_goals[npc.id] = new_spec
            cog = getattr(npc, "cognitive_profile", {}) or {}
            cog["assigned_life_goal"] = new_spec
            npc.cognitive_profile = cog

            npc.adjust_feeling("stress", -15.0)
            npc.adjust_feeling("contentment", 15.0)
            npc.record_biographical_entry(
                current_tick, time_iso, "ASPIRATION_DIVERGENCE_PIVOT",
                f"Pivoted life focus and embraced new aspiration '{new_goal_name}', setting aside prior strain to pursue personal fulfillment."
            )
