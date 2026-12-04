"""
Subjective Epistemic Perception & Impression Subsystem.
Operates 100% on declarative principles and subjective biological memory.

Models multi-axial, observer-dependent impression formation across citizens AND world objects:
1. Multi-Dimensional Character Impressions (Observer A -> Target B):
   - material_status (0-100): Evaluated from clothes, accessories, home quality, & tools.
   - moral_purity (0-100): Evaluated from observed deeds, alms, devotions, vs public scandals.
   - criminal_association (0-100): Evaluated from observed interactions & rumors with lawbreakers.
   - vice_association (0-100): Evaluated from interactions with escorts, ancillary_drive hubs, & narcotic dealers.
   - perceived_competence (0-100): Evaluated from trade skill masteries, tools, & completed work.

2. Subjective World Object & Fixture Impressions (Observer A -> Object O):
   - perceived_condition (0-100): Physical condition, cleanliness, durability & water purity.
   - perceived_location_id: Observed room location of fixture/fountain.
   - perceived_utility_quality: Subjective functional value in biological memory.

3. Destitute & Desperate Usage Elasticity:
   - Pristine objects (condition >= 55.0) encourage standard usage.
   - Poor/filthy objects (condition < 55.0) deter standard citizens due to disgust.
   - Destitute / Desperate agents (low R_sat or severe hunger/thirst/fatigue) overcome distaste
     to use poor-condition fountains, wells, hearths, and beds to survive!
"""
from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Tuple

from src.configuration.settings import SettingsRegistry


@dataclass
class SubjectiveImpression:
    observer_id: str
    target_id: str
    material_status: float = 50.0
    moral_purity: float = 50.0
    criminal_association: float = 0.0
    vice_association: float = 0.0
    perceived_competence: float = 50.0
    last_updated_tick: int = 0
    observed_associates: List[str] = field(default_factory=list)
    perceived_tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "observer_id": self.observer_id,
            "target_id": self.target_id,
            "material_status": round(self.material_status, 1),
            "moral_purity": round(self.moral_purity, 1),
            "criminal_association": round(self.criminal_association, 1),
            "vice_association": round(self.vice_association, 1),
            "perceived_competence": round(self.perceived_competence, 1),
            "last_updated_tick": self.last_updated_tick,
            "observed_associates": self.observed_associates[:5],
            "perceived_tags": self.perceived_tags[:5]
        }


@dataclass
class SubjectiveObjectImpression:
    observer_id: str
    object_id: str
    perceived_condition: float = 80.0
    perceived_location_id: str = "room_village_square"
    perceived_utility_quality: float = 70.0
    last_perceived_tick: int = 0
    perceived_tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "observer_id": self.observer_id,
            "object_id": self.object_id,
            "perceived_condition": round(self.perceived_condition, 1),
            "perceived_location_id": self.perceived_location_id,
            "perceived_utility_quality": round(self.perceived_utility_quality, 1),
            "last_perceived_tick": self.last_perceived_tick,
            "perceived_tags": self.perceived_tags[:5]
        }


