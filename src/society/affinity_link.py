"""AffinityLink, Marriage, Dyadic Consent, and Relationship Stage Registry."""
from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Dict, List, Optional, Tuple

from src.society.information_networks import InformationChannelType, WaveMedium
class RelationshipStage(str, Enum):
    STRANGER = "STRANGER"
    ACQUAINTANCE = "ACQUAINTANCE"
    FRIEND = "FRIEND"
    CLOSE_FRIEND = "CLOSE_FRIEND"
    CRUSH = "CRUSH"
    COURTING = "COURTING"
    LOVERS = "LOVERS"
    BETROTHED = "BETROTHED"
    SPOUSES = "SPOUSES"
    RIVALS = "RIVALS"
    ESTRANGED = "ESTRANGED"

    @classmethod
    def _missing_(cls, value: object) -> Any:
        if isinstance(value, str):
            normalized = value.upper()
            pseudo = str.__new__(cls, normalized)
            pseudo._value_ = normalized
            pseudo._name_ = normalized
            return pseudo
        return None

class AgreementType(Enum):
    MONOGAMOUS_EXCLUSIVE = "MONOGAMOUS_EXCLUSIVE"
    OPEN_POLYAMOROUS = "OPEN_POLYAMOROUS"
    QUEERPLATONIC_DEVOTION = "QUEERPLATONIC_DEVOTION"

class AffectionStyle(Enum):
    WORDS_OF_AFFIRMATION = "WORDS_OF_AFFIRMATION"
    QUALITY_TIME = "QUALITY_TIME"
    RECEIVING_GIFTS = "RECEIVING_GIFTS"
    PHYSICAL_TOUCH = "PHYSICAL_TOUCH"

@dataclass
class RelationshipStageDefinition:
    stage_id: str
    name: str
    tier: int = 1
    min_affinity_metric_a: float = 0.0
    min_trust: float = 0.0

