from src.society.somatic_memory import SomaticMemoryEngine

import math
from typing import Any, Dict, List, Optional, Tuple
from src.configuration.settings import SettingsRegistry

class UtilityEvaluator:
    @staticmethod
    def get_config() -> Dict[str, Any]:
        return SettingsRegistry.get_instance().get("drives")

    @staticmethod
    def smooth_sigmoid(x: float, midpoint: float = 0.0, k: float = 1.0) -> float:

        try:
            return 1.0 / (1.0 + math.exp(-k * (x - midpoint)))
        except OverflowError:
            return 1.0 if x > midpoint else 0.0

    @staticmethod
    def evaluate_drives(
        needs: Dict[str, float],
        personality: Dict[str, float],
        env_modifiers: Optional[Dict[str, float]] = None,
        **kwargs: Any
    ) -> Dict[str, float]:

        env_mods = env_modifiers or {}
        utilities: Dict[str, float] = {}
        feelings = kwargs.get("feelings") or {}

        drives_cfg = SettingsRegistry.get_instance().get("drives")
        d_specs = drives_cfg.get("drives", {})

        hunger = max(0.0, min(100.0, float(needs.get("hunger", 0.0))))
        energy = max(0.0, min(100.0, float(needs.get("energy", 100.0))))
        fatigue = max(0.0, 100.0 - energy)

        h_spec = d_specs.get("satisfy_hunger", {})
        h_lin = float(h_spec.get("linear_weight", 0.40))
        h_div = float(h_spec.get("scale_divisor", 28.0))
        h_pow = float(h_spec.get("power_exponent", 2.2))
        h_mult = float(h_spec.get("power_multiplier", 9.0))
        utilities["satisfy_hunger"] = max(0.0, (
            (hunger * h_lin) +
            ((hunger / h_div) ** h_pow) * h_mult +
            env_mods.get("satisfy_hunger", 0.0)
        ))

        r_spec = d_specs.get("rest", {})
        r_lin = float(r_spec.get("linear_weight", 0.25))
        r_div = float(r_spec.get("scale_divisor", 22.0))
        r_pow = float(r_spec.get("power_exponent", 2.3))
        r_mult = float(r_spec.get("power_multiplier", 6.0))
        utilities["rest"] = max(0.0, (
            (fatigue * r_lin) +
            ((fatigue / r_div) ** r_pow) * r_mult +
            env_mods.get("rest", 0.0)
        ))

        w_spec = d_specs.get("work_production", {})
        cons_w = float(w_spec.get("conscientiousness_weight", 26.0))
        amb_w = float(w_spec.get("ambition_weight", 16.0))
        base_pot = float(w_spec.get("base_potential", 12.0))
        min_stamina = float(w_spec.get("min_stamina_factor", 0.15))

        cons = max(0.0, min(1.0, float(personality.get("conscientiousness", 0.5))))
        amb = max(0.0, min(1.0, float(kwargs.get("ambition", 0.5))))
        stamina_factor = max(min_stamina, energy / 100.0)
        utilities["work_production"] = max(0.0, (
            ((cons * cons_w) + (amb * amb_w) + base_pot) * stamina_factor +
            env_mods.get("work_production", 0.0)
        ))

        s_spec = d_specs.get("socialize", {})
        ext_w = float(s_spec.get("extraversion_weight", 22.0))
        soc_def_w = float(s_spec.get("social_deficit_weight", 0.35))
        min_soc_stamina = float(s_spec.get("min_social_stamina", 0.15))

        ext = max(0.0, min(1.0, float(personality.get("extraversion", 0.5))))
        social_deficit = max(0.0, 100.0 - float(needs.get("social", 50.0)))
        social_stamina = max(min_soc_stamina, (energy - 15.0) / 85.0)
        utilities["socialize"] = max(0.0, (
            ((ext * ext_w) + (social_deficit * soc_def_w)) * social_stamina +
            env_mods.get("socialize", 0.0)
        ))

        cd_spec = d_specs.get("communal_dining", {})
        cd_base = float(cd_spec.get("base_potential", 14.0))
        cd_soc_w = float(cd_spec.get("social_deficit_weight", 0.20))
        cd_h_w = float(cd_spec.get("hunger_weight", 0.20))
        utilities["communal_dining"] = max(0.0, (
            ((cd_base + social_deficit * cd_soc_w) + (hunger * cd_h_w)) * social_stamina +
            env_mods.get("communal_dining", 0.0)
        ))

        p_spec = d_specs.get("piety_seeking", {})
        if p_spec:
            piety_val = float(kwargs.get("piety", 0.5))
            guilt_val = float(kwargs.get("guilt", 0.0))
            utilities["piety_seeking"] = max(0.0, (
                (piety_val * float(p_spec.get("piety_weight", 28.0))) +
                (guilt_val * float(p_spec.get("guilt_weight", 0.3))) +
                float(p_spec.get("base_potential", 8.0)) +
                env_mods.get("piety_seeking", 0.0)
            ))

        aa_spec = d_specs.get("artisan_ambition", {})
        if aa_spec:
            openness = max(0.0, min(1.0, float(personality.get("openness", 0.5))))
            craft_skill = float(kwargs.get("primary_skill_level", 25.0))
            utilities["artisan_ambition"] = max(0.0, (
                (openness * float(aa_spec.get("openness_weight", 24.0))) +
                (craft_skill * float(aa_spec.get("craft_mastery_weight", 0.4))) +
                float(aa_spec.get("base_potential", 10.0)) +
                env_mods.get("artisan_ambition", 0.0)
            ))

        vs_spec = d_specs.get("vice_satisfaction", {})
        if vs_spec:
            crime_p = float(kwargs.get("crime_propensity", 0.0))
            curr_s = max(0.0, min(100.0, float(feelings.get("stress", 0.0))))
            utilities["vice_satisfaction"] = max(0.0, (
                (crime_p * float(vs_spec.get("crime_propensity_weight", 30.0))) +
                (curr_s * float(vs_spec.get("stress_weight", 0.35))) +
                float(vs_spec.get("base_potential", 6.0)) +
                env_mods.get("vice_satisfaction", 0.0)
            ))

        pa_spec = d_specs.get("political_alignment", {})
        if pa_spec:
            utilities["political_alignment"] = max(0.0, (
                (ext * float(pa_spec.get("extraversion_weight", 20.0))) +
                (cons * float(pa_spec.get("conscientiousness_weight", 18.0))) +
                float(pa_spec.get("base_potential", 8.0)) +
                env_mods.get("political_alignment", 0.0)
            ))

        inv_spec = d_specs.get("investigate_suspicion", {})
        if inv_spec:
            susp_val = max(0.0, min(100.0, float(feelings.get("suspicion", 0.0)))) / 100.0
            vig_val = max(0.0, min(100.0, float(feelings.get("vigilance", 0.0)))) / 100.0
            utilities["investigate_suspicion"] = max(0.0, (
                (susp_val * float(inv_spec.get("suspicion_weight", 35.0))) +
                (vig_val * float(inv_spec.get("vigilance_weight", 25.0))) +
                float(inv_spec.get("base_potential", 5.0)) +
                env_mods.get("investigate_suspicion", 0.0)
            ))

        attractors_cfg = SettingsRegistry.get_instance().get("attractors")
        att_specs = attractors_cfg.get("attractors", {}) if attractors_cfg else {}
        curr_room_arch = str(kwargs.get("current_room_archetype", "")).upper()
        if curr_room_arch and att_specs:
            for a_key, a_data in att_specs.items():
                target_archs = [str(x).upper() for x in a_data.get("target_archetypes", [])]
                if any(t_arch in curr_room_arch or curr_room_arch in t_arch for t_arch in target_archs):
                    boost = float(a_data.get("utility_boost", 15.0))
                    matching_d = a_data.get("matching_drives", [])
                    for m_drive in matching_d:
                        if m_drive in utilities:
                            utilities[m_drive] += boost

        feelings = kwargs.get("feelings") or {}
        curr_stress = max(0.0, min(100.0, float(feelings.get("stress", 0.0))))

        if hunger > 60.0:
            h_surge = 15.0 * math.exp(3.0 * ((hunger - 60.0) / 40.0))
            utilities["satisfy_hunger"] = utilities.get("satisfy_hunger", 0.0) + h_surge

        if fatigue > 60.0:
            f_surge = 15.0 * math.exp(3.0 * ((fatigue - 60.0) / 40.0))
            utilities["rest"] = utilities.get("rest", 0.0) + f_surge

        if curr_stress > 35.0:
            stress_surge = 12.0 * math.exp(2.5 * ((curr_stress - 35.0) / 65.0))
            utilities["communal_dining"] = utilities.get("communal_dining", 0.0) + (stress_surge * 0.6)
            utilities["socialize"] = utilities.get("socialize", 0.0) + (stress_surge * 0.6)
            utilities["rest"] = utilities.get("rest", 0.0) + (stress_surge * 0.8)

        r_temp = kwargs.get("room_temperature")
        if r_temp is not None and r_temp < 16.0:
            cold_pull = max(0.0, (18.0 - float(r_temp)) * 1.5)
            utilities["communal_dining"] = utilities.get("communal_dining", 0.0) + cold_pull
            utilities["rest"] = utilities.get("rest", 0.0) + (cold_pull * 0.5)

        lg_mods = kwargs.get("life_goal_modifiers", {})
        if lg_mods:
            for d_name, mult in lg_mods.items():
                if d_name in utilities:
                    utilities[d_name] = max(0.0, utilities[d_name] * float(mult))

        active_drive = kwargs.get("active_drive") or env_mods.get("active_drive_id")
        if active_drive and active_drive in utilities:
            inertia_bonus = float(drives_cfg.get("active_goal_inertia_bonus", 12.0))
            is_emergency = (hunger > 80.0 or energy < 20.0 or (r_temp is not None and float(r_temp) < 5.0))
            is_matching_emergency_drive = (
                (hunger > 80.0 and active_drive == "satisfy_hunger") or
                (energy < 20.0 and active_drive == "rest") or
                (r_temp is not None and float(r_temp) < 5.0 and active_drive in ("rest", "communal_dining"))
            )
            if not is_emergency or is_matching_emergency_drive:
                utilities[active_drive] += inertia_bonus
            else:
                utilities[active_drive] += inertia_bonus * 0.20

        att_biases = kwargs.get("attentional_biases", {})
        if att_biases:
            for d_name, bias_val in att_biases.items():
                if d_name in utilities:
                    utilities[d_name] = max(0.0, utilities[d_name] + float(bias_val))

        aff_state = kwargs.get("affective_state")
        npc = kwargs.get("npc")
        if not aff_state and npc and hasattr(npc, "affective_state"):
            aff_state = npc.affective_state

        if aff_state:
            p_mood, a_mood, d_mood = aff_state.pleasure, aff_state.arousal, aff_state.dominance

            if p_mood < 0.0:
                utilities["rest"] = utilities.get("rest", 0.0) + (abs(p_mood) * 12.0)
                utilities["socialize"] = utilities.get("socialize", 0.0) + (abs(p_mood) * 10.0)
            elif p_mood > 0.0 and d_mood > 0.0:
                utilities["work_production"] = utilities.get("work_production", 0.0) + ((p_mood + d_mood) * 10.0)

        if npc and kwargs.get("target_entity_id"):
            som_bias = SomaticMemoryEngine.get_instance().calculate_somatic_utility_bias(npc, kwargs["target_entity_id"])
            if som_bias != 0.0:
                for drive_k in utilities:
                    utilities[drive_k] = max(0.0, utilities[drive_k] + som_bias)

        if npc and hasattr(npc, "action_habituation") and npc.action_habituation:
            cog_cfg = SettingsRegistry.get_instance().get("cognitive_architecture") or {}
            hab_cfg = cog_cfg.get("cognitive_architecture", {}).get("habituation_and_variety", {})
            pen_per_rep = float(hab_cfg.get("habituation_penalty_per_repetition", 0.15))
            max_pen = float(hab_cfg.get("max_habituation_penalty", 0.60))

            for d_name in utilities:
                rep_count = npc.action_habituation.get(d_name.lower(), 0)
                if rep_count > 1:
                    penalty = min(max_pen, (rep_count - 1) * pen_per_rep)
                    utilities[d_name] = max(0.0, utilities[d_name] * (1.0 - penalty))

        if npc and hasattr(npc, "get_drive_sensitivity"):
            for d_name in list(utilities.keys()):
                sens_mult = npc.get_drive_sensitivity(d_name)
                utilities[d_name] = max(0.0, utilities[d_name] * sens_mult)

        for k in list(utilities.keys()):
            utilities[k] = max(0.0, round(utilities[k], 3))

        return utilities

    @staticmethod
    def get_dynamic_temperature(needs: Optional[Dict[str, float]] = None, feelings: Optional[Dict[str, float]] = None, base_temperature: Optional[float] = None) -> float:

        if not needs:
            return base_temperature
        import math
        hunger = float(needs.get("hunger", 0.0)) / 100.0
        fatigue = (100.0 - float(needs.get("energy", 100.0))) / 100.0
        stress = float((feelings or {}).get("stress", 0.0)) / 100.0
        urgency = max(hunger, fatigue, stress)

        eff_temp = max(0.20, min(2.0, base_temperature * math.exp(-2.5 * max(0.0, urgency - 0.40))))
        return round(eff_temp, 3)

    @staticmethod
    def calculate_softmax_probabilities(utilities: Dict[str, float], temperature: Optional[float] = None) -> Dict[str, float]:
        if temperature is None:
            drives_cfg = SettingsRegistry.get_instance().get("drives")
            temperature = float(drives_cfg.get("decision_temperature", 12.0))
        temp = max(0.5, temperature)
        max_u = max(utilities.values()) if utilities else 0.0
        exp_vals = {k: math.exp((u - max_u) / temp) for k, u in utilities.items()}
        total_exp = sum(exp_vals.values())
        return {k: v / total_exp for k, v in exp_vals.items()} if total_exp > 0 else {}

    @staticmethod
    def sample_choice_multinomial_logit(utilities: Dict[str, float], rng: Any, temperature: Optional[float] = None) -> Tuple[str, float, Dict[str, float]]:
        if temperature is None:
            temperature = 2.0
        probs = UtilityEvaluator.calculate_softmax_probabilities(utilities, temperature)
        if not probs:
            return ("rest", 1.0, {})

        roll = rng.random()
        cumulative = 0.0
        chosen = list(probs.keys())[0]
        for k, p in probs.items():
            cumulative += p
            if roll <= cumulative:
                chosen = k
                break
        return (chosen, probs.get(chosen, 0.0), probs)