class SubjectivePerceptionEngine:
    """
    Central Subjective Perception and Impression Engine.
    Tracks dyadic subjective impressions for characters AND world objects/fixtures.
    Every citizen forms independent, subjective perceptions shaped by their own personality lenses.
    """
    _instance: Optional["SubjectivePerceptionEngine"] = None

    @classmethod
    def get_instance(cls) -> "SubjectivePerceptionEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.impressions: Dict[str, SubjectiveImpression] = {}
        self.object_impressions: Dict[str, SubjectiveObjectImpression] = {}
        self.total_perceptions_formed: int = 0
        self.total_associate_assumptions_made: int = 0
        self.total_object_perceptions_formed: int = 0

    def get_impression(self, observer_id: str, target_id: str) -> SubjectiveImpression:
        key = f"{observer_id}_{target_id}"
        if key not in self.impressions:
            self.impressions[key] = SubjectiveImpression(observer_id=observer_id, target_id=target_id)
        return self.impressions[key]

    def get_object_impression(self, observer_id: str, object_id: str) -> SubjectiveObjectImpression:
        key = f"{observer_id}_{object_id}"
        if key not in self.object_impressions:
            self.object_impressions[key] = SubjectiveObjectImpression(observer_id=observer_id, object_id=object_id)
        return self.object_impressions[key]

    def observe_object_in_environment(
        self,
        observer: Any,
        world_obj: Any,
        context: Any,
        tick: int = 0
    ) -> SubjectiveObjectImpression:
        obj_id = getattr(world_obj, "id", str(world_obj))
        imp = self.get_object_impression(observer.id, obj_id)
        imp.last_perceived_tick = tick
        imp.perceived_location_id = getattr(world_obj, "location_id", "room_village_square")

        real_durability = float(getattr(world_obj, "durability", 80.0))
        imp.perceived_condition = round(0.60 * imp.perceived_condition + 0.40 * real_durability, 1)

        tags = []
        caps = getattr(world_obj, "capabilities", []) or []
        for cap in caps:
            tags.append(str(cap).upper())

        if imp.perceived_condition >= 80.0:
            tags.append("PRISTINE_CLEAN")
        elif imp.perceived_condition >= 50.0:
            tags.append("ADEQUATE")
        elif imp.perceived_condition >= 25.0:
            tags.append("WORN_DIRTY")
        else:
            tags.append("RUINED_FILTHY")

        imp.perceived_tags = tags
        self.total_object_perceptions_formed += 1
        return imp

    def update_object_impression_from_hearsay(
        self,
        listener: Any,
        object_id: str,
        topic: str,
        credibility: float,
        context: Any
    ) -> None:
        imp = self.get_object_impression(listener.id, object_id)
        topic_lower = topic.lower()
        cred_factor = max(0.1, min(1.0, credibility))

        if any(k in topic_lower for k in ("dirty", "filthy", "broken", "ruined", "contaminated", "stagnant")):
            imp.perceived_condition = max(0.0, imp.perceived_condition - (25.0 * cred_factor))
            if "WORN_DIRTY" not in imp.perceived_tags:
                imp.perceived_tags.append("WORN_DIRTY")

        if any(k in topic_lower for k in ("repaired", "cleaned", "fresh", "restored", "pristine")):
            imp.perceived_condition = min(100.0, imp.perceived_condition + (30.0 * cred_factor))
            if "PRISTINE_CLEAN" not in imp.perceived_tags:
                imp.perceived_tags.append("PRISTINE_CLEAN")

    def calculate_object_usage_suitability(
        self,
        observer: Any,
        world_obj: Any,
        context: Any
    ) -> Dict[str, Any]:
        obj_id = getattr(world_obj, "id", str(world_obj))
        imp = self.get_object_impression(observer.id, obj_id)
        cond = imp.perceived_condition

        needs = getattr(observer, "needs", {}) or {}
        feelings = getattr(observer, "feelings", {}) or {}

        hunger = float(needs.get("hunger", 0.0)) / 100.0
        energy = (100.0 - float(needs.get("energy", 100.0))) / 100.0
        stress = float(feelings.get("stress", 0.0)) / 100.0
        somatic_urgency = max(hunger, energy, stress)

        liquid = float(getattr(observer, "wealth", 0.0))
        base_reserve = 5.0 + (15.0 if hasattr(observer, "skills") and len(getattr(observer, "skills", {})) > 1 else 0.0)
        r_sat = liquid / max(1.0, base_reserve)

        is_destitute_or_desperate = (r_sat < 0.50) or (somatic_urgency >= 0.65)

        if cond >= 55.0:
            return {
                "will_use": True,
                "utility_multiplier": round(1.0 + (cond - 55.0) / 100.0, 2),
                "disgust_friction": 0.0,
                "is_desperate_usage": False,
                "reason": f"Object condition is good ({cond:.1f}/100)."
            }

        base_disgust = (55.0 - cond) * 1.5

        if is_destitute_or_desperate:
            mitigation = (somatic_urgency * 60.0) + (30.0 if r_sat < 0.50 else 0.0)
            effective_disgust = max(0.0, base_disgust - mitigation)

            if effective_disgust < 35.0:
                return {
                    "will_use": True,
                    "utility_multiplier": 0.60,
                    "disgust_friction": round(effective_disgust, 1),
                    "is_desperate_usage": True,
                    "reason": f"Destitute/desperate urgency overcame distaste for poor object condition (perceived condition: {cond:.1f}/100)."
                }

        return {
            "will_use": False,
            "utility_multiplier": 0.10,
            "disgust_friction": round(base_disgust, 1),
            "is_desperate_usage": False,
            "reason": f"Distaste for poor object condition ({cond:.1f}/100) deterred usage."
        }

    def evaluate_material_appearance(self, target: Any, context: Any) -> float:
        score = 30.0

        # Phenotype & Attire Style Modifiers
        attire_style = getattr(target, "attire_style_id", "") or ""
        phenotype = getattr(target, "phenotype_id", "") or ""

        if attire_style == "PATRICIAN_VELVET_ROBES":
            score += 35.0
        elif attire_style == "COURTESAN_SCANDALOUS_BODICE":
            score += 15.0
        elif attire_style == "WORKSHOP_APRON_SUIT":
            score += 12.0
        elif attire_style == "SMUGGLER_HOODED_CLOAK":
            score += 5.0
        elif attire_style == "COARSE_PAUPER_RAGS":
            score -= 15.0

        if phenotype == "REFINED_PATRICIAN":
            score += 15.0
        elif phenotype == "GAUNT_WITHDRAWN":
            score -= 15.0
        elif phenotype == "GAUDY_SCANDALOUS":
            score -= 5.0

        # Cleanliness & Stains
        cleanliness = float(getattr(target, "attire_cleanliness", 50.0))
        score += (cleanliness - 50.0) * 0.20

        inv = getattr(target, "inventory", []) or []
        item_defs = getattr(context, "item_definitions", {}) if context else {}
        prestige_sum = 0.0
        for item in inv:
            idef = item_defs.get(item.item_def_id) if item_defs else None
            if idef:
                val = float(getattr(idef, "base_value", 1.0))
                qual = float(getattr(item, "quality", 1.0))
                cat = str(getattr(idef, "category", "")).upper()
                if any(k in cat for k in ("CLOTHING", "LUXURY", "JEWELRY", "ORNAMENT", "TOOL")):
                    prestige_sum += (val * qual * 0.15)

        score += min(25.0, prestige_sum)

        home_id = (getattr(target, "home_location_id", "") or "").lower()
        if "townhouse" in home_id or "manor" in home_id:
            score += 20.0
        elif "farmhouse" in home_id or "cottage" in home_id:
            score += 10.0
        elif "tavern" in home_id or "inn" in home_id:
            score += 5.0

        wealth = float(getattr(target, "wealth", 0.0))
        score += min(15.0, wealth * 0.20)

        return max(0.0, min(100.0, round(score, 1)))

    def is_layer_visible(self, visibility_layer: str, is_private_intimate_context: bool = False) -> bool:
        """
        Encapsulated layer visibility helper:
        - OUTERWEAR: Always visible during routine room perception.
        - UNDERGARMENT: Visible ONLY during private intimate contexts (trysts, bedchambers, boudoir unveilings).
        """
        layer_upper = str(visibility_layer or "OUTERWEAR").upper()
        if layer_upper == "UNDERGARMENT":
            return is_private_intimate_context
        return True

    def evaluate_attire_and_fashion_perception(
        self,
        observer: Any,
        target: Any,
        context: Any,
        is_private_intimate_context: bool = False,
        tick: int = 0
    ) -> Dict[str, Any]:
        """
        Evaluates target's worn clothing, provocative vs modest attire, and hidden undergarments.
        Updates observer's subjective memory trace without mutating observer feelings directly.
        """
        if observer.id == target.id or not context or not hasattr(context, "item_definitions"):
            return {"perceived": False}

        inv = getattr(target, "inventory", []) or []
        item_defs = getattr(context, "item_definitions", {}) if context else {}

        provocative_score = 0.0
        modesty_score = 0.0
        undergarments_observed = []
        outerwear_observed = []

        curr_act = str(getattr(target, "current_action", "")).upper()
        if any(k in curr_act for k in ("TRYST", "INTIMATE", "COMPANIONSHIP", "UNVEILING", "BEDCHAMBER")):
            is_private_intimate_context = True

        for item in inv:
            idef = item_defs.get(item.item_def_id) if item_defs else None
            if not idef:
                continue

            meta = getattr(idef, "metadata", {})
            layer = str(meta.get("visibility_layer", "OUTERWEAR")).upper()

            if not self.is_layer_visible(layer, is_private_intimate_context=is_private_intimate_context):
                continue

            if layer == "UNDERGARMENT":
                undergarments_observed.append(idef.name)
            else:
                prov_val = float(meta.get("provocative_rating", 0.0))
                mod_val = float(meta.get("modesty_rating", 0.0))
                if prov_val > 0.0:
                    outerwear_observed.append(idef.name)
                    provocative_score += prov_val
                if mod_val > 0.0:
                    outerwear_observed.append(idef.name)
                    modesty_score += mod_val

        imp = self.get_impression(observer.id, target.id)

        # Process Attire Style & Transgressive / Illicit Garments
        attire_style = getattr(target, "attire_style_id", "") or ""
        if attire_style == "COURTESAN_SCANDALOUS_BODICE":
            provocative_score += 50.0
            if "SCANDALOUS_VICE_ATTIRE" not in imp.perceived_tags:
                imp.perceived_tags.append("SCANDALOUS_VICE_ATTIRE")
            imp.vice_association = min(100.0, imp.vice_association + 30.0)
        elif attire_style == "SMUGGLER_HOODED_CLOAK":
            if "CLANDESTINE_CLOAK" not in imp.perceived_tags:
                imp.perceived_tags.append("CLANDESTINE_CLOAK")
            imp.criminal_association = min(100.0, imp.criminal_association + 20.0)
        elif attire_style == "BLOOD_SPATTERED_BUTCHER_GARB":
            if "BLOOD_STAINED_GARB" not in imp.perceived_tags:
                imp.perceived_tags.append("BLOOD_STAINED_GARB")

        # Process Somatic Expressions & Non-Verbal Cues
        somatic = getattr(target, "somatic_expression_id", "") or ""
        if somatic == "FRANTIC_WITHDRAWAL_TREMORS":
            if "NARCOTIC_WITHDRAWAL_OBSERVED" not in imp.perceived_tags:
                imp.perceived_tags.append("NARCOTIC_WITHDRAWAL_OBSERVED")
            imp.vice_association = min(100.0, imp.vice_association + 35.0)
            imp.perceived_competence = max(0.0, imp.perceived_competence - 20.0)
        elif somatic == "NERVOUS_GUILTY_EYEDART":
            if "GUILTY_EYEDART_OBSERVED" not in imp.perceived_tags:
                imp.perceived_tags.append("GUILTY_EYEDART_OBSERVED")
            imp.moral_purity = max(0.0, imp.moral_purity - 15.0)
        elif somatic == "FLUSHED_INTOXICATED":
            if "INTOXICATED_SWAY_OBSERVED" not in imp.perceived_tags:
                imp.perceived_tags.append("INTOXICATED_SWAY_OBSERVED")
            imp.vice_association = min(100.0, imp.vice_association + 20.0)

        # Process Work Stains & Artisan Competence
        work_stains = getattr(target, "work_stains", []) or []
        if work_stains:
            imp.perceived_competence = min(100.0, imp.perceived_competence + 15.0)

        sp_obs = getattr(observer, "social_profile", {}) or {}
        m_vals = sp_obs.get("moral_values", {}) if isinstance(sp_obs, dict) else {}
        honor = float(m_vals.get("honor", 0.5))

        if provocative_score >= 40.0:
            if "PROVOCATIVE_ATTIRE" not in imp.perceived_tags:
                imp.perceived_tags.append("PROVOCATIVE_ATTIRE")

            if honor >= 0.55:
                imp.moral_purity = max(0.0, imp.moral_purity - 18.0)
                imp.vice_association = min(100.0, imp.vice_association + 15.0)

        if modesty_score >= 80.0:
            if "MODEST_ATTIRE" not in imp.perceived_tags:
                imp.perceived_tags.append("MODEST_ATTIRE")

            if honor >= 0.55:
                imp.moral_purity = min(100.0, imp.moral_purity + 20.0)

        if undergarments_observed:
            if "OBSERVED_UNDERGARMENTS" not in imp.perceived_tags:
                imp.perceived_tags.append("OBSERVED_UNDERGARMENTS")

            op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None
            if op_eng and hasattr(op_eng, "add_modifier"):
                op_eng.add_modifier(observer, target, "intimate_undergarment_perception", "Observed fine intimate undergarments during private rendezvous", 15.0, tick=tick)

        return {
            "perceived": True,
            "provocative_score": provocative_score,
            "modesty_score": modesty_score,
            "undergarments_observed": undergarments_observed,
            "outerwear_observed": outerwear_observed
        }

    def evaluate_masked_identity_recognition(
        self,
        observer: Any,
        target: Any,
        context: Any,
        tick: int = 0
    ) -> Dict[str, Any]:
        """
        LITMUS TEST: Secondary Cue Identity Recognition under Masquerade Concealment.
        
        When target wears a masquerade mask (item_masquerade_velvet_mask or is_masked):
        - Direct facial identification is concealed by 65%.
        - Observer evaluates secondary visual, tactile, and sensory cues in biological memory:
          1. Unique Toolsets & Prestige Gear previously observed on target (+30%).
          2. Distinct Scent / Perfume Profile (ambergris, jasmine, lavender) previously smelled on target (+20%).
          3. Domestic Cohabitation & Spouse Relationship (+35%).
          4. Observer's Mental Shrewdness (+20%).

        If Recognition Probability succeeds:
        - Unmasks target's true identity in observer's memory.
        - Checks Hypocrisy & Moral SystemVariance: If target is a respected pillar (moral_honor >= 0.55 or married)
          participating in a secret ancillary_drive gathering, target's moral_purity drops to 0.0 in observer's memory,
          triggering a MASKED_HYPOCRISY_EXPOSED reaction event!
        """
        if observer.id == target.id or not context:
            return {"recognized": True, "was_masked": False}

        inv_target = getattr(target, "inventory", []) or []
        item_defs = getattr(context, "item_definitions", {}) if context else {}

        # Check if target is wearing a mask or participating in a masked masquerade action
        is_masked = False
        for item in inv_target:
            idef = item_defs.get(item.item_def_id) if item_defs else None
            if idef and getattr(idef, "metadata", {}).get("is_identity_mask", False):
                is_masked = True
                break

        curr_act = str(getattr(target, "current_action", "")).upper()
        if "MASQUERADE" in curr_act or "CLANDESTINE" in curr_act:
            is_masked = True

        if not is_masked:
            return {"recognized": True, "was_masked": False, "recognition_probability": 1.0}

        # Calculate Secondary Cue Recognition Probability
        base_concealment = 0.65
        rec_prob = 1.0 - base_concealment  # Base 35% chance

        # 1. Unique Toolset / Secondary Accessories Check
        imp = self.get_impression(observer.id, target.id)
        if imp.material_status >= 60.0 or any("TOOL" in str(i.item_def_id).upper() for i in inv_target):
            rec_prob += 0.30

        # 2. Distinct Scent / Perfume Profile Check
        for item in inv_target:
            idef = item_defs.get(item.item_def_id) if item_defs else None
            if idef and any(k in str(idef.metadata.get("odor_profile", "")).lower() for k in ("jasmine", "ambergris", "musk", "rosewater")):
                rec_prob += 0.20
                break

        # 3. Spouse / Domestic Cohabitation Check
        sp_obs = getattr(observer, "social_profile", {}) or {}
        if sp_obs.get("spouse_id") == target.id or getattr(observer, "home_location_id", "") == getattr(target, "home_location_id", "x"):
            rec_prob += 0.35

        # 4. Observer Mental Shrewdness
        m_obs = getattr(observer, "mental_attributes", {}) or {}
        shrewdness = float(m_obs.get("shrewdness", 50.0)) / 100.0
        rec_prob += (shrewdness * 0.20)

        rec_prob = max(0.10, min(0.98, round(rec_prob, 2)))

        # PRNG Roll for Recognition
        rng = context.get_stream("masked_perception", f"{observer.id}_{target.id}") if hasattr(context, "get_stream") else context.random
        recognized = (rng.random() < rec_prob)

        if recognized:
            if "UNMASKED_SECRET_IDENTITY" not in imp.perceived_tags:
                imp.perceived_tags.append("UNMASKED_SECRET_IDENTITY")

            # Check Hypocrisy & Moral SystemVariance Litmus Test
            target_sp = getattr(target, "social_profile", {}) or {}
            target_honor = float(target_sp.get("moral_values", {}).get("honor", 0.5)) if isinstance(target_sp, dict) else 0.5
            is_pillar_or_married = (target_honor >= 0.55) or bool(target_sp.get("spouse_id"))

            if is_pillar_or_married and any(k in curr_act for k in ("TRYST", "MASQUERADE", "ANCILLARY_DRIVE", "COMPANIONSHIP")):
                imp.moral_purity = 0.0
                imp.vice_association = 100.0
                if "EXPOSED_HYPOCRITE" not in imp.perceived_tags:
                    imp.perceived_tags.append("EXPOSED_HYPOCRITE")

                # Dispatch Action Reaction Engine Event
                react_eng = context.get_service("action_reaction_engine") if hasattr(context, "get_service") else None
                if react_eng and hasattr(react_eng, "evaluate_reaction"):
                    react_eng.evaluate_reaction(observer, target, "MASKED_HYPOCRISY_EXPOSED", {"recognition_prob": rec_prob}, context, current_tick=tick)

        return {
            "recognized": recognized,
            "was_masked": True,
            "recognition_probability": rec_prob,
            "unmasked_target_id": target.id if recognized else None
        }

    def observe_target_in_environment(
        self,
        observer: Any,
        target: Any,
        co_located_peers: List[Any],
        context: Any,
        tick: int = 0
    ) -> SubjectiveImpression:
        if observer.id == target.id:
            return self.get_impression(observer.id, target.id)

        imp = self.get_impression(observer.id, target.id)
        imp.last_updated_tick = tick

        mat_score = self.evaluate_material_appearance(target, context)
        imp.material_status = round(0.70 * imp.material_status + 0.30 * mat_score, 1)

        self.evaluate_attire_and_fashion_perception(observer, target, context, tick=tick)
        self.evaluate_masked_identity_recognition(observer, target, context, tick=tick)

        p_obs = getattr(observer, "personality", {}) or {}
        sp_obs = getattr(observer, "social_profile", {}) or {}
        m_vals = sp_obs.get("moral_values", {}) if isinstance(sp_obs, dict) else {}
        obs_honor = float(m_vals.get("honor", 0.5))

        for peer in co_located_peers:
            if peer.id in (observer.id, target.id):
                continue

            peer_occ = (getattr(peer, "occupation", "") or "").lower()
            peer_vices = getattr(peer, "ancillary_drives", {}) or {}
            peer_crime = float(peer_vices.get("crime_propensity", 0.0)) if isinstance(peer_vices, dict) else 0.0
            is_criminal = peer_crime >= 35.0 or (hasattr(peer, "has_tag") and peer.has_tag("TAG_CONVICTED_CRIMINAL"))
            is_escort_or_companion = any(k in peer_occ for k in ("escort", "salon_associate", "companion", "tavern")) or float(getattr(peer, "feelings", {}).get("drive_p", 0.0)) > 80.0

            if is_criminal:
                imp.criminal_association = min(100.0, imp.criminal_association + 12.0)
                if peer.name not in imp.observed_associates:
                    imp.observed_associates.append(peer.name)
                self.total_associate_assumptions_made += 1

            if is_escort_or_companion:
                imp.vice_association = min(100.0, imp.vice_association + 10.0)
                if peer.name not in imp.observed_associates:
                    imp.observed_associates.append(peer.name)
                self.total_associate_assumptions_made += 1

        self.total_perceptions_formed += 1
        return imp

    def update_impression_from_hearsay(
        self,
        listener: Any,
        target_id: str,
        topic: str,
        credibility: float,
        context: Any
    ) -> None:
        imp = self.get_impression(listener.id, target_id)
        topic_lower = topic.lower()

        cred_factor = max(0.1, min(1.0, credibility))

        if any(k in topic_lower for k in ("crime", "theft", "outlaw", "robbery", "scandalous_public_tryst")):
            imp.criminal_association = min(100.0, imp.criminal_association + (15.0 * cred_factor))
            imp.moral_purity = max(0.0, imp.moral_purity - (18.0 * cred_factor))

        if any(k in topic_lower for k in ("conclave_meet", "infidelity", "illicit", "escort", "ancillary_drive")):
            imp.vice_association = min(100.0, imp.vice_association + (14.0 * cred_factor))
            imp.moral_purity = max(0.0, imp.moral_purity - (12.0 * cred_factor))

        if any(k in topic_lower for k in ("alms", "charity", "public_works", "devotion", "donation")):
            imp.moral_purity = min(100.0, imp.moral_purity + (15.0 * cred_factor))

    def calculate_subjective_opinion_modifier(self, observer: Any, target_id: str, context: Any) -> float:
        imp = self.get_impression(observer.id, target_id)
        
        p = getattr(observer, "personality", {}) or {}
        ambition = float(p.get("ambition", 0.5))
        agreeable = float(p.get("agreeableness", 0.5))
        
        sp = getattr(observer, "social_profile", {}) or {}
        m_vals = sp.get("moral_values", {}) if isinstance(sp, dict) else {}
        honor = float(m_vals.get("honor", 0.5))

        ancillary_drives = getattr(observer, "ancillary_drives", {}) or {}
        crime_p = float(ancillary_drives.get("crime_propensity", 0.0)) / 100.0 if isinstance(ancillary_drives, dict) else 0.0

        modifier = 0.0

        if honor >= 0.55:
            modifier -= (imp.criminal_association * 0.40)
            modifier -= (imp.vice_association * 0.30)
            modifier += ((imp.moral_purity - 50.0) * 0.35)
        elif crime_p >= 0.30:
            modifier += (imp.criminal_association * 0.30)
            modifier += (imp.vice_association * 0.25)
        else:
            modifier -= (imp.criminal_association * 0.15)

        feelings = getattr(observer, "feelings", {}) or {}
        envy = float(feelings.get("envy", 0.0)) / 100.0

        if ambition >= 0.60:
            modifier += ((imp.material_status - 50.0) * 0.30)
            modifier += ((imp.perceived_competence - 50.0) * 0.25)

        if envy >= 0.40:
            modifier -= ((imp.material_status - 50.0) * 0.25)

        return round(max(-60.0, min(60.0, modifier)), 1)


    def evaluate_criminal_target_utility(self, criminal: Any, target: Any, context: Any) -> float:
        """
        PERCEPTION PIPELINE 1: Subjective Criminal Target Selection.
        Evaluates perceived wealth (clothing, prestige gear, heirlooms),
        perceived guardian/witness density, and perceived grudges.
        """
        if criminal.id == target.id or not getattr(target, "is_alive", True):
            return 0.0

        imp = self.get_impression(criminal.id, target.id)
        perceived_wealth = imp.material_status + float(getattr(target, "wealth", 0.0)) * 0.30

        # Evaluate perceived guardian/witness density in target's location
        loc = getattr(target, "location_id", "town")
        peers_in_room = [p for p in context.npcs.values() if getattr(p, "is_alive", True) and p.location_id == loc and p.id != criminal.id] if context and hasattr(context, "npcs") else []
        
        guard_count = 0
        for p in peers_in_room:
            occ = (getattr(p, "occupation", "") or "").lower()
            if p.has_capability("SECURITY") or getattr(p, "is_civic_role", False):
                guard_count += 2
            elif p.id != target.id:
                guard_count += 1

        # Evaluate perceived grudges
        grudge_bonus = 0.0
        grudge_eng = context.get_service("memory_grudge_engine") if context and hasattr(context, "get_service") else None
        if grudge_eng and hasattr(grudge_eng, "has_grudge_against"):
            if grudge_eng.has_grudge_against(criminal.id, target.id, context):
                grudge_bonus = 40.0

        target_utility = (perceived_wealth + grudge_bonus) / max(1.0, 1.0 + (guard_count * 12.0))
        return round(max(0.0, target_utility), 2)

    def evaluate_courtship_suitability(
        self,
        observer: Any,
        candidate: Any,
        context: Any,
        is_long_term: bool = False
    ) -> Dict[str, Any]:
        """
        PERCEPTION PIPELINE 2: Subjective AffinityTier Partner Selection.
        Distinguishes short-term interaction_b vs. long-term marriage suitability based on perceived moral purity,
        modesty, status, ancillary_drive association, and telemetry_alert tags.
        """
        if observer.id == candidate.id or not getattr(candidate, "is_alive", True):
            return {"will_court": False, "suitability_score": 0.0, "reason": "Self or invalid candidate"}

        imp = self.get_impression(observer.id, candidate.id)
        feelings = getattr(observer, "feelings", {}) or {}
        drive_p = float(feelings.get("drive_p", 0.0))

        if is_long_term:
            # Long-Term Marriage & Fealty
            base_score = (imp.moral_purity * 0.40) + (imp.material_status * 0.30) + (imp.perceived_competence * 0.30)
            
            if "EXPOSED_HYPOCRITE" in imp.perceived_tags or imp.moral_purity < 20.0:
                base_score -= 45.0
            if "MODEST_ATTIRE" in imp.perceived_tags:
                base_score += 15.0
            if imp.vice_association >= 40.0:
                base_score -= 25.0

            will_court = base_score >= 45.0
            return {
                "will_court": will_court,
                "suitability_score": round(max(0.0, base_score), 1),
                "is_long_term": True,
                "reason": f"Long-term assessment (moral purity: {imp.moral_purity:.1f}, material status: {imp.material_status:.1f})."
            }
        else:
            # Short-Term InteractionB & DriveP ConclaveMeet
            base_score = (drive_p * 0.40) + (imp.material_status * 0.20) + (imp.vice_association * 0.20)
            
            if "PROVOCATIVE_ATTIRE" in imp.perceived_tags:
                base_score += 25.0
            if "OBSERVED_UNDERGARMENTS" in imp.perceived_tags:
                base_score += 30.0

            will_court = base_score >= 35.0
            return {
                "will_court": will_court,
                "suitability_score": round(max(0.0, base_score), 1),
                "is_long_term": False,
                "reason": f"Short-term drive_p assessment (drive_p: {drive_p:.1f}, provocative score boost)."
            }

    def evaluate_social_affinity_utility(self, observer: Any, peer: Any, context: Any) -> float:
        """
        PERCEPTION PIPELINE 3: Subjective Social Affiliation & Friendship Selection.
        Weighted by moral honor alignment, shared taste, and rumor-modified reputation.
        """
        if observer.id == peer.id or not getattr(peer, "is_alive", True):
            return 0.0

        opinion_mod = self.calculate_subjective_opinion_modifier(observer, peer.id, context)
        imp = self.get_impression(observer.id, peer.id)

        sp_obs = getattr(observer, "social_profile", {}) or {}
        obs_honor = float(sp_obs.get("moral_values", {}).get("honor", 0.5)) if isinstance(sp_obs, dict) else 0.5

        # Honorable citizens shun exposed hypocrites
        if obs_honor >= 0.55 and ("EXPOSED_HYPOCRITE" in imp.perceived_tags or imp.moral_purity < 25.0):
            return -50.0

        return round(opinion_mod, 1)



    def calculate_sound_propagation(
        self,
        source_decibels: float,
        distance_m: float,
        wall_occlusion_type: str = "OPEN_DOORWAY"
    ) -> float:
        """
        ACOUSTIC PHYSICS: Decibel attenuation over 3D Euclidean distance and wall occlusion.
        """
        if distance_m <= 0.5:
            return source_decibels

        # Inverse-square law attenuation
        distance_loss = 20.0 * math.log10(max(1.0, distance_m))
        
        # Wall & door material sound reduction
        wall_loss = 0.0
        occl_upper = str(wall_occlusion_type or "OPEN_DOORWAY").upper()
        if "STONE_WALL" in occl_upper or "HEAVY_STONE" in occl_upper:
            wall_loss = 35.0
        elif "WOODEN_DOOR" in occl_upper or "CLOSED_DOOR" in occl_upper:
            wall_loss = 15.0
        elif "WINDOW" in occl_upper:
            wall_loss = 10.0
        elif "OPEN_DOORWAY" in occl_upper:
            wall_loss = 5.0

        received_db = source_decibels - distance_loss - wall_loss
        return round(max(0.0, received_db), 1)

    def calculate_microclimate_temperature(
        self,
        room_ambient_celsius: float,
        observer_pos_m: Any,
        heat_sources: List[Dict[str, Any]]
    ) -> float:
        """
        THERMODYNAMIC GRADIENT: Calculates local microclimate temperature based on heat sources.
        """
        if not heat_sources or not observer_pos_m:
            return room_ambient_celsius

        obs_x = float(getattr(observer_pos_m, "x", 0.0))
        obs_y = float(getattr(observer_pos_m, "y", 0.0))
        obs_z = float(getattr(observer_pos_m, "z", 0.0))

        total_heat_gain = 0.0
        for src in heat_sources:
            src_x = float(src.get("x", 0.0))
            src_y = float(src.get("y", 0.0))
            src_z = float(src.get("z", 0.0))
            q_heat = float(src.get("heat_emission_celsius", 180.0))
            
            dx = obs_x - src_x
            dy = obs_y - src_y
            dz = obs_z - src_z
            dist_3d = math.sqrt(dx * dx + dy * dy + dz * dz)

            # Thermal decay over distance
            gain = q_heat / (1.0 + 1.2 * dist_3d * dist_3d)
            total_heat_gain += gain

        local_temp = room_ambient_celsius + min(25.0, total_heat_gain)
        return round(local_temp, 1)


    def calculate_attentional_salience(self, observer: Any, target: Any, context: Optional[Any] = None) -> float:
        """
        Calculates a target's visual attentional salience score to an observer.
        Extreme attire, non-verbal cues, transgressive actions, and personal relations elevate salience.
        """
        if observer.id == target.id:
            return 0.0

        score = 10.0

        # Extreme / Transgressive Attire
        attire = getattr(target, "attire_style_id", "") or ""
        if attire in ("COURTESAN_SCANDALOUS_BODICE", "SMUGGLER_HOODED_CLOAK", "BLOOD_SPATTERED_BUTCHER_GARB"):
            score += 30.0

        # Somatic Non-Verbal Cues
        somatic = getattr(target, "somatic_expression_id", "") or ""
        if somatic in ("FRANTIC_WITHDRAWAL_TREMORS", "NERVOUS_GUILTY_EYEDART", "FLUSHED_INTOXICATED", "SHIVERING_FREEZING"):
            score += 25.0

        # Transgressive Action
        curr_act = str(getattr(target, "current_action", "")).upper()
        if any(k in curr_act for k in ("THEFT", "TRYST", "BRAWL", "TRESPASS", "TELEMETRY_ALERT")):
            score += 40.0

        # Interpersonal Relation
        sp_obs = getattr(observer, "social_profile", {}) or {}
        spouse_id = sp_obs.get("spouse_id")
        partner_id = sp_obs.get("partner_id")
        if target.id in (spouse_id, partner_id):
            score += 20.0

        # High Material Wealth
        if float(getattr(target, "wealth", 0.0)) >= 60.0:
            score += 15.0

        return round(score, 1)

    def perceive_room_occupants_salient_budget(
        self,
        observer: Any,
        co_located_occupants: List[Any],
        context: Any,
        max_scans: Optional[int] = None,
        tick: int = 0
    ) -> List[SubjectiveImpression]:
        if max_scans is None:
            cog_cfg = SettingsRegistry.get_instance().get("cognitive_architecture")
            base_cap = int(cog_cfg.get("cognitive_architecture", {}).get("perceptual_attention", {}).get("max_visual_scan_cap", 4)) if cog_cfg else 4

            # DYNAMIC AGENT AUTONOMY: Visual scan capacity scales with observer vigilance, paranoia, & civic role
            feelings = getattr(observer, "feelings", {}) or {}
            vigilance = float(feelings.get("vigilance", 0.0)) / 100.0
            suspicion = float(feelings.get("suspicion", 0.0)) / 100.0
            is_security = getattr(observer, "is_civic_role", False) or (hasattr(observer, "has_capability") and observer.has_capability("SECURITY"))

            vig_bonus = int(vigilance * 3.0) + int(suspicion * 2.0)
            role_bonus = 2 if is_security else 0
            max_scans = max(2, min(8, base_cap + vig_bonus + role_bonus))
        """
        Selective Visual Attention Budgeting:
        Ranks co-located room occupants by attentional salience and processes full visual perception
        for the top max_scans targets, preventing cognitive overload in crowded rooms.
        """
        if not co_located_occupants:
            return []

        candidates = []
        kin_eng = context.get_service("spatial_kinematics_engine") if context and hasattr(context, "get_service") else None

        for target in co_located_occupants:
            if target.id == observer.id or not getattr(target, "is_alive", True):
                continue

            # Check Line-of-Sight if kinematics engine is available
            has_los = True
            if kin_eng and hasattr(kin_eng, "get_transform"):
                t_obs = kin_eng.get_transform(observer.id, observer.location_id)
                t_tar = kin_eng.get_transform(target.id, target.location_id)
                los_res = kin_eng.calculate_line_of_sight(
                    t_obs.position_m,
                    t_tar.position_m,
                    observer_heading_deg=t_obs.heading_deg,
                    room_id=observer.location_id,
                    context=context
                )
                has_los = los_res.get("has_line_of_sight", True)

            if has_los:
                salience = self.calculate_attentional_salience(observer, target, context)
                candidates.append((salience, target))

        # Sort by salience descending
        candidates.sort(key=lambda x: x[0], reverse=True)

        scanned_impressions = []
        for idx, (sal, target) in enumerate(candidates):
            if idx < max_scans:
                imp = self.observe_target_in_environment(observer, target, co_located_occupants, context, tick=tick)
                scanned_impressions.append(imp)
            else:
                # Background peripheral awareness
                imp = self.get_impression(observer.id, target.id)
                if "IN_PERIPHERAL_VISION" not in imp.perceived_tags:
                    imp.perceived_tags.append("IN_PERIPHERAL_VISION")

        return scanned_impressions

    def log_witness_forensic_clue_atom(
        self,
        observer: Any,
        target: Any,
        action_name: str,
        context: Any,
        tick: int = 0
    ) -> Optional[Any]:
        """
        Logs an explicit physical forensic clue atom in EpistemicEngine when an observer witnesses a transgressive act.
        """
        if not context or not hasattr(context, "get_service"):
            return None

        ep_eng = context.get_service("epistemic_engine")
        if not ep_eng or not hasattr(ep_eng, "impart_knowledge"):
            return None

        from src.society.epistemic_engine import EpistemicAtom, EpistemicStatus, VisibilityTier, CarrierType
        import uuid

        atom_id = f"clue_{uuid.uuid4().hex[:8]}"
        pheno = getattr(target, "phenotype_id", "Unknown")
        attire = getattr(target, "attire_style_id", "Unknown")
        stains = getattr(target, "work_stains", [])

        atom = EpistemicAtom(
            atom_id=atom_id,
            title=f"Forensic Witness Clue: {action_name} at {target.location_id}",
            content=f"Observer {observer.name} directly witnessed {target.name} ({pheno}, wearing {attire}, stains: {stains}) committing {action_name} at {target.location_id}.",
            status=EpistemicStatus.FACT,
            visibility=VisibilityTier.CONFIDENTIAL,
            carrier_type=CarrierType.PHYSICAL_CLUE,
            subject_id=target.id,
            actor_id=observer.id,
            location_id=target.location_id,
            credibility=1.0,
            created_tick=tick,
            tags=["FORENSIC_CLUE", action_name, pheno, attire],
            payload={
                "suspect_id": target.id,
                "suspect_name": target.name,
                "witness_id": observer.id,
                "action_name": action_name,
                "phenotype_id": pheno,
                "attire_style_id": attire,
                "work_stains": stains,
                "location_id": target.location_id
            }
        )

        trace = ep_eng.impart_knowledge(observer, atom, current_tick=tick, salience=1.0, context=context)
        return trace