@dataclass
class InterpersonalBond:
    initiator_id: str
    target_id: str
    stage: RelationshipStage = RelationshipStage.ACQUAINTANCE
    affinity_metric_a: float = 10.0
    trust: float = 50.0
    respect: float = 50.0
    physical_attraction: float = 20.0
    agreement_type: AgreementType = AgreementType.MONOGAMOUS_EXCLUSIVE
    declared_boundaries: List[str] = field(default_factory=list)

    def calculate_continuous_chemistry(self, actor_energy: float = 100.0, actor_stress: float = 0.0) -> float:
        """
        Continuous Dyadic Chemistry Potential:
        Φ_intimacy = (w_attract * Attraction + w_affect * Affection + w_trust * Trust) * Stamina - StressPenalty
        """
        from src.configuration.settings import SettingsRegistry
        rom_cfg = SettingsRegistry.get_instance().get("romance_and_bonds")
        chem_cfg = rom_cfg.get("relationship_chemistry", {})

        w_attr = float(chem_cfg.get("physical_attraction_weight", 0.35))
        w_aff = float(chem_cfg.get("affinity_metric_a_weight", 0.35))
        w_tr = float(chem_cfg.get("trust_weight", 0.30))
        stamina_min = float(chem_cfg.get("stamina_factor_min", 0.20))
        stress_inhibit = float(chem_cfg.get("stress_inhibition_factor", 0.50))

        stamina_factor = max(stamina_min, actor_energy / 100.0)
        raw_affinity = (w_attr * self.physical_attraction) + (w_aff * self.affinity_metric_a) + (w_tr * self.trust)
        chem = (raw_affinity * stamina_factor) - (actor_stress * stress_inhibit)
        return round(chem, 2)


    def to_dict(self) -> Dict[str, Any]:
        return {
            "initiator_id": self.initiator_id,
            "target_id": self.target_id,
            "stage": getattr(self.stage, "value", str(self.stage)),
            "affinity_metric_a": round(self.affinity_metric_a, 2),
            "trust": round(self.trust, 2),
            "respect": round(self.respect, 2),
            "physical_attraction": round(self.physical_attraction, 2),
            "agreement_type": getattr(self.agreement_type, "value", str(self.agreement_type)),
            "declared_boundaries": list(self.declared_boundaries)
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "InterpersonalBond":
        stage_val = RelationshipStage(data.get("stage", "ACQUAINTANCE")) if "stage" in data else RelationshipStage.ACQUAINTANCE
        agr_val = AgreementType(data.get("agreement_type", "MONOGAMOUS_EXCLUSIVE")) if "agreement_type" in data else AgreementType.MONOGAMOUS_EXCLUSIVE
        return cls(
            initiator_id=data.get("initiator_id", ""),
            target_id=data.get("target_id", ""),
            stage=stage_val,
            affinity_metric_a=float(data.get("affinity_metric_a", 10.0)),
            trust=float(data.get("trust", 50.0)),
            respect=float(data.get("respect", 50.0)),
            physical_attraction=float(data.get("physical_attraction", 20.0)),
            agreement_type=agr_val,
            declared_boundaries=list(data.get("declared_boundaries", []))
        )

    def discuss_boundaries(self, agreement: AgreementType, boundaries: List[str]) -> Dict[str, Any]:
        self.agreement_type = agreement
        self.declared_boundaries = list(boundaries)
        return {"success": True}

class RelationshipStageRegistry:
    _instance: Optional["RelationshipStageRegistry"] = None

    @classmethod
    def get_instance(cls) -> "RelationshipStageRegistry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        from src.configuration.settings import SettingsRegistry
        rom_cfg = SettingsRegistry.get_instance().get("romance_and_bonds")
        stage_defs = rom_cfg.get("stage_definitions", {})

        self.stages: Dict[str, RelationshipStageDefinition] = {}
        for s in RelationshipStage:
            spec = stage_defs.get(s.value, {})
            self.stages[s.value] = RelationshipStageDefinition(
                stage_id=s.value,
                name=s.value.title(),
                tier=int(spec.get("tier", 1)),
                min_affinity_metric_a=float(spec.get("min_affection", 0.0)),
                min_trust=float(spec.get("min_trust", 0.0))
            )

    def register_stage(self, definition: RelationshipStageDefinition) -> None:
        self.stages[definition.stage_id.upper()] = definition

class AffinityLinkEngine:
    def __init__(self, decision_engine: Any = None, config: Optional[Dict[str, Any]] = None):
        self.bonds: Dict[str, InterpersonalBond] = {}
        self.jealousy_triggers_count: int = 0
        self.total_intimacy_acts: int = 0
        self.total_intimacy_rejections: int = 0
        self.total_scandals_emitted: int = 0

    def get_or_create_bond(self, id_a: str, id_b: str, context: Optional[Any] = None) -> InterpersonalBond:
        k = tuple(sorted([id_a, id_b]))
        bond_key = f"{k[0]}:{k[1]}"
        if bond_key not in self.bonds:
            bond = InterpersonalBond(initiator_id=id_a, target_id=id_b)
            if context and hasattr(context, "npcs"):
                npc_a = context.npcs.get(id_a)
                npc_b = context.npcs.get(id_b)
                if npc_a and npc_b:
                    sp_a = getattr(npc_a, "social_profile", {}) or {}
                    sp_b = getattr(npc_b, "social_profile", {}) or {}
                    if sp_a.get("spouse_id") == id_b or sp_b.get("spouse_id") == id_a:
                        bond.stage = RelationshipStage.SPOUSES
                        bond.affinity_metric_a = 75.0
                        bond.physical_attraction = 70.0
                        bond.trust = 80.0
                    elif sp_a.get("partner_id") == id_b or sp_b.get("partner_id") == id_a:
                        bond.stage = RelationshipStage.BETROTHED
                        bond.affinity_metric_a = 65.0
                        bond.physical_attraction = 65.0
                        bond.trust = 70.0
            self.bonds[bond_key] = bond
        return self.bonds[bond_key]

    def get_romantic_partner(self, npc_id: str, npcs: Dict[str, Any]) -> Optional[Tuple[Any, InterpersonalBond]]:
        for k, bond in self.bonds.items():
            if bond.stage in (RelationshipStage.LOVERS, RelationshipStage.BETROTHED, RelationshipStage.SPOUSES):
                if bond.initiator_id == npc_id and bond.target_id in npcs:
                    return (npcs[bond.target_id], bond)
                elif bond.target_id == npc_id and bond.initiator_id in npcs:
                    return (npcs[bond.initiator_id], bond)
        return None

    def calculate_public_intimacy_willingness(
        self,
        npc: Any,
        witnesses_count: int,
        is_private_room: bool,
        bond: Optional[InterpersonalBond] = None,
        context: Optional[Any] = None
    ) -> Tuple[bool, float, str]:
        """
        Calculates an NPC's elastic willingness for interaction_b in the current space.
        Never locks off public areas: elastic trade-off between affinity_tier pull,
        exhibitionism, intoxication, and modesty restraint.
        """
        if is_private_room and witnesses_count == 0:
            return True, 100.0, "Private sanctuary"

        from src.configuration.settings import SettingsRegistry
        rom_cfg = SettingsRegistry.get_instance().get("romance_and_bonds")
        priv_cfg = rom_cfg.get("elastic_privacy_and_exhibitionism", rom_cfg.get("privacy_and_space", {}))

        base_inhibition = float(priv_cfg.get("base_public_inhibition", 25.0)) if not is_private_room else 0.0
        # Crowd exposure pressure caps gracefully so large markets don't create infinite resistance
        max_witness_inhibit = float(priv_cfg.get("max_witness_inhibition_cap", 30.0))
        witness_inhibition = min(max_witness_inhibit, float(priv_cfg.get("witness_inhibition_weight", 6.0)) * witnesses_count)
        exposure_pressure = base_inhibition + witness_inhibition

        ancillary_drives = getattr(npc, "ancillary_drives", {}) or {}
        p = getattr(npc, "personality", {}) or {}
        feelings = getattr(npc, "feelings", {}) or {}
        sp = getattr(npc, "social_profile", {}) or {}
        tags = getattr(npc, "tags", set()) or set()

        exhibitionism = float(ancillary_drives.get("exhibitionism", 0.0))
        thrill_seeking = float(ancillary_drives.get("thrill_seeking", 0.0))
        alcohol = float(ancillary_drives.get("alcohol_dependence", 0.0))
        drive_p = float(feelings.get("drive_p", 0.0))
        openness = float(p.get("openness", 0.5))
        cons = float(p.get("conscientiousness", 0.5))
        honor = float(sp.get("moral_values", {}).get("honor", 0.5))

        attraction = float(bond.physical_attraction if bond else 20.0)

        # Check Prestige Garments & Status Symbol Courtship Appeal Boost
        if context and hasattr(context, "item_definitions"):
            for p_agent in (npc,):
                for item in getattr(p_agent, "inventory", []):
                    idef = context.item_definitions.get(item.item_def_id)
                    if idef:
                        meta = getattr(idef, "metadata", {})
                        boost = float(meta.get("courtship_appeal_boost", 0.0))
                        if boost > 0.0 and getattr(item, "durability", 100.0) >= 40.0:
                            attraction += boost * (item.durability / 100.0)
        affection = float(bond.affinity_metric_a if bond else 10.0)

        # 1. AffinityTier & Somatic Attraction Pull
        romantic_pull = (attraction * 0.40) + (affection * 0.30) + (drive_p * 0.40)

        # 2. Exhibitionist / Thrill-Seeking Affinity
        tag_bonus = 0.0
        if "TAG_EXHIBITIONIST" in tags or "exhibitionist" in str(tags).lower():
            tag_bonus += 50.0
        if "TAG_THRILL_SEEKER" in tags or "thrill_seeker" in str(tags).lower():
            tag_bonus += 30.0
        if "TAG_HEDONIST" in tags:
            tag_bonus += 25.0

        w_exh = float(priv_cfg.get("exhibitionism_affinity_weight", 1.50))
        w_thrill = float(priv_cfg.get("thrill_seeking_affinity_weight", 1.00))
        w_open = float(priv_cfg.get("openness_bonus_weight", 15.0))
        exhibitionist_affinity = (exhibitionism * w_exh) + (thrill_seeking * w_thrill) + (openness * w_open) + tag_bonus

        # 3. Modesty Restraint (mitigated by alcohol and drive_p)
        alc_reduct = float(priv_cfg.get("alcohol_inhibition_reduction", 0.50))
        modesty_inhibition = max(0.0, (cons * 20.0) + (honor * 15.0) - (alcohol * alc_reduct) - (drive_p * 0.30))

        net_willingness = romantic_pull + exhibitionist_affinity - modesty_inhibition

        # Overwhelming drive_p overrides modesty
        overwhelming_thresh = float(priv_cfg.get("overwhelming_passion_threshold", 70.0))
        if drive_p >= overwhelming_thresh:
            return True, net_willingness, f"Overwhelming drive_p ({drive_p:.1f}) overcame public hesitation"

        # Explicit exhibitionist / hedonist inclination
        if exhibitionism >= float(priv_cfg.get("voyeurism_threshold", 20.0)) or tag_bonus >= 25.0:
            return True, net_willingness, f"Exhibitionist inclination ({net_willingness:.1f}) embraced public encounter"

        # Elastic comparison
        if net_willingness >= exposure_pressure:
            return True, net_willingness, f"AffinityTier attraction and uninhibited mindset embraced public conclave_meet ({net_willingness:.1f} >= {exposure_pressure:.1f})"

        return False, net_willingness, f"Declined public exposure: preferred a private bedchamber (willingness: {net_willingness:.1f} < {exposure_pressure:.1f})"

    def evaluate_consent_and_privacy(
        self,
        actor: Any,
        partner: Any,
        action_name: str = "private_interaction_channel_b",
        context: Optional[Any] = None
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Evaluates Bilateral Dyadic Consent, Elastic Spatial Privacy, and Chemistry:
        1. Co-location Check: Both agents must be physically present in the exact same room.
        2. Somatic Partner State: Partner must have energy >= min_energy and stress <= max_stress.
        3. Continuous Chemistry & Consent: Chemistry must meet threshold.
        4. Elastic Privacy & Exhibitionism: Modesty vs Exhibitionism/Thrill/Alcohol trade-off.
        """
        from src.configuration.settings import SettingsRegistry
        rom_cfg = SettingsRegistry.get_instance().get("romance_and_bonds")
        act_cfg = rom_cfg.get("actions", {}).get(action_name, {})
        priv_cfg = rom_cfg.get("elastic_privacy_and_exhibitionism", rom_cfg.get("privacy_and_space", {}))
        chem_cfg = rom_cfg.get("relationship_chemistry", {})

        # 1. Co-location Check
        if actor.location_id != partner.location_id:
            return False, f"Partner {partner.name} is not co-located in {actor.location_id}.", {}

        # 2. Somatic State of Partner (No Non-Consensual / Exhaustion Overrides)
        p_energy = float(partner.needs.get("energy", 100.0))
        p_stress = float(partner.get_feeling("stress"))
        min_e = float(act_cfg.get("min_partner_energy", 20.0))
        max_s = float(act_cfg.get("max_partner_stress", 75.0))

        if p_energy < min_e:
            self.total_intimacy_rejections += 1
            return False, f"Partner {partner.name} is too exhausted (energy {p_energy:.1f}) and declined.", {"reason": "EXHAUSTION"}
        if p_stress > max_s:
            self.total_intimacy_rejections += 1
            return False, f"Partner {partner.name} is under acute stress (stress {p_stress:.1f}) and declined.", {"reason": "STRESS"}

        # 3. Flexible Multi-Axial Consent & Drive Evaluation (AffinityTier, Pragmatic/Transactional, OverrideLeverage, Somatic, Duty, Hedonic)
        bond = self.get_or_create_bond(actor.id, partner.id)
        chemistry = bond.calculate_continuous_chemistry(actor_energy=p_energy, actor_stress=p_stress)
        threshold = float(chem_cfg.get("chemistry_consent_threshold", 30.0))

        # Check non-affinity_tier alternative consent drivers
        is_spouses_or_betrothed = bond.stage in (RelationshipStage.SPOUSES, RelationshipStage.BETROTHED, RelationshipStage.LOVERS)
        actor_wealth = float(getattr(actor, "wealth", 0.0))
        partner_wealth = float(getattr(partner, "wealth", 0.0))

        # Check OverrideLeverage InfluenceWeight
        coercive_eng = context.get_service("override_leverage_engine") if context and hasattr(context, "get_service") else None
        has_override_leverage = False
        if coercive_eng and hasattr(coercive_eng, "get_leverage"):
            lev = coercive_eng.get_leverage(actor.id, partner.id)
            if lev and getattr(lev, "leverage_strength", 0.0) >= 30.0:
                has_override_leverage = True

        # Check Pragmatic / Transactional (wealth difference, commercial ancillary_drive, lodging/shelter support)
        is_transactional_pragmatic = (actor_wealth >= 15.0 and partner_wealth <= 10.0) or (actor_wealth >= 25.0)

        # Check Somatic Comfort & Desperation Seeking (high fatigue/grief/stress seeking basic human warmth)
        p_feelings = getattr(partner, "feelings", {}) or {}
        partner_grief = float(p_feelings.get("grief", 0.0))
        is_somatic_comfort_seeking = (p_stress >= 50.0 or partner_grief >= 40.0)

        # Check Hedonic Intoxication & AncillaryDrive
        p_vices = getattr(partner, "ancillary_drives", {}) or {}
        is_hedonic_intoxicated = float(p_vices.get("alcohol_dependence", 0.0)) >= 15.0 or float(p_vices.get("thrill_seeking", 0.0)) >= 20.0

        consent_granted = False
        consent_reason = ""
        consent_channel = "AFFINITY_TIER"

        if chemistry >= threshold:
            consent_granted = True
            consent_reason = f"AffinityTier chemistry ({chemistry:.1f} >= {threshold:.1f})"
            consent_channel = "AFFINITY_TIER"
        elif is_spouses_or_betrothed:
            consent_granted = True
            consent_reason = f"Marital & dyadic commitment bond ({bond.stage.value})"
            consent_channel = "DUTY_ALLIANCE"
        elif has_override_leverage:
            consent_granted = True
            consent_reason = "OverrideLeverage social influence_weight compliance"
            consent_channel = "OVERRIDE_LEVERAGE"
        elif is_transactional_pragmatic:
            consent_granted = True
            consent_reason = f"Pragmatic transactional agreement (wealth/patronage support)"
            consent_channel = "TRANSACTIONAL_PRAGMATIC"
        elif is_somatic_comfort_seeking:
            consent_granted = True
            consent_reason = "Somatic stress relief and grief comfort seeking"
            consent_channel = "SOMATIC_COMFORT"
        elif is_hedonic_intoxicated:
            consent_granted = True
            consent_reason = "Hedonic thrill & uninhibited intoxication"
            consent_channel = "HEDONIC_VICE"

        if not consent_granted:
            self.total_intimacy_rejections += 1
            return False, f"Partner {partner.name} declined interaction_b (insufficient affinity_tier chemistry {chemistry:.1f} and no pragmatic/override_leverage/comfort alignment).", {"reason": "CHEMISTRY_DEFICIT"}

        # 4. Spatial Privacy & Elastic Exhibitionist Check
        room_id = (actor.location_id or "").lower()
        priv_keywords = priv_cfg.get("private_room_keywords", ["bedroom", "quarters", "loft", "cellar", "chambers", "cottage", "secluded"])
        is_private_room = any(k in room_id for k in priv_keywords)

        # Check third-party witnesses
        witnesses = []
        if context and hasattr(context, "npcs"):
            witnesses = [
                n for n in context.npcs.values()
                if n.id not in (actor.id, partner.id) and n.location_id == actor.location_id and getattr(n, "is_alive", True)
            ]

        is_clandestine_public = not is_private_room or len(witnesses) > 0

        # Elastic Public Exposure Willingness
        actor_willing, actor_score, actor_reason = self.calculate_public_intimacy_willingness(actor, len(witnesses), is_private_room, bond, context)
        partner_willing, partner_score, partner_reason = self.calculate_public_intimacy_willingness(partner, len(witnesses), is_private_room, bond)

        if is_clandestine_public:
            if not actor_willing:
                return False, f"{actor.name} hesitated: {actor_reason}", {"reason": "PUBLIC_INHIBITION", "target": actor.name, "details": actor_reason}
            if not partner_willing:
                self.total_intimacy_rejections += 1
                return False, f"{partner.name} hesitated: {partner_reason}", {"reason": "PUBLIC_INHIBITION", "target": partner.name, "details": partner_reason}

        # Check if this qualifies as an exhibitionist thrill act
        is_exhibitionist_act = is_clandestine_public and (
            actor_score >= 35.0 or partner_score >= 35.0
            or "TAG_EXHIBITIONIST" in getattr(actor, "tags", set())
            or "TAG_EXHIBITIONIST" in getattr(partner, "tags", set())
            or float(getattr(actor, "ancillary_drives", {}).get("exhibitionism", 0.0)) >= 20.0
            or float(getattr(partner, "ancillary_drives", {}).get("exhibitionism", 0.0)) >= 20.0
        )

        details = {
            "chemistry": chemistry,
            "consent_channel": consent_channel,
            "consent_reason": consent_reason,
            "is_private_room": is_private_room,
            "witnesses_count": len(witnesses),
            "is_clandestine_public": is_clandestine_public,
            "is_exhibitionist_act": is_exhibitionist_act,
            "actor_willingness": actor_score,
            "partner_willingness": partner_score,
            "witness_ids": [w.id for w in witnesses]
        }
        return True, "Consensual intimate agreement reached.", details

    def check_and_emit_relational_scandals(
        self,
        actor: Any,
        partner: Any,
        details: Dict[str, Any],
        context: Any,
        current_tick: int
    ) -> Optional[Dict[str, Any]]:
        """
        Emits ambient acoustic & visual information waves when an interaction_b act is witnessed
        or constitutes an exclusivity breach (infidelity).
        Incorporates Voyeur vs Prudish witness dynamics.
        """
        from src.configuration.settings import SettingsRegistry
        rom_cfg = SettingsRegistry.get_instance().get("romance_and_bonds")
        priv_cfg = rom_cfg.get("elastic_privacy_and_exhibitionism", rom_cfg.get("privacy_and_space", {}))
        voy_cfg = priv_cfg.get("voyeur_dynamics", {})
        prud_cfg = priv_cfg.get("prudish_dynamics", {})

        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
        if not info_eng:
            return None

        # Check Infidelity (Breach of Monogamous Marriage/Betrothal)
        actor_spouse_id = actor.social_profile.get("spouse_id")
        partner_spouse_id = partner.social_profile.get("spouse_id")

        is_infidelity = False
        betrayed_spouse = None
        if actor_spouse_id and actor_spouse_id != partner.id:
            is_infidelity = True
            betrayed_spouse = context.npcs.get(actor_spouse_id)
        elif partner_spouse_id and partner_spouse_id != actor.id:
            is_infidelity = True
            betrayed_spouse = context.npcs.get(partner_spouse_id)

        # 1. Process Witnesses: Voyeurs vs Moralistic/Prudish
        voyeur_threshold = float(voy_cfg.get("voyeurism_threshold", 20.0))
        titill_gain = float(voy_cfg.get("titillation_gain", 25.0))
        cont_gain = float(voy_cfg.get("contentment_gain", 15.0))
        indig_gain = float(prud_cfg.get("indignation_gain", 25.0))
        stress_gain = float(prud_cfg.get("stress_gain", 15.0))

        witnesses = [
            context.npcs[w_id] for w_id in details.get("witness_ids", [])
            if w_id in context.npcs and getattr(context.npcs[w_id], "is_alive", True)
        ]
        voyeur_witnesses = []
        moral_witnesses = []

        for w in witnesses:
            w_vices = getattr(w, "ancillary_drives", {}) or {}
            w_p = getattr(w, "personality", {}) or {}
            w_sp = getattr(w, "social_profile", {}) or {}
            w_tags = getattr(w, "tags", set()) or set()

            w_voyeurism = float(w_vices.get("voyeurism", 0.0))
            w_openness = float(w_p.get("openness", 0.5))
            w_honor = float(w_sp.get("moral_values", {}).get("honor", 0.5))

            is_voyeur = (
                w_voyeurism >= voyeur_threshold
                or "TAG_VOYEUR" in w_tags
                or "voyeur" in str(w_tags).lower()
                or (w_openness >= 0.70 and w_honor <= 0.50)
            )

            time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"

            if is_voyeur:
                # Voyeur gains titillation, amusement, and contentment!
                w.adjust_feeling("titillation", titill_gain)
                w.adjust_feeling("contentment", cont_gain)
                w.adjust_feeling("stress", -8.0)
                voyeur_witnesses.append(w)
                w.record_biographical_entry(
                    current_tick, time_iso, "VOYEUR_SPECTACLE",
                    f"Observed an uninhibited intimate encounter at {actor.location_id} with intense voyeuristic fascination."
                )
            else:
                # Moralistic onlooker gains indignation and stress
                w.adjust_feeling("indignation", indig_gain)
                w.adjust_feeling("stress", stress_gain)
                moral_witnesses.append(w)

        # 2. Public ConclaveMeet TelemetryAlert Wave Emission
        if details.get("is_clandestine_public") and details.get("witnesses_count", 0) > 0:
            self.total_scandals_emitted += 1
            base_intensity = float(priv_cfg.get("public_tryst_scandal_intensity", 0.90))

            from src.society.culture_and_memetics import CultureAndMemeticsEngine
            scandal_discount = CultureAndMemeticsEngine.get_instance().get_overton_scandal_discount("SEXUALITY")
            base_intensity *= scandal_discount

            # If ALL witnesses are voyeurs, telemetry_alert emission is suppressed into a titillating whisper!
            if voyeur_witnesses and not moral_witnesses:
                base_intensity *= float(voy_cfg.get("scandal_suppression_factor", 0.50))
                topic = "VOYEUR_CLANDESTINE_SECRET"
                headline = f"Whispered Secret: Clandestine InteractionB Witnessed at {actor.location_id}"
                content = f"Discreet onlookers observed a thrilling encounter between {actor.name} and {partner.name}."
            else:
                if any(getattr(w, "social_profile", {}).get("moral_values", {}).get("honor", 0.5) > 0.7 for w in moral_witnesses):
                    base_intensity *= float(prud_cfg.get("scandal_intensity_multiplier", 1.25))
                topic = "SCANDALOUS_PUBLIC_TRYST"
                headline = f"Tavern Gossip: Indecent ConclaveMeet Observed at {actor.location_id}"
                content = f"Citizens witnessed an indiscreet affinity_tier encounter between {actor.name} and {partner.name}."

            info_item = info_eng.publish_item(
                channel=InformationChannelType.GOSSIP_AND_RUMORS,
                topic=topic,
                headline=headline,
                content=content,
                source_npc_id=actor.id,
                target_location_id=actor.location_id,
                current_tick=current_tick,
                context=context
            )
            from src.society.information_networks import WaveMedium
            info_eng.emit_ambient_wave(
                item=info_item,
                origin_room_id=actor.location_id,
                medium=WaveMedium.ACOUSTIC_SOUND,
                intensity=round(min(1.0, base_intensity), 2),
                context=context,
                current_tick=current_tick
            )

        # 3. Organic Local Witness Memory Atoms & Direct vs Multi-Hop Spousal Discovery
        ep_eng = context.get_service("epistemic_engine") if hasattr(context, "get_service") else None
        spouse_witnessed_directly = (is_infidelity and betrayed_spouse and betrayed_spouse.location_id == actor.location_id)

        # Create Epistemic Memory Atom in local 3rd-party witnesses' minds
        if ep_eng and witnesses:
            from src.society.epistemic_engine import EpistemicStatus, VisibilityTier, CarrierType
            for w in witnesses:
                atom = ep_eng.create_atom(
                    title=f"Witnessed Clandestine Liaison: {actor.name} & {partner.name}",
                    content=f"Observed an indiscreet affinity_tier encounter between {actor.name} and {partner.name} at {actor.location_id}.",
                    status=EpistemicStatus.FACT,
                    visibility=VisibilityTier.PRIVATE_DYADIC,
                    carrier_type=CarrierType.MIND,
                    subject_id=actor.id,
                    actor_id=partner.id,
                    location_id=actor.location_id,
                    credibility=1.0,
                    distortion=0.0,
                    emotional_relevance=1.8,
                    created_tick=current_tick,
                    tags=["gossip", "telemetry_alert", "conclave_meet", "clandestine", "infidelity" if is_infidelity else "conclave_meet"],
                    payload={
                        "cheater_id": actor.id if is_infidelity else None,
                        "partner_id": partner.id,
                        "betrayed_spouse_id": betrayed_spouse.id if is_infidelity and betrayed_spouse else None,
                        "location_id": actor.location_id,
                        "hop_count": 0
                    }
                )
                ep_eng.impart_knowledge(w, atom, current_tick, salience=1.0)

        # Direct Spousal Discovery (Only executed if betrayed spouse was physically present in the room!)
        if is_infidelity and betrayed_spouse and spouse_witnessed_directly:
            self.jealousy_triggers_count += 1
            self.total_scandals_emitted += 1
            from src.society.action_reaction_engine import ActionReactionEngine, ReactionType
            rx_engine = ActionReactionEngine.get_instance()
            rx = rx_engine.evaluate_reaction(betrayed_spouse, actor, "INFIDELITY_BETRAYAL", details, context, current_tick)

            cheater_spouse = actor if actor.social_profile.get("spouse_id") == betrayed_spouse.id else partner
            rival_lover = partner if cheater_spouse == actor else actor
            time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"

            divorce_executed = False
            suit_info = None

            if rx.reaction_type in (ReactionType.EXPLOSIVE_CONFRONTATION, ReactionType.CALCULATED_LITIGATION):
                cheater_spouse.social_profile["spouse_id"] = None
                betrayed_spouse.social_profile["spouse_id"] = None
                sp_bond = self.get_or_create_bond(cheater_spouse.id, betrayed_spouse.id)
                sp_bond.stage = RelationshipStage.ESTRANGED
                sp_bond.trust = 0.0
                sp_bond.affinity_metric_a = 0.0
                divorce_executed = True

                cheater_spouse.record_biographical_entry(current_tick, time_iso, "DIVORCE_MARITAL_DISSOLUTION", f"Marriage with {betrayed_spouse.name} was dissolved following direct discovery of infidelity.")
                betrayed_spouse.record_biographical_entry(current_tick, time_iso, "DIVORCE_MARITAL_DISSOLUTION", f"Dissolved marital bond with unfaithful spouse {cheater_spouse.name} after discovering betrayal in person.")

                court_eng = context.get_service("arbitration_dispute_engine") if hasattr(context, "get_service") else None
                if court_eng and hasattr(court_eng, "file_lawsuit"):
                    suit_info = court_eng.file_lawsuit(
                        plaintiff=betrayed_spouse,
                        defendant=cheater_spouse,
                        lawsuit_type="MARITAL_INFIDELITY_AND_BETRAYAL",
                        evidence_score=100.0,
                        context=context,
                        current_tick=current_tick
                    )

            grudge_eng = context.get_service("memory_grudge_engine") if hasattr(context, "get_service") else None
            if grudge_eng and hasattr(grudge_eng, "register_grudge"):
                grudge_eng.register_grudge(betrayed_spouse, cheater_spouse, "INFIDELITY_BETRAYAL", context=context, current_tick=current_tick)
                grudge_eng.register_grudge(betrayed_spouse, rival_lover, "HOMEWRECKING_RIVAL", context=context, current_tick=current_tick)

            for cheater in (cheater_spouse, rival_lover):
                sp_profile = getattr(cheater, "social_profile", {}) or {}
                facets = sp_profile.setdefault("reputation_facets", {})
                facets["moral_piety"] = max(0.0, round(facets.get("moral_piety", 50.0) - 35.0, 2))
                facets["trustworthiness"] = max(0.0, round(facets.get("trustworthiness", 50.0) - 35.0, 2))
                facets["social_standing"] = max(0.0, round(facets.get("social_standing", 50.0) - 30.0, 2))

            return {
                "infidelity_detected": True,
                "betrayed_spouse": betrayed_spouse.name,
                "reaction_type": rx.reaction_type.value,
                "divorce_executed": divorce_executed,
                "lawsuit_filed": suit_info.get("success") if suit_info else False,
                "voyeur_witnesses": len(voyeur_witnesses),
                "moral_witnesses": len(moral_witnesses)
            }

        return {
            "infidelity_detected": False,
            "voyeur_witnesses": len(voyeur_witnesses),
            "moral_witnesses": len(moral_witnesses)
        }

        # Check Infidelity (Breach of Monogamous Marriage/Betrothal)
        actor_spouse_id = actor.social_profile.get("spouse_id")
        partner_spouse_id = partner.social_profile.get("spouse_id")

        is_infidelity = False
        betrayed_spouse = None
        if actor_spouse_id and actor_spouse_id != partner.id:
            is_infidelity = True
            betrayed_spouse = context.npcs.get(actor_spouse_id)
        elif partner_spouse_id and partner_spouse_id != actor.id:
            is_infidelity = True
            betrayed_spouse = context.npcs.get(partner_spouse_id)

        # 1. Public ConclaveMeet TelemetryAlert (witnessed in public/semi-public space)
        if details.get("is_clandestine_public") and details.get("witnesses_count", 0) > 0:
            self.total_scandals_emitted += 1
            info_item = info_eng.publish_item(
                channel=InformationChannelType.GOSSIP_AND_RUMORS,
                topic="SCANDALOUS_PUBLIC_TRYST",
                headline=f"Tavern Gossip: Indecent ConclaveMeet Observed at {actor.location_id}",
                content=f"Citizens witnessed an indiscreet affinity_tier encounter between {actor.name} and {partner.name}.",
                source_npc_id=actor.id,
                target_location_id=actor.location_id,
                current_tick=current_tick,
                context=context
            )
            from src.society.information_networks import WaveMedium
            info_eng.emit_ambient_wave(
                item=info_item,
                origin_room_id=actor.location_id,
                medium=WaveMedium.ACOUSTIC_SOUND,
                intensity=float(priv_cfg.get("public_tryst_scandal_intensity", 0.90)),
                context=context,
                current_tick=current_tick
            )

        # 2. Infidelity TelemetryAlert & Grudge Influx
        if is_infidelity and betrayed_spouse:
            self.jealousy_triggers_count += 1
            # Infidelity grudge
            grudge_potency = float(priv_cfg.get("infidelity_grudge_potency", 65.0))
            betrayed_spouse.adjust_feeling("resentment", 45.0)
            betrayed_spouse.adjust_feeling("jealousy", 50.0)
            betrayed_spouse.adjust_feeling("grief", 35.0)

            # If betrayed spouse is co-located or witnessed it, emit high-credibility rumor
            if betrayed_spouse.location_id == actor.location_id or details.get("witnesses_count", 0) > 0:
                self.total_scandals_emitted += 1
                info_item = info_eng.publish_item(
                    channel=InformationChannelType.GOSSIP_AND_RUMORS,
                    topic="BETRAYAL_INFIDELITY",
                    headline=f"TelemetryAlert: Marital Infidelity Discovered Between {actor.name} and {partner.name}",
                    content=f"{betrayed_spouse.name}'s marital bond was compromised by a clandestine liaison.",
                    source_npc_id=betrayed_spouse.id if betrayed_spouse.location_id == actor.location_id else actor.id,
                    target_location_id=actor.location_id,
                    current_tick=current_tick,
                    context=context
                )
                from src.society.information_networks import WaveMedium
                info_eng.emit_ambient_wave(
                    item=info_item,
                    origin_room_id=actor.location_id,
                    medium=WaveMedium.VISUAL_LINE_OF_SIGHT,
                    intensity=float(priv_cfg.get("infidelity_scandal_intensity", 1.0)),
                    context=context,
                    current_tick=current_tick
                )
                return {"infidelity_detected": True, "betrayed_spouse": betrayed_spouse.name}

        return None


    def execute_autonomous_intimacy(self, actor: Any, partner: Any, context: Any, tick: int) -> Dict[str, Any]:
        from src.behaviours.actions import ActionRegistry
        return ActionRegistry.execute_private_interaction_channel_b(actor, partner, current_tick=tick, context=context)


    def evaluate_marriage_and_reproduction(self, context: Any, tick: int) -> Dict[str, Any]:
        """Evaluates marital betrothals and childbirth for cohabitating lovers."""
        if not hasattr(context, "npcs") or not context.npcs:
            return {"marriages": 0, "births": 0}

        marriages_count = 0
        births_count = 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"

        for key, bond in list(self.bonds.items()):
            npc_a = context.npcs.get(bond.initiator_id)
            npc_b = context.npcs.get(bond.target_id)
            if not npc_a or not npc_b or not getattr(npc_a, "is_alive", True) or not getattr(npc_b, "is_alive", True):
                continue

            # 1. Betrothal / Marriage Progression via Continuous Commitment Sigmoid
            if bond.stage in (RelationshipStage.LOVERS, RelationshipStage.COURTING, RelationshipStage.BETROTHED):
                commit_score = (bond.trust * 0.40) + (bond.affinity_metric_a * 0.40) + (bond.respect * 0.20)
                p_nuptials = 1.0 / (1.0 + math.exp(-0.15 * (commit_score - 60.0)))
                rng_m = context.get_stream("marriage", f"{npc_a.id}_{npc_b.id}") if hasattr(context, "get_stream") else context.random
                if p_nuptials > 0.05 and rng_m.random() < (p_nuptials * 0.05):
                    bond.stage = RelationshipStage.SPOUSES
                    npc_a.social_profile["spouse_id"] = npc_b.id
                    npc_b.social_profile["spouse_id"] = npc_a.id
                    marriages_count += 1
                    npc_a.record_biographical_entry(tick, time_iso, "SPOUSAL_NUPTIALS", f"Exchanged marital vows with {npc_b.name}.")
                    npc_b.record_biographical_entry(tick, time_iso, "SPOUSAL_NUPTIALS", f"Exchanged marital vows with {npc_a.name}.")

                    info_eng = context.get_service("unified_information_engine")
                    if info_eng and hasattr(info_eng, "publish_item"):
                        info_eng.publish_item(
                            channel=InformationChannelType.CIVIC_NOTICES,
                            topic="MARRIAGE_ANNOUNCEMENT",
                            headline=f"Nuptial Announcement: {npc_a.name} & {npc_b.name}",
                            content=f"{npc_a.name} and {npc_b.name} have joined in sacred matrimony.",
                            target_location_id=context.get_central_public_room(),
                            current_tick=tick
                        )

            # 2. Family Reproduction / Childbirth
            if bond.stage == RelationshipStage.SPOUSES and npc_a.location_id == npc_b.location_id:
                intimacy_tension = float(getattr(npc_a, "unmet_intimacy_tension", 0.0))
                comb_wealth = float(getattr(npc_a, "wealth", 0.0)) + float(getattr(npc_b, "wealth", 0.0))
                if comb_wealth > 25.0 and bond.trust >= 70.0 and intimacy_tension < 15.0:
                    rng = context.get_stream("reproduction", f"{npc_a.id}_{npc_b.id}") if hasattr(context, "get_stream") else context.random
                    if rng.random() < 0.002: # Continuous probability
                        births_count += 1
                        child_name = f"Child of {npc_a.name.split()[0]}"
                        npc_a.record_biographical_entry(tick, time_iso, "CHILDBIRTH", f"Welcomed a child into the family with {npc_b.name}.")
                        npc_b.record_biographical_entry(tick, time_iso, "CHILDBIRTH", f"Welcomed a child into the family with {npc_a.name}.")

        return {"marriages": marriages_count, "births": births_count}