"""Autonomous NPC Entity with S-Curve Metabolic Hunger Decay & Career Ledgers."""
from typing import Any, Dict, List, Optional, Tuple
from src.entities.base import BaseEntity
from src.entities.item import ItemInstance
from src.entities.status_tags import TaggedEntityMixin, StatusTag, TagScope
from src.entities.fulfillment import FulfillmentProfile, FulfillmentType

class NPC(BaseEntity, TaggedEntityMixin):
    _feelings_config: Optional[Dict[str, Any]] = None
    _envelope_engine: Optional[Any] = None
    _romance_config: Optional[Dict[str, Any]] = None

    def __init__(
        self,
        npc_id: str,
        name: str,
        location_id: Optional[str] = None,
        occupation: Optional[str] = None,
        home_location_id: Optional[str] = None,
        work_location_id: Optional[str] = None,
        needs: Optional[Dict[str, float]] = None,
        decay_rates: Optional[Dict[str, float]] = None,
        attributes: Optional[Dict[str, float]] = None,
        personality: Optional[Dict[str, float]] = None,
        inventory: Optional[List[ItemInstance]] = None,
        wealth: Optional[float] = None,
        faction_id: Optional[str] = None,
        civic_role: Optional[str] = None,
        social_profile: Optional[Dict[str, Any]] = None,
        feelings: Optional[Dict[str, float]] = None,
        moral_erosion: Optional[float] = None,
        skills: Optional[Dict[str, float]] = None,
        physical_attributes: Optional[Dict[str, float]] = None,
        mental_attributes: Optional[Dict[str, float]] = None,
        career_statistics: Optional[Dict[str, Any]] = None,
        fulfillment: Optional[Any] = None,
        ancillary_drives: Optional[Dict[str, float]] = None,
        cognition: Optional[Dict[str, Any]] = None,
        mental_map: Optional[Dict[str, Any]] = None,
        acquaintances: Optional[Dict[str, Any]] = None,
        biographical_log: Optional[List[Dict[str, Any]]] = None,
        origin_id: Optional[str] = None,
        ethical_framework: Optional[str] = None,
        leisure_quirk: Optional[str] = None,
        life_goal_stage: int = 1,
        mentor_id: Optional[str] = None,
        apprentice_ids: Optional[List[str]] = None,
        phenotype_id: Optional[str] = None,
        attire_style_id: Optional[str] = None,
        attire_cleanliness: Optional[float] = None,
        work_stains: Optional[List[str]] = None,
        somatic_expression_id: Optional[str] = None,
        olfactory_scent_id: Optional[str] = None,
        gender: Optional[str] = None,
        age_ticks: Optional[int] = None,
        capabilities: Optional[List[str]] = None,
    ):
        super().__init__(npc_id, name, "npc", location_id)
        TaggedEntityMixin.__init__(self)

        from src.configuration.settings import SettingsRegistry
        npc_defaults = SettingsRegistry.get_instance().get("simulation_config").get("npc_default_initialization", {})

        self.occupation = occupation or npc_defaults.get("default_occupation", "Commoner")
        wealth = wealth if wealth is not None else float(npc_defaults.get("default_wealth", 50.0))
        moral_erosion = moral_erosion if moral_erosion is not None else float(npc_defaults.get("default_moral_erosion", 10.0))
        origin_id = origin_id or npc_defaults.get("default_origin_id", "AGRARIAN_CROFTER")
        ethical_framework = ethical_framework or npc_defaults.get("default_ethical_framework", "UTILITARIAN_PRAGMATIST")
        phenotype_id = phenotype_id or npc_defaults.get("default_phenotype_id", "STOCKY_BRAWNY")
        attire_style_id = attire_style_id or npc_defaults.get("default_attire_style_id", "COARSE_PAUPER_RAGS")
        attire_cleanliness = attire_cleanliness if attire_cleanliness is not None else float(npc_defaults.get("default_attire_cleanliness", 60.0))
        somatic_expression_id = somatic_expression_id or npc_defaults.get("default_somatic_expression_id", "PRISTINE_SERENE")
        olfactory_scent_id = olfactory_scent_id or npc_defaults.get("default_olfactory_scent_id", "scent_damp_soil")
        self.home_location_id = home_location_id
        self.work_location_id = work_location_id

        self.needs: Dict[str, float] = {"hunger": 20.0, "energy": 90.0, "social": 50.0}
        if needs:
            self.needs.update(needs)

        self.decay_rates: Dict[str, float] = {"hunger": 0.05, "energy": -0.07, "social": -0.05}
        if decay_rates:
            self.decay_rates.update(decay_rates)

        self.attributes = attributes or {"strength": 10.0, "intelligence": 10.0, "stamina": 10.0}
        self.personality = personality or {"openness": 0.5, "conscientiousness": 0.5, "extraversion": 0.5, "agreeableness": 0.5, "neuroticism": 0.5}
        self.inventory: List[ItemInstance] = inventory if inventory is not None else []
        self._wealth = max(0.0, round(float(wealth), 2))
        self.current_state = "IDLE"
        self.current_action = "IDLE"
        self.faction_id = faction_id
        self.civic_role = civic_role
        self.gender: str = gender or "MALE"
        self.age_ticks: int = int(age_ticks) if age_ticks is not None else 360000
        self.capabilities: List[str] = list(capabilities or [])

        self.social_profile = social_profile or {
            "moral_values": {"loyalty": 0.7, "honor": 0.8, "ambition": 0.5},
            "reputation_facets": {"trustworthiness": 75.0, "temperament": 50.0},
            "social_class": "COMMONER",
            "background": "Local citizen with deep roots."
        }

        from src.entities.affective_state import AffectiveState
        self.affective_state = AffectiveState(
            npc_id=self.id,
            openness=float(self.personality.get("openness", 0.5)),
            conscientiousness=float(self.personality.get("conscientiousness", 0.5)),
            extraversion=float(self.personality.get("extraversion", 0.5)),
            agreeableness=float(self.personality.get("agreeableness", 0.5)),
            neuroticism=float(self.personality.get("neuroticism", 0.5))
        )
        self.feelings: Dict[str, float] = self.affective_state.get_feelings_dict()
        if feelings:
            self.feelings.update(feelings)

        self.moral_erosion: float = max(0.0, min(100.0, moral_erosion))
        self.action_resistance: Dict[str, float] = {}
        self.biographical_log: List[Dict[str, Any]] = list(biographical_log or [])

        from src.entities.occupations import OccupationRegistry
        occ_reg = OccupationRegistry.get_instance()
        self.skills: Dict[str, float] = dict(skills or occ_reg.get_default_skills(occupation))

        self.physical_attributes: Dict[str, float] = physical_attributes or {
            "constitution": 50.0, "work_rate": 55.0, "agility": 50.0, "pain_tolerance": 45.0, "recovery_rate": 50.0
        }
        self.mental_attributes: Dict[str, float] = mental_attributes or {
            "composure": 50.0, "ambition": 50.0, "leadership": 40.0, "adaptability": 50.0, "loyalty": 60.0, "shrewdness": 45.0
        }

        self.career_statistics: Dict[str, Any] = career_statistics or {
            "career_earnings_gold": 0.0,
            "taxes_paid_gold": 0.0,
            "goods_crafted_count": 0,
            "trades_executed_count": 0,
            "contracts_fulfilled": 0,
            "crimes_committed": 0,
        }

        self.fulfillment = fulfillment if isinstance(fulfillment, FulfillmentProfile) else FulfillmentProfile()
        self.ancillary_drives = ancillary_drives or {"alcohol_dependence": 0.0, "gambling_drive": 0.0, "crime_propensity": 0.0, "vice_indulgence": 0.0}
        self.cognition = cognition or {"decision_quality": "Rational", "laziness": 0.2}
        self.mental_map = mental_map or {}
        self.acquaintances = acquaintances or {}

        self.intimacy_drive: float = 50.0
        self.unmet_intimacy_tension: float = 10.0
        self.last_intimacy_tick: int = 0
        self.household_id: Optional[str] = None
        self._unassessed_earnings_gold: float = 0.0
        self.intent_horizon: Optional[Any] = None
        self.active_thoughts: List[Dict[str, Any]] = []
        self.dominant_thought: Optional[Dict[str, Any]] = None
        self.thought_history: List[Dict[str, Any]] = []
        self.action_habituation: Dict[str, int] = {}
        self.drive_sensitivities: Dict[str, float] = {}
        self.origin_id: str = origin_id or "AGRARIAN_CROFTER"
        self.ethical_framework: str = ethical_framework or "UTILITARIAN_PRAGMATIST"
        self.leisure_quirk: Optional[str] = leisure_quirk
        self.life_goal_stage: int = max(1, int(life_goal_stage))
        self.mentor_id: Optional[str] = mentor_id
        self.apprentice_ids: List[str] = list(apprentice_ids or [])
        self.phenotype_id: str = phenotype_id or "STOCKY_BRAWNY"
        self.attire_style_id: str = attire_style_id or "COARSE_PAUPER_RAGS"
        self.attire_cleanliness: float = max(0.0, min(100.0, float(attire_cleanliness)))
        self.work_stains: List[str] = list(work_stains or [])
        self.somatic_expression_id: str = somatic_expression_id or "PRISTINE_SERENE"
        self.olfactory_scent_id: str = olfactory_scent_id or "scent_damp_soil" 

    def has_capability(self, capability: str) -> bool:
        """
        Declarative capability query resolving capability tags from the NPC's occupation specification,
        explicit character profile capabilities, or dynamic vocational mappings.
        """
        if not capability:
            return False
        cap_u = capability.upper()

        # 1. Direct capabilities list on NPC if present
        if hasattr(self, "capabilities") and self.capabilities:
            if any(cap_u == str(c).upper() for c in self.capabilities):
                return True

        # 2. Vocational capabilities from OccupationRegistry
        from src.entities.occupations import OccupationRegistry
        spec = OccupationRegistry.get_instance().get_occupation_spec(self.occupation)
        voc_caps = spec.get("capabilities", [])
        if any(cap_u == str(c).upper() for c in voc_caps):
            return True

        # 3. Dynamic capability mappings for standard occupations
        occ_l = (self.occupation or "").lower()
        cap_map = {
            "BAKING": ("baker", "bakery", "cook", "pastry"),
            "MILLING": ("miller", "mill", "granary"),
            "AGRICULTURE": ("farmer", "peasant", "yeoman", "crofter"),
            "SECURITY": ("guard", "watchman", "deputy", "constable", "soldier"),
            "PATROL": ("guard", "watchman", "deputy", "constable", "patrol"),
            "PASTORAL": ("priest", "monk", "curate", "clergy", "friar", "pastor"),
            "HOSPITALITY": ("innkeeper", "barkeep", "barkeep", "tavern", "pub"),
            "SMITHING": ("smith", "blacksmith", "forgeman", "armorer"),
            "CARPENTRY": ("carpenter", "woodcutter", "joiner", "wheelwright"),
            "HEALING": ("healer", "apothecary", "herbalist", "physician"),
            "OUTLAW": ("scavenger", "smuggler", "outlaw", "thief", "bandit", "rogue"),
            "CIVIC": ("mayor", "clerk", "notary", "magistrate", "judge", "official")
        }
        matching_keywords = cap_map.get(cap_u, (cap_u.lower(),))
        return any(k in occ_l for k in matching_keywords)

    def get_occupation_spec(self) -> Dict[str, Any]:
        """Resolves declarative occupation specification from OccupationRegistry."""
        from src.entities.occupations import OccupationRegistry
        return OccupationRegistry.get_instance().get_occupation_spec(self.occupation)

    @property
    def economic_role(self) -> str:
        """Returns the standardized economic role tag (e.g. PRIMARY_PRODUCER, RETAIL_VENDOR, CIVIC_SERVICE)."""
        return str(self.get_occupation_spec().get("economic_role", "UNSKILLED_LABOR")).upper()

    @property
    def skill_tier(self) -> str:
        """Returns the standardized skill tier tag (e.g. UNSKILLED_ENTRY, JOURNEYMAN, MASTER_SPECIALIST)."""
        return str(self.get_occupation_spec().get("skill_tier", "UNSKILLED_ENTRY")).upper()

    @property
    def is_civic_role(self) -> bool:
        """Returns True if the occupation is classified as a civic service role."""
        return bool(self.get_occupation_spec().get("is_civic", False)) or self.economic_role == "CIVIC_SERVICE"

    @property
    def is_alive(self) -> bool:
        return self.current_state != "DECEASED"

    @property
    def wealth(self) -> float:
        return self._wealth

    @wealth.setter
    def wealth(self, val: float) -> None:
        delta = round(float(val), 2) - self._wealth
        if delta > 0.0:
            self._unassessed_earnings_gold = round(self._unassessed_earnings_gold + delta, 2)
        self._wealth = max(0.0, round(float(val), 2))

    def record_action_execution(self, action_name: str) -> None:
        """Tracks consecutive action repetitions for dynamic habituation decay."""
        if not hasattr(self, "action_habituation") or not isinstance(self.action_habituation, dict):
            self.action_habituation = {}

        act_key = (action_name or "IDLE").lower()
        self.action_habituation[act_key] = self.action_habituation.get(act_key, 0) + 1

        # Decay habituation for all other actions when a different action is taken
        for k in list(self.action_habituation.keys()):
            if k != act_key:
                self.action_habituation[k] = max(0, self.action_habituation[k] - 1)

    def get_drive_sensitivity(self, drive_name: str) -> float:
        """Resolves individualized drive sensitivity multiplier based on unique character traits & temperament."""
        if hasattr(self, "drive_sensitivities") and isinstance(self.drive_sensitivities, dict) and drive_name in self.drive_sensitivities:
            return float(self.drive_sensitivities[drive_name])

        p = getattr(self, "personality", {}) or {}
        d_key = (drive_name or "").lower()

        if d_key == "satisfy_hunger":
            const = float(getattr(self, "physical_attributes", {}).get("constitution", 50.0))
            return round(max(0.70, min(1.30, 0.85 + (const / 100.0) * 0.30)), 2)
        elif d_key == "rest":
            cons = float(p.get("conscientiousness", 0.5))
            return round(max(0.70, min(1.30, 1.25 - (cons * 0.50))), 2)
        elif d_key == "work_production":
            amb = float(getattr(self, "mental_attributes", {}).get("ambition", 50.0)) / 100.0
            cons = float(p.get("conscientiousness", 0.5))
            return round(max(0.70, min(1.40, 0.70 + (cons * 0.40) + (amb * 0.30))), 2)
        elif d_key in ("socialize", "communal_dining"):
            ext = float(p.get("extraversion", 0.5))
            return round(max(0.70, min(1.40, 0.70 + (ext * 0.60))), 2)

        return 1.0

    def calculate_hunger_decay(self, current_action: Optional[str] = None, current_tick: int = 0) -> float:
        """Dynamic S-Curve Metabolic Hunger Decay Scaling on Physical & Mental Exertion (Declarative)."""
        from src.configuration.settings import SettingsRegistry
        phys_cfg = SettingsRegistry.get_instance().get("physiology")
        meta_cfg = phys_cfg.get("metabolic_decay", {})



        act = (current_action or getattr(self, "current_action", "IDLE") or "").upper()
        action_mults = meta_cfg.get("action_exertion_multipliers", {})
        p_exertion = float(action_mults.get(act, action_mults.get("DEFAULT", 0.85)))

        stress = float(self.get_feeling("stress"))
        m_exertion = 0.5 + (stress / 100.0) * 0.7

        work_rate = float(self.physical_attributes.get("work_rate", 55.0)) / 55.0
        constitution = float(self.physical_attributes.get("constitution", 50.0))
        const_factor = max(0.80, 1.25 - (constitution / 100.0) * 0.45)

        p_weight = float(meta_cfg.get("physical_exertion_weight", 0.70))
        m_weight = float(meta_cfg.get("mental_exertion_weight", 0.30))
        composite_exertion = (p_weight * p_exertion * work_rate * const_factor) + (m_weight * m_exertion)
        base_rate = float(meta_cfg.get("base_rate", 0.055))
        exp = float(meta_cfg.get("composite_exertion_exponent", 1.15))
        min_clamp = float(meta_cfg.get("min_rate_clamp", 0.018))
        max_clamp = float(meta_cfg.get("max_rate_clamp", 0.180))

        scaled_rate = base_rate * (composite_exertion ** exp)

        # Continuous Somatic Thermal Thermogenesis Scaling (Declarative)
        temp_val = getattr(self, "_current_room_temperature", None)
        if temp_val is not None and temp_val < 18.0:
            clim_cfg = SettingsRegistry.get_instance().get("weather_and_climate").get("climate_system", {})
            somatic_cfg = clim_cfg.get("somatic_comfort", {})
            exp_cold = float(somatic_cfg.get("cold_metabolic_scaling_exponent", 1.8))
            max_cold_boost = float(somatic_cfg.get("cold_max_metabolic_boost", 0.65))
            deficit = max(0.0, 18.0 - temp_val) / 18.0
            cold_mult = 1.0 + min(max_cold_boost, (deficit ** exp_cold) * max_cold_boost)
            scaled_rate *= cold_mult

        return round(max(min_clamp, min(max_clamp, scaled_rate)), 4)

    def apply_continuous_decay(self, delta_ticks: int = 1, current_tick: int = 0) -> None:
        """Continuous analytical decay of physiological needs and emotional feelings over delta_ticks."""
        if delta_ticks <= 0:
            return
        from src.configuration.settings import SettingsRegistry
        phys_cfg = SettingsRegistry.get_instance().get("physiology")
        defaults = phys_cfg.get("need_decay_defaults", {})

        h_rate = self.calculate_hunger_decay(self.current_action, current_tick)
        self.needs["hunger"] = min(100.0, max(0.0, self.needs.get("hunger", 0.0) + (h_rate * delta_ticks)))
        e_rate = self.decay_rates.get("energy", defaults.get("energy", -0.07))
        self.needs["energy"] = min(100.0, max(0.0, self.needs.get("energy", 0.0) + (e_rate * delta_ticks)))
        s_rate = self.decay_rates.get("social", defaults.get("social", -0.05))
        self.needs["social"] = min(100.0, max(0.0, self.needs.get("social", 0.0) + (s_rate * delta_ticks)))

        # Continuous feelings relaxation towards equilibrium
        feelings_cfg = phys_cfg.get("feelings_homeostasis", {})
        neg_decay = float(feelings_cfg.get("negative_feelings_decay", 0.003))
        target_c = float(feelings_cfg.get("contentment_equilibrium", 50.0))
        drift_up = float(feelings_cfg.get("contentment_drift_up", 0.002))
        drift_down = float(feelings_cfg.get("contentment_drift_down", 0.003))

        for f_name in ("grief", "jealousy", "guilt", "resentment", "stress"):
            val = self.feelings.get(f_name, 0.0)
            if val > 0.0:
                self.feelings[f_name] = max(0.0, round(val - (neg_decay * delta_ticks), 3))

        curr_c = self.feelings.get("contentment", target_c)
        if curr_c > target_c:
            self.feelings["contentment"] = max(target_c, round(curr_c - (drift_down * delta_ticks), 3))
        elif curr_c < target_c:
            self.feelings["contentment"] = min(target_c, round(curr_c + (drift_up * delta_ticks), 3))

        # Continuous coupling: Depleted social need generates loneliness; satisfied social relaxes it
        social_need = self.needs.get("social", 50.0)
        if social_need < 25.0:
            soc_deficit = (25.0 - social_need) / 25.0
            self.feelings["loneliness"] = min(100.0, round(self.feelings.get("loneliness", 0.0) + (0.008 * soc_deficit * delta_ticks), 3))
        else:
            self.feelings["loneliness"] = max(0.0, round(self.feelings.get("loneliness", 0.0) - (neg_decay * delta_ticks), 3))

        # Continuous Logistic Poverty Friction Curve
        # Smoothly scales stress friction down as wealth increases relative to baseline cost-of-living (8.0g)
        import math
        exponent = max(-700.0, min(700.0, 0.25 * (self.wealth - 8.0)))
        poverty_friction = 0.010 / (1.0 + math.exp(exponent))
        if poverty_friction > 0.0001:
            self.feelings["stress"] = min(100.0, round(self.feelings.get("stress", 0.0) + (poverty_friction * delta_ticks), 3))
            self.feelings["contentment"] = max(5.0, round(self.feelings.get("contentment", 50.0) - (1.2 * poverty_friction * delta_ticks), 3))

        if self.needs.get("hunger", 0.0) > 40.0:
            h_strain = (self.needs["hunger"] - 40.0) / 60.0
            self.feelings["stress"] = min(100.0, round(self.feelings.get("stress", 0.0) + (0.006 * h_strain * delta_ticks), 3))
            self.feelings["contentment"] = max(5.0, round(self.feelings.get("contentment", 50.0) - (0.010 * h_strain * delta_ticks), 3))

        if self.needs.get("energy", 100.0) < 25.0:
            e_strain = max(0.0, (25.0 - self.needs["energy"]) / 25.0)
            self.feelings["stress"] = min(100.0, round(self.feelings.get("stress", 0.0) + (0.008 * e_strain * delta_ticks), 3))
            self.feelings["contentment"] = max(5.0, round(self.feelings.get("contentment", 50.0) - (0.010 * e_strain * delta_ticks), 3))

        if self.feelings.get("loneliness", 0.0) > 30.0:
            l_strain = (self.feelings["loneliness"] - 30.0) / 70.0
            self.feelings["contentment"] = max(5.0, round(self.feelings.get("contentment", 50.0) - (0.008 * l_strain * delta_ticks), 3))

        # Somatic thermal stress & hypothermia
        temp_val = getattr(self, "_current_room_temperature", None)
        if temp_val is not None:
            clim_cfg = SettingsRegistry.get_instance().get("weather_and_climate").get("climate_system", {})
            somatic_cfg = clim_cfg.get("somatic_comfort", {})
            shiver_t = float(somatic_cfg.get("shivering_threshold_celsius", 12.0))
            freeze_rate = float(somatic_cfg.get("freezing_stress_penalty_rate", 0.025))
            if temp_val < shiver_t:
                deficit = (shiver_t - temp_val) / max(1.0, shiver_t)
                stress_gain = freeze_rate * (1.0 + deficit) * delta_ticks
                self.feelings["stress"] = min(100.0, round(self.feelings.get("stress", 0.0) + stress_gain, 3))
                self.feelings["contentment"] = max(5.0, round(self.feelings.get("contentment", 50.0) - (stress_gain * 1.5), 3))

        # Outdoor shelter exposure penalty on sleep & rest
        r_loc = (self.location_id or "").lower()
        is_outdoor = any(k in r_loc for k in ("square", "plaza", "quay", "street", "road", "field", "garden", "market"))
        if is_outdoor and getattr(self, "current_action", "") in ("SLEEP_REST", "COLLAPSE_FATIGUE"):
            self.feelings["stress"] = min(100.0, round(self.feelings.get("stress", 0.0) + (0.012 * delta_ticks), 3))
            self.feelings["contentment"] = max(5.0, round(self.feelings.get("contentment", 50.0) - (0.015 * delta_ticks), 3))

        # Criminal probation tag expiration
        if current_tick >= getattr(self, "criminal_probation_until_tick", 0) and hasattr(self, "has_tag") and self.has_tag("TAG_CONVICTED_CRIMINAL"):
            self.remove_status_tag("TAG_CONVICTED_CRIMINAL")

        self.unmet_intimacy_tension = min(100.0, round(getattr(self, "unmet_intimacy_tension", 10.0) + (0.0015 * delta_ticks), 3))
        self.age_ticks = getattr(self, "age_ticks", 0) + delta_ticks
        if self.age_ticks > 86400:
            cur_wr = float(self.physical_attributes.get("work_rate", 55.0))
            if cur_wr > 25.0:
                self.physical_attributes["work_rate"] = round(max(25.0, cur_wr - (0.0002 * delta_ticks)), 3)

        # Acute Stress Crisis Recovery (Prevents breakdown spam & forces sanctuary/rest recovery)
        if self.feelings.get("stress", 0.0) >= 95.0:
            cd_until = getattr(self, "_stress_breakdown_cooldown_until", 0)
            if current_tick >= cd_until:
                self._stress_breakdown_cooldown_until = current_tick + 2880  # 48-hour recovery cooldown
                self.feelings["stress"] = 60.0  # Relieve acute crisis
                self.feelings["contentment"] = max(20.0, self.feelings.get("contentment", 50.0) + 15.0)
                if hasattr(self, "affective_state") and self.affective_state:
                    self.affective_state.apply_impulse(0.20, -0.40, 0.10)
                time_iso = f"Tick {current_tick}"
                self.record_biographical_entry(current_tick, time_iso, "STRESS_CRISIS_RECOVERY", "Entered solitary sanctuary to recover from acute psychological stress strain.")

        # Dynamic Trait & Moral Drift
        self.apply_dynamic_trait_drift(delta_ticks=delta_ticks, current_tick=current_tick)


    def apply_dynamic_trait_drift(self, delta_ticks: int = 1, current_tick: int = 0) -> None:
        """
        Continuous Dynamic Trait Drift (ADR-007 Compliance).
        Allows latent personality vectors (OCEAN), moral friction parameters (honor, piety),
        and crime propensity to dynamically drift based on life experiences, using homeostatic
        baseline anchors and sigmoidal asymptotic saturation to prevent binary 0.0 / 1.0 flattening.
        """
        if delta_ticks <= 0:
            return

        if not hasattr(self, "_baseline_personality") or self._baseline_personality is None:
            self._baseline_personality = dict(self.personality)
        if not hasattr(self, "_baseline_crime_propensity") or self._baseline_crime_propensity is None:
            sp = self.social_profile if isinstance(self.social_profile, dict) else {}
            self._baseline_crime_propensity = float(sp.get("crime_propensity", 0.5))

        base_rate = 0.00003 * delta_ticks
        curr_stress = self.feelings.get("stress", 0.0)
        curr_contentment = self.feelings.get("contentment", 50.0)
        curr_wealth = self.wealth
        curr_hunger = self.needs.get("hunger", 0.0)

        # Baseline set-point anchors
        b_neuro = float(self._baseline_personality.get("neuroticism", 0.5))
        b_agree = float(self._baseline_personality.get("agreeableness", 0.5))
        b_cons = float(self._baseline_personality.get("conscientiousness", 0.5))
        b_cp = float(self._baseline_crime_propensity)

        # 1. Allostatic Strain & Adaptation (Hardship / Poverty / Hunger / High Stress)
        if curr_stress > 45.0 or curr_wealth < 8.0 or curr_hunger > 50.0:
            strain_factor = 1.0 + max(0.0, (curr_stress - 45.0) / 45.0) + (1.0 if curr_wealth < 8.0 else 0.0)
            
            t_neuro_target = min(0.95, b_neuro + 0.35)
            t_agree_target = max(0.05, b_agree - 0.30)
            t_cp_target = min(0.95, b_cp + 0.35)

            curr_neuro = float(self.personality.get("neuroticism", b_neuro))
            if curr_neuro < t_neuro_target:
                diff = t_neuro_target - curr_neuro
                self.personality["neuroticism"] = round(curr_neuro + (base_rate * strain_factor * diff * 2.0), 5)

            curr_agree = float(self.personality.get("agreeableness", b_agree))
            if curr_agree > t_agree_target:
                diff = curr_agree - t_agree_target
                self.personality["agreeableness"] = round(curr_agree - (base_rate * strain_factor * diff * 1.5), 5)

            if isinstance(self.social_profile, dict):
                curr_cp = float(self.social_profile.get("crime_propensity", b_cp))
                if curr_cp < t_cp_target:
                    diff = t_cp_target - curr_cp
                    self.social_profile["crime_propensity"] = round(curr_cp + (base_rate * strain_factor * diff * 2.0), 5)

            # Attribute Adaptation under Allostatic Load (Nature + Nurture)
            m_attrs = getattr(self, "mental_attributes", {}) or {}
            c_comp = float(m_attrs.get("composure", 50.0))
            m_attrs["composure"] = round(max(20.0, c_comp - (base_rate * strain_factor * 10.0)), 3)

            p_attrs = getattr(self, "physical_attributes", {}) or {}
            c_wr = float(p_attrs.get("work_rate", 55.0))
            p_attrs["work_rate"] = round(max(25.0, c_wr - (base_rate * strain_factor * 8.0)), 3)

        # 2. Prosperity conditions (Ease / Contentment / Wealth)
        elif curr_contentment > 70.0 and curr_wealth > 45.0 and curr_stress < 20.0:
            ease_factor = 1.0 + (curr_contentment - 70.0) / 30.0
            
            t_neuro_target = max(0.05, b_neuro - 0.30)
            t_cons_target = min(0.95, b_cons + 0.25)
            t_cp_target = max(0.05, b_cp - 0.30)

            curr_neuro = float(self.personality.get("neuroticism", b_neuro))
            if curr_neuro > t_neuro_target:
                diff = curr_neuro - t_neuro_target
                self.personality["neuroticism"] = round(curr_neuro - (base_rate * ease_factor * diff * 1.5), 5)

            curr_cons = float(self.personality.get("conscientiousness", b_cons))
            if curr_cons < t_cons_target:
                diff = t_cons_target - curr_cons
                self.personality["conscientiousness"] = round(curr_cons + (base_rate * ease_factor * diff * 1.2), 5)

            if isinstance(self.social_profile, dict):
                curr_cp = float(self.social_profile.get("crime_propensity", b_cp))
                if curr_cp > t_cp_target:
                    diff = curr_cp - t_cp_target
                    self.social_profile["crime_propensity"] = round(curr_cp - (base_rate * ease_factor * diff * 1.5), 5)

        # 3. Neutral Homeostatic Relaxation back toward character baseline
        else:
            relax_rate = base_rate * 0.5
            curr_neuro = float(self.personality.get("neuroticism", b_neuro))
            if abs(curr_neuro - b_neuro) > 0.001:
                self.personality["neuroticism"] = round(curr_neuro + (b_neuro - curr_neuro) * relax_rate, 5)

            curr_agree = float(self.personality.get("agreeableness", b_agree))
            if abs(curr_agree - b_agree) > 0.001:
                self.personality["agreeableness"] = round(curr_agree + (b_agree - curr_agree) * relax_rate, 5)

            if isinstance(self.social_profile, dict):
                curr_cp = float(self.social_profile.get("crime_propensity", b_cp))
                if abs(curr_cp - b_cp) > 0.001:
                    self.social_profile["crime_propensity"] = round(curr_cp + (b_cp - curr_cp) * relax_rate, 5)

    def apply_need_decay(self, current_tick: int = 0) -> None:
        self.apply_continuous_decay(delta_ticks=1, current_tick=current_tick)

    def _ensure_affective_state(self) -> None:
        if not hasattr(self, "affective_state") or self.affective_state is None:
            from src.entities.affective_state import AffectiveState
            p = getattr(self, "personality", {}) or {}
            self.affective_state = AffectiveState(
                npc_id=self.id,
                openness=float(p.get("openness", 0.5)),
                conscientiousness=float(p.get("conscientiousness", 0.5)),
                extraversion=float(p.get("extraversion", 0.5)),
                agreeableness=float(p.get("agreeableness", 0.5)),
                neuroticism=float(p.get("neuroticism", 0.5))
            )

    def decay_feelings(self, current_tick: int = 0) -> None:
        self._ensure_affective_state()
        self.affective_state.apply_decay(current_tick)

        # Continuous exponential decay of culinary_satiety state
        if hasattr(self, "feelings") and isinstance(self.feelings, dict) and "culinary_satiety" in self.feelings:
            sat_val = float(self.feelings["culinary_satiety"])
            if sat_val > 0.0:
                from src.configuration.settings import SettingsRegistry
                import math
                phys_cfg = SettingsRegistry.get_instance().get("physiology")
                sat_decay = float(phys_cfg.get("feelings_homeostasis", {}).get("culinary_satiety_decay", 0.00048))
                last_tick = getattr(self, "last_satiety_decay_tick", current_tick)
                dt = max(1, current_tick - last_tick)
                self.last_satiety_decay_tick = current_tick
                self.feelings["culinary_satiety"] = round(sat_val * math.exp(-sat_decay * dt), 2)

    def decay_vices_and_moral_homeostasis(self) -> None:
        from src.configuration.settings import SettingsRegistry
        phys_cfg = SettingsRegistry.get_instance().get("physiology")
        erosion_decay = float(phys_cfg.get("feelings_homeostasis", {}).get("moral_erosion_decay", 0.10))
        if self.moral_erosion > 10.0:
            self.moral_erosion = max(10.0, round(self.moral_erosion - erosion_decay, 2))

    def get_feeling(self, name: str) -> float:
        self._ensure_affective_state()
        return self.feelings.get(name, 0.0)

    def set_feeling(self, name: str, val: float) -> None:
        self._ensure_affective_state()
        new_val = max(0.0, min(100.0, float(val)))
        curr = self.get_feeling(name)
        delta = new_val - curr
        self.adjust_feeling(name, delta)

    def adjust_feeling(self, name: str, delta: float, actor: Optional[Any] = None, context: Optional[Any] = None, event_type: Optional[str] = None, **kwargs: Any) -> float:
        self._ensure_affective_state()
        
        # 1. Update scalar dict directly for 100% backward-compatibility with test expectations
        curr = self.feelings.get(name, 0.0)
        new_val = max(0.0, min(100.0, round(curr + delta, 3)))
        self.feelings[name] = new_val

        # 2. Trigger Cognitive Appraisal Engine if actor/event provided
        if actor or event_type:
            from src.society.cognitive_appraisal import CognitiveAppraisalEngine
            tick = context.clock.current_tick if context and hasattr(context, "clock") and context.clock else 0
            g_impact = 0.5 if delta > 0 else -0.5
            m_impact = 0.3 if delta > 0 else -0.3
            ev_name = event_type or f"FEELING_ADJUSTMENT_{name.upper()}"
            CognitiveAppraisalEngine.get_instance().appraise_event(
                agent=self,
                event_type=ev_name,
                actor=actor,
                goal_impact=g_impact,
                moral_impact=m_impact,
                context=context,
                tick=tick
            )
        else:
            # 3. Map to continuous 3D PAD Vector Impulse
            pad_mapping = {
                "stress": (-delta * 0.015, delta * 0.015, -delta * 0.010),
                "contentment": (delta * 0.020, 0.0, delta * 0.010),
                "drive_p": (delta * 0.015, delta * 0.020, 0.0),
                "tenderness": (delta * 0.020, 0.0, delta * 0.005),
                "loneliness": (-delta * 0.015, 0.0, -delta * 0.015),
                "jealousy": (-delta * 0.015, delta * 0.015, -delta * 0.015),
                "guilt": (-delta * 0.015, 0.0, -delta * 0.020),
                "grief": (-delta * 0.025, -delta * 0.015, 0.0),
                "pride": (delta * 0.015, 0.0, delta * 0.025),
                "resentment": (-delta * 0.020, delta * 0.010, delta * 0.010),
                "suspicion": (-delta * 0.010, delta * 0.015, -delta * 0.010),
                "indignation": (-delta * 0.015, delta * 0.020, delta * 0.015),
                "titillation": (delta * 0.015, delta * 0.020, 0.0)
            }
            impulse = pad_mapping.get(name, (0.0, 0.0, 0.0))
            self.affective_state.apply_impulse(impulse[0], impulse[1], impulse[2])

        return new_val

    def adjust_moral_erosion(self, delta: float) -> float:
        self.moral_erosion = max(0.0, min(100.0, self.moral_erosion + delta))
        return self.moral_erosion

    def get_skill(self, skill_name: str) -> float:
        return self.skills.get(skill_name, 15.0)

    def improve_skill(self, skill_name: str, delta: float = 0.5) -> float:
        new_s = min(100.0, self.get_skill(skill_name) + delta)
        self.skills[skill_name] = round(new_s, 2)
        return new_s

    def record_stat(self, stat_name: str, delta: Any = 1) -> None:
        curr = self.career_statistics.get(stat_name, 0)
        if isinstance(curr, (int, float)) and isinstance(delta, (int, float)):
            self.career_statistics[stat_name] = round(curr + delta, 2)
        else:
            self.career_statistics[stat_name] = delta

    def record_biographical_entry(self, tick: int, time_iso: str, category: str, description: str, metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entry = {
            "tick": tick,
            "time_iso": time_iso,
            "category": category,
            "description": description,
            "dominant_mood": self.get_dominant_mood(),
            "wealth": self.wealth,
            "location_id": self.location_id,
            "metadata": metadata or {}
        }
        self.biographical_log.append(entry)
        if len(self.biographical_log) > 50:
            self.biographical_log = self.biographical_log[-50:]
        return entry

    def get_thermal_comfort(self) -> Dict[str, Any]:
        room_t = getattr(self, "_current_room_temperature", 18.0)
        return {
            "room_temperature": round(room_t, 2),
            "is_comfortable": 17.0 <= room_t <= 24.0,
            "is_cold": room_t < 17.0,
            "is_shivering": room_t < 12.0,
            "is_freezing": room_t < 0.0
        }

    def get_thinking_profile(self) -> Dict[str, Any]:
        from src.ai.attentional_mindspace import AttentionalMindspaceEngine
        return AttentionalMindspaceEngine.get_instance().resolve_thinking_profile(self).to_dict()

    def get_dominant_thought(self) -> Optional[Dict[str, Any]]:
        return self.dominant_thought

    def get_dominant_mood(self) -> str:
        self._ensure_affective_state()
        return self.affective_state.get_emergent_label()

    def to_dict(self) -> Dict[str, Any]:
        d = super().to_dict()
        d.update({
            "occupation": self.occupation,
            "gender": self.gender,
            "age_ticks": self.age_ticks,
            "economic_role": self.economic_role,
            "skill_tier": self.skill_tier,
            "home_location_id": self.home_location_id,
            "work_location_id": self.work_location_id,
            "needs": self.needs,
            "decay_rates": self.decay_rates,
            "wealth": self.wealth,
            "personality": self.personality,
            "feelings": self.feelings,
            "moral_erosion": self.moral_erosion,
            "skills": self.skills,
            "capabilities": getattr(self, "capabilities", []),
            "social_profile": self.social_profile,
            "physical_attributes": self.physical_attributes,
            "mental_attributes": self.mental_attributes,
            "ancillary_drives": self.ancillary_drives,
            "career_statistics": self.career_statistics,
            "inventory": [i.to_dict() for i in self.inventory],
            "current_state": self.current_state,
            "current_action": self.current_action,
            "cognition": self.cognition,
            "active_thoughts": self.active_thoughts,
            "dominant_thought": self.dominant_thought,
            "origin_id": self.origin_id,
            "ethical_framework": self.ethical_framework,
            "phenotype_id": self.phenotype_id,
            "attire_style_id": self.attire_style_id,
            "attire_cleanliness": self.attire_cleanliness,
            "somatic_expression_id": self.somatic_expression_id,
            "olfactory_scent_id": self.olfactory_scent_id,
        })
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NPC":
        inv = [ItemInstance.from_dict(i) for i in data.get("inventory", [])]
        npc = cls(
            npc_id=data.get("id", data.get("npc_id", "npc")),
            name=data.get("name", "Citizen"),
            location_id=data.get("location_id"),
            occupation=data.get("occupation", "Commoner"),
            home_location_id=data.get("home_location_id"),
            work_location_id=data.get("work_location_id"),
            needs=data.get("needs"),
            decay_rates=data.get("decay_rates"),
            attributes=data.get("attributes"),
            personality=data.get("personality"),
            inventory=inv,
            wealth=float(data.get("wealth", 50.0)),
            faction_id=data.get("faction_id"),
            civic_role=data.get("civic_role"),
            social_profile=data.get("social_profile"),
            feelings=data.get("feelings"),
            moral_erosion=float(data.get("moral_erosion", 10.0)),
            skills=data.get("skills"),
            physical_attributes=data.get("physical_attributes"),
            mental_attributes=data.get("mental_attributes"),
            career_statistics=data.get("career_statistics"),
            ancillary_drives=data.get("ancillary_drives"),
            cognition=data.get("cognition"),
            origin_id=data.get("origin_id", "AGRARIAN_CROFTER"),
            ethical_framework=data.get("ethical_framework", "UTILITARIAN_PRAGMATIST"),
            leisure_quirk=data.get("leisure_quirk"),
            life_goal_stage=int(data.get("life_goal_stage", 1)),
            mentor_id=data.get("mentor_id"),
            apprentice_ids=data.get("apprentice_ids"),
            phenotype_id=data.get("phenotype_id", "STOCKY_BRAWNY"),
            attire_style_id=data.get("attire_style_id", "COARSE_PAUPER_RAGS"),
            attire_cleanliness=float(data.get("attire_cleanliness", 60.0)),
            work_stains=data.get("work_stains"),
            somatic_expression_id=data.get("somatic_expression_id", "PRISTINE_SERENE"),
            olfactory_scent_id=data.get("olfactory_scent_id", "scent_damp_soil"),
            gender=data.get("gender", "MALE"),
            age_ticks=data.get("age_ticks", 360000),
            capabilities=data.get("capabilities", []),
        )
        npc.current_state = data.get("current_state", "IDLE")
        npc.current_action = data.get("current_action", "IDLE")
        return npc