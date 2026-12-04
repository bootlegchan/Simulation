"""
Dynamic Elastic Multi-Attribute Benefit Resolution Engine.
Computes runtime, elastic multi-attribute benefits and utility modifiers for merchant offerings,
services, commodities, and social gatherings. Operates dynamically on vendor skills,
affective states, room atmosphere, micro-climate weather, civic decrees, and epidemic conditions,
while allowing external subsystems to register dynamic hooks and modifiers.
"""

from dataclasses import dataclass, field
import math
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.configuration.settings import SettingsRegistry


@dataclass
class BenefitModifierHook:
    hook_id: str
    domain: str  # "OFFERING", "GATHERING", "UTILITY"
    callback: Callable[..., Dict[str, float]]
    priority: int = 50


class DynamicMultiAttributeBenefitEngine:
    """
    Central Dynamic Elastic Multi-Attribute Benefit Engine.
    Resolves, modulates, and scales runtime multi-attribute benefits for all merchant transactions,
    services, and communal gatherings without rigid static dictionaries or code coupling.
    """
    _instance: Optional["DynamicMultiAttributeBenefitEngine"] = None

    @classmethod
    def get_instance(cls) -> "DynamicMultiAttributeBenefitEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.custom_hooks: List[BenefitModifierHook] = []
        self._load_from_settings()

    def clear(self) -> None:
        self.custom_hooks.clear()
        self._load_from_settings()

    def _load_from_settings(self) -> None:
        pass

    def register_modifier_hook(self, hook_id: str, domain: str, callback: Callable[..., Dict[str, float]], priority: int = 50) -> None:
        """Registers a dynamic modifier callback hook from an external subsystem or expansion pack."""
        hook = BenefitModifierHook(hook_id=hook_id, domain=domain.upper(), callback=callback, priority=priority)
        self.custom_hooks.append(hook)
        self.custom_hooks.sort(key=lambda h: h.priority)

    def resolve_offering_benefits(
        self,
        vendor: Optional[Any],
        customer: Any,
        offering_spec: Dict[str, Any],
        context: Any
    ) -> Dict[str, float]:
        """
        Calculates dynamic, elastic multi-attribute benefits for a transaction or offering.
        Modulates baseline benefits using live vendor skills, emotional state, room atmosphere,
        micro-climate weather, civic decrees, and epidemic status.
        """
        # 1. Resolve baseline benefits from offering spec or category defaults
        base_benefits: Dict[str, float] = {}
        declared_duals = offering_spec.get("dual_benefits") or offering_spec.get("benefits") or {}
        if isinstance(declared_duals, dict):
            base_benefits = dict(declared_duals)

        cat = str(offering_spec.get("category", "")).upper()
        s_type = str(offering_spec.get("source_type", "")).upper()

        # Fallback category baselines if none declared
        if not base_benefits:
            if "BAKERY" in s_type or "BAKERY" in cat:
                base_benefits = {"hunger_relief": 40.0, "social_relief": 12.0, "stress_relief": -5.0}
            elif "TAVERN" in s_type or "TAVERN" in cat:
                base_benefits = {"hunger_relief": 35.0, "social_relief": 20.0, "stress_relief": -6.0}
            elif "APOTHECARY" in cat or "HERBALISM" in cat or "MEDICINE" in cat:
                base_benefits = {"vitality_relief": 35.0, "stress_relief": -15.0, "contentment_boost": 10.0}
            elif "TAILORING" in cat or "APPAREL" in cat or "TEXTILE" in cat:
                base_benefits = {"somatic_comfort": 30.0, "physical_hygiene": 20.0, "status_satisfaction": 25.0, "courtship_appeal": 15.0}
            elif "RELAXATION" in cat or "LUXURY" in cat:
                base_benefits = {"energy_recovery": 20.0, "stress_relief": -25.0, "contentment_boost": 18.0}
            elif "RISK_WAGER" in cat:
                base_benefits = {"vice_thrill": 30.0, "social_relief": 25.0, "pride_boost": 20.0}
            elif "CREDIT" in cat or "FINANCE" in cat or "BANKING" in cat:
                base_benefits = {"liquidity_relief": 30.0, "stress_relief": -20.0, "composure_boost": 12.0}
            else:
                base_benefits = {"hunger_relief": 30.0, "contentment_boost": 8.0}

        # 2. Modulator A: Vendor Skill Rating & Craftsmanship Quality
        quality_mult = 1.0
        if vendor:
            s_eval = offering_spec.get("skill_eval") or offering_spec.get("required_skill_name") or "crafting"
            skill_val = float(vendor.get_skill(s_eval)) if hasattr(vendor, "get_skill") else 50.0
            quality_mult = 0.75 + (skill_val / 100.0) * 0.50

        # 3. Modulator B: Vendor Affective State & Emotional Kinetics
        emotion_mult = 1.0
        if vendor and hasattr(vendor, "feelings") and isinstance(vendor.feelings, dict):
            v_feel = vendor.feelings
            c_val = float(v_feel.get("contentment", 50.0))
            p_val = float(v_feel.get("pride", 50.0))
            s_val = float(v_feel.get("stress", 0.0))
            g_val = float(v_feel.get("grief", 0.0))
            emotion_mult = 0.85 + (c_val / 100.0) * 0.20 + (p_val / 100.0) * 0.15 - (s_val / 100.0) * 0.15 - (g_val / 100.0) * 0.20
            emotion_mult = max(0.50, min(1.60, emotion_mult))

        # 4. Modulator C: Micro-Climate Weather & Ambient Temperature Elasticity
        weather_mult = 1.0
        temp_c = 18.0
        if context:
            clim_eng = context.get_service("micro_climate_engine") if hasattr(context, "get_service") else None
            w_state = getattr(clim_eng, "current_weather", None) if clim_eng else None
            if w_state:
                temp_c = float(getattr(w_state, "ambient_temperature", 18.0))
                # Cold outdoor temperatures (<10°C) increase elasticity/value of thermal insulation apparel, warm hearth food, hot bakery items & bathhouse relaxation
                if temp_c < 10.0 and ("BAKERY" in s_type or "TAVERN" in s_type or "RELAXATION" in cat or "TAILORING" in cat or "APPAREL" in cat or "TEXTILE" in cat):
                    weather_mult = 1.25 + max(0.0, (10.0 - temp_c) * 0.02)
                elif temp_c > 28.0 and ("APPAREL" in cat or "TAILORING" in cat or "TEXTILE" in cat):
                    weather_mult = 1.20 + max(0.0, (temp_c - 28.0) * 0.02)

        # 5. Modulator D: Active Epidemics & Pathogen Conditions
        epidemic_mult = 1.0
        if context and ("APOTHECARY" in cat or "HERBALISM" in cat or "MEDICINE" in cat):
            epid_eng = context.get_service("epidemiology_engine") if hasattr(context, "get_service") else None
            if epid_eng and hasattr(epid_eng, "infections") and len(epid_eng.infections) > 0:
                epidemic_mult = 1.50 + min(1.0, len(epid_eng.infections) * 0.10)

        # 6. Modulator E: Room Atmosphere & Social Density
        room_mult = 1.0
        if context and hasattr(context, "npcs") and vendor and getattr(vendor, "location_id", None):
            co_located = sum(1 for p in context.npcs.values() if p.location_id == vendor.location_id and getattr(p, "is_alive", True))
            if "TAVERN" in s_type or "BAKERY" in s_type or "RISK_WAGER" in cat:
                # Social density boosts social atmosphere benefits up to 10 co-located patrons
                room_mult = 1.0 + min(0.50, (co_located / 10.0) * 0.50)

        # Compute combined dynamic elasticity scalar
        total_scalar = quality_mult * emotion_mult * weather_mult * epidemic_mult * room_mult

        resolved_benefits: Dict[str, float] = {}
        for k, base_val in base_benefits.items():
            if base_val < 0:
                # Negative values (stress relief) become more negative (higher stress reduction)
                resolved_benefits[k] = round(base_val * total_scalar, 2)
            else:
                resolved_benefits[k] = round(base_val * total_scalar, 2)

        # 7. Execute Custom Extensible Modifier Hooks
        for hook in self.custom_hooks:
            if hook.domain in ("OFFERING", "ALL"):
                try:
                    mod_dict = hook.callback(vendor, customer, offering_spec, resolved_benefits, context)
                    if isinstance(mod_dict, dict):
                        for k, v in mod_dict.items():
                            resolved_benefits[k] = round(resolved_benefits.get(k, 0.0) + float(v), 2)
                except Exception:
                    pass

        return resolved_benefits

    def resolve_gathering_benefits(
        self,
        gathering_type: str,
        room_id: str,
        attendee: Any,
        context: Any
    ) -> Dict[str, float]:
        """
        Calculates dynamic elastic benefits for attending a civic, fraternal, or cultural gathering.
        Modulates benefits based on attendee density, leader presence, room quality, weather, and decrees.
        """
        gt_u = gathering_type.upper()
        base_benefits = {
            "social_relief": 30.0,
            "contentment_boost": 12.0,
            "stress_relief": -10.0
        }

        # 1. Gathering Type Specific Baselines
        if "GUILD_CONCLAVE" in gt_u:
            base_benefits = {"social_relief": 35.0, "trade_skill_xp": 2.5, "pride_boost": 15.0, "contentment_boost": 12.0}
        elif "VILLAGE_TOURNAMENT" in gt_u:
            base_benefits = {"social_relief": 40.0, "energy_recovery": 15.0, "stress_relief": -18.0, "contentment_boost": 15.0}
        elif "THEATRICAL_PAGEANT" in gt_u:
            base_benefits = {"social_relief": 35.0, "contentment_boost": 20.0, "stress_relief": -15.0, "pad_pleasure_impulse": 0.25}
        elif "SOLSTICE_FESTIVAL" in gt_u:
            base_benefits = {"social_relief": 50.0, "free_feast_hunger_relief": 30.0, "stress_relief": -25.0, "contentment_boost": 25.0}

        # 2. Modulate by Co-located Attendance Density
        attendee_count = 1
        if context and hasattr(context, "npcs") and room_id:
            attendee_count = sum(1 for p in context.npcs.values() if p.location_id == room_id and getattr(p, "is_alive", True))

        density_mult = max(0.80, min(1.80, 0.80 + (attendee_count / 8.0) * 0.80))

        # 3. Modulate by Weather & Season
        weather_mult = 1.0
        if context:
            clim_eng = context.get_service("micro_climate_engine") if hasattr(context, "get_service") else None
            w_state = getattr(clim_eng, "current_weather", None) if clim_eng else None
            if w_state:
                if w_state.season == "SUMMER" and "SOLSTICE_FESTIVAL" in gt_u:
                    weather_mult = 1.30
                elif w_state.ambient_temperature < 0.0 and "TOURNAMENT" in gt_u:
                    weather_mult = 0.75  # Freezing weather dampens outdoor athletic crowds

        total_scalar = density_mult * weather_mult

        resolved_benefits: Dict[str, float] = {}
        for k, base_val in base_benefits.items():
            if isinstance(base_val, float) and base_val < 0:
                resolved_benefits[k] = round(base_val * total_scalar, 2)
            elif isinstance(base_val, float):
                resolved_benefits[k] = round(base_val * total_scalar, 2)
            else:
                resolved_benefits[k] = base_val

        # Execute Custom Modifier Hooks for Gatherings
        for hook in self.custom_hooks:
            if hook.domain in ("GATHERING", "ALL"):
                try:
                    mod_dict = hook.callback(gathering_type, room_id, attendee, resolved_benefits, context)
                    if isinstance(mod_dict, dict):
                        for k, v in mod_dict.items():
                            resolved_benefits[k] = round(resolved_benefits.get(k, 0.0) + float(v), 2)
                except Exception:
                    pass

        return resolved_benefits

    def calculate_candidate_utility_modifiers(
        self,
        diner: Any,
        candidate: Any,
        context: Any
    ) -> Dict[str, float]:
        """
        Computes dynamic multi-attribute utility modifiers for option candidate ranking in IntelligentFoodSelector.
        Allows other systems (gossip, atmosphere, hearth longing) to dynamically adjust candidate appeal.
        """
        breakdown: Dict[str, float] = {}
        social_need = float(diner.needs.get("social", 50.0))
        s_type = str(getattr(candidate, "source_type", "")).upper()

        if "TAVERN" in s_type:
            # Tavern atmosphere utility scales dynamically with co-located social crowding
            u_social_bonus = max(0.0, (1.0 - (social_need / 100.0)) * 18.0)
            breakdown["social_atmosphere"] = u_social_bonus
        elif "BAKERY" in s_type:
            # Bakery counter community gossip utility scales dynamically with social depletion
            u_gossip_bonus = max(0.0, (1.0 - (social_need / 100.0)) * 12.0)
            breakdown["community_gossip"] = u_gossip_bonus

        # Execute Custom Utility Hooks
        for hook in self.custom_hooks:
            if hook.domain in ("UTILITY", "ALL"):
                try:
                    mod_dict = hook.callback(diner, candidate, breakdown, context)
                    if isinstance(mod_dict, dict):
                        for k, v in mod_dict.items():
                            breakdown[k] = round(breakdown.get(k, 0.0) + float(v), 2)
                except Exception:
                    pass

        return breakdown
