"""Directional Opinions, Stance Evaluations, and Bilateral Social Volition."""
from typing import Optional, Any, Dict, List, Tuple

class OpinionAdjacencyMap(dict):
    """
    Adjacency-mapped relational opinion store:
    - Provides O(1) direct access by composite key (e.g. `opinions["npc_a_npc_b"]`).
    - Maintains structured adjacency map `adj[from_id][to_id] = val` for O(1) outbound opinion retrieval.
    - Full backward compatibility with standard dictionary operations (keys, values, items, len, clear).
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.adj: Dict[str, Dict[str, float]] = {}

    def __setitem__(self, key: str, value: float) -> None:
        super().__setitem__(key, float(value))
        from_id, to_id = self._parse_key(key)
        if from_id and to_id:
            self.adj.setdefault(from_id, {})[to_id] = float(value)

    def _parse_key(self, key: str) -> Tuple[Optional[str], Optional[str]]:
        if "::" in key:
            parts = key.split("::", 1)
            return parts[0], parts[1]
        if "_npc_" in key:
            parts = key.split("_npc_", 1)
            return parts[0], "npc_" + parts[1]
        parts = key.split("_")
        if len(parts) >= 2:
            return parts[0], parts[1]
        return None, None

    def get_opinions_from(self, from_id: str) -> Dict[str, float]:
        """Returns all opinions held by from_id in O(1) time without scanning global dictionary keys."""
        return dict(self.adj.get(from_id, {}))

    def get_adjacency_map(self) -> Dict[str, Dict[str, float]]:
        """Returns the full structured adjacency graph."""
        return {k: dict(v) for k, v in self.adj.items()}

    def clear(self) -> None:
        super().clear()
        self.adj.clear()


class DirectionalOpinionEngine:
    """
    Directional Opinion and Stance Evaluation Engine.
    Dynamically computes baseline interpersonal affinities from personality compatibility,
    moral values alignment, social class, and shared ties, while tracking experiential modifiers,
    social snubs, and daily regression toward equilibrium.
    """
    _instance: Optional["DirectionalOpinionEngine"] = None

    @classmethod
    def get_instance(cls) -> "DirectionalOpinionEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.opinions: OpinionAdjacencyMap = OpinionAdjacencyMap()
        self.total_modifiers_applied: int = 0
        self.total_snubs_recorded: int = 0

    def get_opinions_from(self, from_id: str) -> Dict[str, float]:
        """O(1) lookup of all opinions held by a specific citizen."""
        return self.opinions.get_opinions_from(from_id)

    def get_adjacency_map(self) -> Dict[str, Dict[str, float]]:
        """Returns the complete directed opinion graph."""
        return self.opinions.get_adjacency_map()

    def calculate_baseline_affinity(self, from_id: str, to_id: str, context: Optional[Any] = None) -> float:
        """
        Dynamically derives foundational baseline affinity between two citizens
        from personality trait compatibility (OCEAN distance), moral values alignment,
        social class, domestic familiarity, and active grudges.
        """
        if from_id == to_id:
            return 100.0

        if not context or not hasattr(context, "npcs"):
            return 20.0

        from_npc = context.npcs.get(from_id)
        to_npc = context.npcs.get(to_id)
        if not from_npc or not to_npc:
            return 20.0

        p_a = getattr(from_npc, "personality", {}) or {}
        p_b = getattr(to_npc, "personality", {}) or {}

        agr_a = float(p_a.get("agreeableness", 0.5))
        agr_b = float(p_b.get("agreeableness", 0.5))
        neu_a = float(p_a.get("neuroticism", 0.5))
        neu_b = float(p_b.get("neuroticism", 0.5))
        ext_a = float(p_a.get("extraversion", 0.5))
        ext_b = float(p_b.get("extraversion", 0.5))
        con_a = float(p_a.get("conscientiousness", 0.5))
        con_b = float(p_b.get("conscientiousness", 0.5))

        # Declarative affinity weights loaded from data/settings/social_opinions.json
        from src.configuration.settings import SettingsRegistry
        so_cfg = SettingsRegistry.get_instance().get("social_opinions")
        cfg_root = so_cfg.get("social_opinions", so_cfg)
        weights = cfg_root.get("affinity_weights", {})

        w_base = float(weights.get("base_constant", 15.0))
        w_agr_a = float(weights.get("agreeableness_self_weight", 15.0))
        w_agr_b = float(weights.get("agreeableness_target_weight", 10.0))
        w_neu = float(weights.get("neuroticism_friction_weight", 7.0))
        w_ext = float(weights.get("extraversion_synergy_weight", 8.0))
        w_con = float(weights.get("conscientiousness_compatibility_weight", 5.0))
        w_crime = float(weights.get("criminality_penalty", 30.0))
        w_cohab = float(weights.get("cohabitation_bonus", 25.0))
        w_aff = float(weights.get("romance_affection_weight", 0.40))
        w_trust = float(weights.get("romance_trust_weight", 0.30))
        w_grudge = float(weights.get("active_grudge_penalty", 50.0))

        # Base affinity derived from agreeable demeanor (centered at 20.0)
        base = w_base + (agr_a * w_agr_a) + (agr_b * w_agr_b)

        # Neuroticism creates social friction and anxiety
        base -= ((neu_a + neu_b) * w_neu)

        # Extraversion synergy fosters social warmth
        base += ((ext_a * ext_b) * w_ext)

        # Conscientiousness compatibility (similar diligence creates mutual respect)
        con_diff = abs(con_a - con_b)
        base += (1.0 - con_diff) * w_con

        # Moral values & criminal stance
        sp_a = getattr(from_npc, "social_profile", {}) or {}
        sp_b = getattr(to_npc, "social_profile", {}) or {}
        h_a = float(sp_a.get("moral_values", {}).get("honor", 0.5))
        crime_b = float(getattr(to_npc, "ancillary_drives", {}).get("crime_propensity", 0.0)) / 100.0

        if h_a > 0.60 and (crime_b > 0.35 or (hasattr(to_npc, "has_tag") and to_npc.has_tag("TAG_CONVICTED_CRIMINAL"))):
            # Honorable citizen looks askance at lawbreakers
            base -= w_crime

        # Domestic cohabitation / household familiarity
        hh_eng = context.get_service("household_economy_engine") if hasattr(context, "get_service") else None
        if hh_eng and hasattr(hh_eng, "get_household_for_npc"):
            hh_a = hh_eng.get_household_for_npc(from_id)
            if hh_a and to_id in getattr(hh_a, "member_ids", []):
                base += w_cohab

        # AffinityTier bond
        rom_eng = context.get_service("affinity_link_engine") if hasattr(context, "get_service") else None
        if rom_eng and hasattr(rom_eng, "bonds"):
            for b in rom_eng.bonds.values():
                if from_id in (b.initiator_id, b.target_id) and to_id in (b.initiator_id, b.target_id):
                    base += (b.affinity_metric_a * w_aff) + (b.trust * w_trust)
                    break

        # Active grievance
        grudge_eng = context.get_service("memory_grudge_engine") if hasattr(context, "get_service") else None
        if grudge_eng and hasattr(grudge_eng, "has_grudge_against") and grudge_eng.has_grudge_against(from_id, to_id, context=context):
            base -= w_grudge

        # Subjective Epistemic Perception & Impression Modifier
        from src.society.subjective_perception import SubjectivePerceptionEngine
        subj_eng = SubjectivePerceptionEngine.get_instance()
        subj_mod = subj_eng.calculate_subjective_opinion_modifier(from_npc, to_id, context=context)
        base += subj_mod

        return max(-100.0, min(100.0, round(base, 1)))

    def get_net_opinion(self, from_id: str, to_id: str, context: Optional[Any] = None) -> float:
        """Returns the current net directional opinion from from_id toward to_id."""
        key = f"{from_id}_{to_id}"
        if key in self.opinions:
            return self.opinions[key]
        if context:
            base = self.calculate_baseline_affinity(from_id, to_id, context=context)
            self.opinions[key] = base
            return base
        return self.opinions.get(key, 20.0)

    def add_modifier(self, from_npc: Any, to_npc: Any, mod_id: str, desc: str, delta: float, tick: int = 0) -> None:
        """Applies an experiential stance modifier to directional opinion."""
        from_id = getattr(from_npc, "id", str(from_npc))
        to_id = getattr(to_npc, "id", str(to_npc))
        key = f"{from_id}_{to_id}"
        current = self.opinions.get(key, 20.0)
        self.opinions[key] = max(-100.0, min(100.0, round(current + delta, 2)))
        self.total_modifiers_applied += 1

    def evaluate_bilateral_volition(
        self,
        initiator: Any,
        responder: Any,
        social_game_type: str = "CONVERSATION",
        context: Optional[Any] = None
    ) -> Dict[str, Any]:
        """
        Evaluates whether responder welcomes or snubs the social engagement:
        - Deep animosity (opinion < -20) or active grudge triggers a cold snub.
        - Exhaustion (energy < 15) or acute grief (grief > 65) causes refusal.
        - High affinity or agreeable temperament leads to eager acceptance.
        """
        net_op = self.get_net_opinion(responder.id, initiator.id, context=context)

        # 1. Biological / Somatic exhaustion
        r_energy = float(responder.needs.get("energy", 100.0)) if hasattr(responder, "needs") else 100.0
        if r_energy < 15.0:
            return {
                "accepted": False,
                "is_snub": False,
                "reason": f"{responder.name} was too exhausted to converse.",
                "status_penalty": 0.0
            }

        # 2. Acute grief or meltdown
        r_grief = float(responder.feelings.get("grief", 0.0)) if hasattr(responder, "feelings") else 0.0
        r_stress = float(responder.feelings.get("stress", 0.0)) if hasattr(responder, "feelings") else 0.0
        if r_grief > 65.0 or r_stress > 80.0:
            return {
                "accepted": False,
                "is_snub": False,
                "reason": f"{responder.name} is in acute emotional distress and declined interaction.",
                "status_penalty": 0.0
            }

        # 3. Active grudge or deep ill will
        grudge_eng = context.get_service("memory_grudge_engine") if (context and hasattr(context, "get_service")) else None
        has_grudge = grudge_eng.has_grudge_against(responder.id, initiator.id, context=context) if grudge_eng else False

        if net_op < -20.0 or has_grudge:
            self.total_snubs_recorded += 1
            if hasattr(initiator, "adjust_feeling"):
                initiator.adjust_feeling("resentment", 3.0)
                initiator.adjust_feeling("stress", 2.0)
            return {
                "accepted": False,
                "is_snub": True,
                "reason": f"{responder.name} harbors deep grievance against {initiator.name} and coldly snubbed them.",
                "status_penalty": -5.0
            }

        return {
            "accepted": True,
            "is_snub": False,
            "status_penalty": 0.0,
            "net_opinion": net_op
        }

    def process_daily_opinion_decay(self, context: Optional[Any] = None) -> None:
        """
        Regresses transient opinions toward baseline equilibrium (8% regression per daily cycle).
        Long-term friendships and deep rivalries endure while temporary flare-ups cool down.
        """
        for key in list(self.opinions.keys()):
            val = self.opinions[key]
            from_id, to_id = self.opinions._parse_key(key)

            base_val = 20.0
            if from_id and to_id and context:
                base_val = self.calculate_baseline_affinity(from_id, to_id, context=context)

            diff = val - base_val
            if abs(diff) > 0.5:
                decay = diff * 0.08
                self.opinions[key] = round(val - decay, 2)
            else:
                self.opinions[key] = round(base_val, 2)