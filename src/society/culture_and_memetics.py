"""
Memetic Diffusion, Nurture Adaptation, and Overton Window Subsystem.
Operates 100% on declarative configurations from data/settings/memes.json and data/settings/culture_and_overton.json.

Models how ideas, doctrines, sermons, and propaganda spread across citizens:
1. Ideological Memes (Sexuality, Faith, Governance, Economics, Family).
2. Persuasion Math (Speaker Authority x Relationship Trust x Trait Resonance ÷ Cognitive Friction).
3. Individual Nurture Adaptation (Dynamic shift of internal moral values, sensitivities, and action friction).
4. Community Overton Window Drift (Consensus tracking, mainstream cultural shifts, and telemetry_alert/guilt discounts).
"""

from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Set, Tuple

from src.configuration.settings import SettingsRegistry


@dataclass
class IdeologicalMemeSpec:
    meme_id: str
    name: str
    domain: str
    description: str
    target_nurture_shifts: Dict[str, float] = field(default_factory=dict)
    trait_affinities: Dict[str, float] = field(default_factory=dict)
    competing_meme_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "meme_id": self.meme_id,
            "name": self.name,
            "domain": self.domain,
            "description": self.description,
            "target_nurture_shifts": self.target_nurture_shifts,
            "trait_affinities": self.trait_affinities,
            "competing_meme_ids": list(self.competing_meme_ids)
        }


@dataclass
class AgentMemeAdoption:
    npc_id: str
    meme_id: str
    acceptance_score: float = 0.0       # 0.0 to 1.0
    exposure_count: int = 0
    last_exposed_tick: int = 0
    has_adopted: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "npc_id": self.npc_id,
            "meme_id": self.meme_id,
            "acceptance_score": round(self.acceptance_score, 3),
            "exposure_count": self.exposure_count,
            "last_exposed_tick": self.last_exposed_tick,
            "has_adopted": self.has_adopted
        }


class CultureAndMemeticsEngine:
    """
    Central Memetic Diffusion, Nurture Adaptation & Overton Window Subsystem.
    Manages meme propagation, persuasion math, individual nurture drift,
    and community-wide Overton Window shifts.
    """
    _instance: Optional["CultureAndMemeticsEngine"] = None

    @classmethod
    def get_instance(cls) -> "CultureAndMemeticsEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.memes: Dict[str, IdeologicalMemeSpec] = {} # meme_id -> IdeologicalMemeSpec
        # npc_id -> { meme_id -> AgentMemeAdoption }
        self.agent_adoptions: Dict[str, Dict[str, AgentMemeAdoption]] = {}
        # npc_id -> { trait_key -> float_value }
        self.agent_nurture_profiles: Dict[str, Dict[str, float]] = {}
        # meme_id -> float_consensus (0.0 to 1.0)
        self.community_consensus: Dict[str, float] = {}
        # domain -> active_mainstream_meme_id
        self.overton_mainstream: Dict[str, str] = {}
        self.total_orations_count: int = 0
        self.total_conversions_count: int = 0
        self._load_from_settings()

    def clear(self) -> None:
        self.agent_adoptions.clear()
        self.agent_nurture_profiles.clear()
        self.community_consensus.clear()
        self.overton_mainstream.clear()
        self.total_orations_count = 0
        self.total_conversions_count = 0
        self._load_from_settings()

    def _load_from_settings(self) -> None:
        cfg = SettingsRegistry.get_instance().get("memes")
        m_defs = cfg.get("memes", {}) if cfg else {}
        self.memes.clear()

        for m_id, data in m_defs.items():
            self.memes[m_id] = IdeologicalMemeSpec(
                meme_id=m_id,
                name=data.get("name", "Ideological Meme"),
                domain=data.get("domain", "GENERAL"),
                description=data.get("description", ""),
                target_nurture_shifts=dict(data.get("target_nurture_shifts", {})),
                trait_affinities=dict(data.get("trait_affinities", {})),
                competing_meme_ids=list(data.get("competing_meme_ids", []))
            )

    def get_config(self) -> Dict[str, Any]:
        return SettingsRegistry.get_instance().get("culture_and_overton").get("culture_and_overton", {})

    def get_or_create_nurture_profile(self, npc_id: str) -> Dict[str, float]:
        """Returns or initializes default baseline nurture traits for an NPC."""
        if npc_id not in self.agent_nurture_profiles:
            self.agent_nurture_profiles[npc_id] = {
                "taboo_sexuality_friction": 1.0,
                "intimacy_openness": 1.0,
                "scandal_shame_sensitivity": 1.0,
                "piety_sensitivity": 1.0,
                "alms_generosity": 1.0,
                "populist_solidarity": 1.0,
                "cartel_resistance": 1.0,
                "commercial_ambition": 1.0,
                "guilt_sensitivity": 1.0
            }
        return self.agent_nurture_profiles[npc_id]

    def get_agent_adoption(self, npc_id: str, meme_id: str) -> AgentMemeAdoption:
        npc_dict = self.agent_adoptions.setdefault(npc_id, {})
        if meme_id not in npc_dict:
            npc_dict[meme_id] = AgentMemeAdoption(npc_id=npc_id, meme_id=meme_id)
        return npc_dict[meme_id]

    def calculate_persuasion_weight(
        self,
        speaker: Any,
        listener: Any,
        meme_id: str,
        context: Optional[Any] = None
    ) -> float:
        """
        Calculates persuasion weight (P_w):
        P_w = (SpeakerAuthority x Trust x TraitResonance x Repetition) / CognitiveFriction
        """
        meme = self.memes.get(meme_id)
        if not meme:
            return 0.10

        cfg = self.get_config()
        p_weights = cfg.get("persuasion_weights", {})
        w_auth = float(p_weights.get("speaker_authority_weight", 25.0))
        w_trust = float(p_weights.get("relationship_trust_weight", 30.0))
        w_res = float(p_weights.get("trait_resonance_weight", 25.0))
        w_rep = float(p_weights.get("repetition_reinforcement_weight", 20.0))

        # 1. Speaker Authority
        authority = 10.0
        occ_lower = (getattr(speaker, "occupation", "") or "").lower()
        if "priest" in occ_lower or "monk" in occ_lower or "clergy" in occ_lower:
            authority += float(cfg.get("oration_settings", {}).get("clergy_authority_bonus", 30.0))
        elif "mayor" in occ_lower or "magistrate" in occ_lower:
            authority += float(cfg.get("oration_settings", {}).get("mayor_authority_bonus", 25.0))

        authority += min(35.0, float(getattr(speaker, "wealth", 0.0)) * 0.20)

        # 2. Relationship Trust
        trust = 30.0
        op_eng = context.get_service("directional_opinion_engine") if (context and hasattr(context, "get_service")) else None
        if op_eng and hasattr(op_eng, "get_net_opinion"):
            trust = max(0.0, min(100.0, op_eng.get_net_opinion(listener.id, speaker.id) + 50.0))

        # 3. Trait Resonance (Big Five Fit)
        p_list = getattr(listener, "personality", {}) or {}
        resonance = 50.0
        for trait_k, aff_weight in meme.trait_affinities.items():
            trait_val = float(p_list.get(trait_k, 0.5))
            resonance += (trait_val - 0.5) * aff_weight * 100.0
        resonance = max(5.0, min(100.0, resonance))

        # 4. Repetition Count
        adoption = self.get_agent_adoption(listener.id, meme_id)
        rep_factor = min(2.0, 1.0 + (adoption.exposure_count * 0.15))

        # 5. Cognitive Friction from Competing Adopted Memes
        competing_acceptance = 0.0
        for comp_id in meme.competing_meme_ids:
            comp_adopt = self.get_agent_adoption(listener.id, comp_id)
            competing_acceptance += comp_adopt.acceptance_score

        # DYNAMIC FLUID OVERTON WINDOW FRICTION
        # Taboo friction is fluid and scales dynamically based on current community consensus!
        # If a meme currently has low community consensus (< 0.35), it encounters higher societal friction.
        # As community consensus grows (> 0.65), taboo friction dissolves and the meme becomes mainstream!
        current_consensus = self.community_consensus.get(meme_id, 0.0)
        taboo_friction = max(0.0, (0.50 - current_consensus) * 2.5)

        friction = max(0.20, 1.0 + competing_acceptance + taboo_friction)

        raw_persuasion = ((authority * w_auth / 100.0) + (trust * w_trust / 100.0) + (resonance * w_res / 100.0)) * rep_factor
        p_weight = (raw_persuasion / friction) / 250.0

        max_single = float(p_weights.get("max_single_event_persuasion", 0.35))
        return round(max(0.02, min(max_single, p_weight)), 3)

    def process_meme_exposure(
        self,
        speaker: Any,
        listener: Any,
        meme_id: str,
        context: Optional[Any] = None,
        tick: int = 0
    ) -> Dict[str, Any]:
        """
        Executes single oration or dyadic exposure to an ideological meme:
        1. Calculates persuasion weight.
        2. Increments acceptance score and exposure count.
        3. Suppresses competing memes.
        4. Nudges listener's internal nurture profile.
        """
        meme = self.memes.get(meme_id)
        if not meme:
            return {"success": False, "reason": f"Meme '{meme_id}' not found."}

        adoption = self.get_agent_adoption(listener.id, meme_id)
        p_weight = self.calculate_persuasion_weight(speaker, listener, meme_id, context=context)

        old_score = adoption.acceptance_score
        adoption.acceptance_score = min(1.0, round(old_score + p_weight, 3))
        adoption.exposure_count += 1
        adoption.last_exposed_tick = tick

        if adoption.acceptance_score >= 0.50 and not adoption.has_adopted:
            adoption.has_adopted = True
            self.total_conversions_count += 1

        # Suppress competing memes
        for comp_id in meme.competing_meme_ids:
            comp_adopt = self.get_agent_adoption(listener.id, comp_id)
            comp_adopt.acceptance_score = max(0.0, round(comp_adopt.acceptance_score - (p_weight * 0.70), 3))
            if comp_adopt.acceptance_score < 0.50:
                comp_adopt.has_adopted = False

        # Nurture Profile Adaptation (Moving Average Shift)
        cfg = self.get_config()
        n_cfg = cfg.get("nurture_drift_dynamics", {})
        min_thresh = float(n_cfg.get("min_adoption_threshold_for_nurture_shift", 0.35))

        if adoption.acceptance_score >= min_thresh:
            nurture = self.get_or_create_nurture_profile(listener.id)
            alpha = float(n_cfg.get("exponential_moving_average_alpha", 0.12))
            scale = float(n_cfg.get("nurture_shift_scale", 0.25))

            for trait_k, shift_val in meme.target_nurture_shifts.items():
                old_val = nurture.get(trait_k, 1.0)
                target_val = max(0.10, old_val + (shift_val * scale))
                nurture[trait_k] = round((1.0 - alpha) * old_val + alpha * target_val, 3)

        time_iso = context.clock.current_virtual_time_iso if (context and hasattr(context, "clock")) else ""
        if hasattr(listener, "record_biographical_entry") and p_weight >= 0.15:
            listener.record_biographical_entry(
                tick, time_iso, "MEME_EXPOSURE_ACCEPTED",
                f"Absorbed ideological discourse on '{meme.name}' from {speaker.name} (Persuasion: {p_weight:.2f}, Acceptance: {adoption.acceptance_score * 100:.1f}%)."
            )

        return {
            "success": True,
            "meme_id": meme_id,
            "persuasion_weight": p_weight,
            "new_acceptance_score": adoption.acceptance_score,
            "has_adopted": adoption.has_adopted
        }

    def calculate_meme_utility(
        self,
        speaker: Any,
        listener: Any,
        meme_id: str,
        context: Optional[Any] = None
    ) -> float:
        """
        Calculates dynamic continuous utility U(meme, speaker, listener, context):
        U = BaseAffinity + TraitResonance + ContextualModifiers - OvertonTabooFriction
        Operates 100% declaratively from data/settings/memes.json.
        """
        meme = self.memes.get(meme_id)
        if not meme:
            return -100.0

        p_speaker = getattr(speaker, "personality", {}) or {}
        p_listener = getattr(listener, "personality", {}) or {}
        sp_speaker = getattr(speaker, "social_profile", {}) or {}
        vices_speaker = getattr(speaker, "ancillary_drives", {}) or {}

        # 1. Trait Affinity Fit (Speaker & Listener)
        u_trait = 0.0
        for trait, w in meme.trait_affinities.items():
            s_val = float(p_speaker.get(trait, 0.5))
            l_val = float(p_listener.get(trait, 0.5))
            u_trait += (s_val * w * 15.0) + (l_val * w * 10.0)

        # 2. Contextual Environment & Privacy Match
        curr_room = (getattr(speaker, "location_id", "") or "").lower()
        from src.configuration.settings import SettingsRegistry
        kin_cfg = SettingsRegistry.get_instance().get("kinematics").get("kinematics", {}).get("room_categories", {})
        priv_keys = kin_cfg.get("private_rooms", ["bedroom", "loft", "cellar", "den", "secluded", "private", "chamber"])
        sacred_keys = kin_cfg.get("sacred_sanctuary", ["chapel", "church", "monastery", "sanctuary"])
        is_private = any(k in curr_room for k in priv_keys)
        is_sacred = any(k in curr_room for k in sacred_keys)
        is_intimate = (partner_id := sp_speaker.get("spouse_id")) == getattr(listener, "id", None) or sp_speaker.get("partner_id") == getattr(listener, "id", None)

        u_context = 0.0
        if meme.domain == "SEXUALITY":
            if is_private or is_intimate:
                exhibitionism = float(vices_speaker.get("exhibitionism", 0.0)) / 100.0
                u_context += 25.0 + (exhibitionism * 20.0)
            else:
                # Heavy penalty in public plazas for taboo sexuality
                u_context -= 35.0
        elif meme.domain == "FAITH" and is_sacred:
            u_context += 30.0
        elif meme.domain == "GOVERNANCE" and "town_hall" in curr_room:
            u_context += 20.0

        # 3. Dynamic Overton Window Taboo Friction
        current_consensus = self.community_consensus.get(meme_id, 0.0)
        overton_friction = 0.0
        if current_consensus < 0.35:
            # Low consensus -> taboo friction unless in private/intimate setting
            if not (is_private or is_intimate):
                overton_friction = (0.35 - current_consensus) * 60.0

        total_utility = u_trait + u_context - overton_friction
        return round(total_utility, 2)

    def select_dyadic_meme_softmax(
        self,
        speaker: Any,
        listener: Any,
        context: Optional[Any] = None
    ) -> str:
        """
        Softmax Multinomial Logit Choice Sampling over ALL registered memes in memes.json:
        Eliminates hardcoded meme arrays and early break bugs!
        """
        if not self.memes:
            return "MEME_MERCANTILE_CAPITALISM"

        import math
        candidates = list(self.memes.keys())
        utilities = [self.calculate_meme_utility(speaker, listener, m_id, context) for m_id in candidates]

        # Softmax sampling with temperature = 10.0
        temp = 10.0
        max_u = max(utilities)
        exp_vals = [math.exp(max(-10.0, min(10.0, (u - max_u) / temp))) for u in utilities]
        sum_exp = sum(exp_vals)

        probs = [e / sum_exp for e in exp_vals]

        rng = context.get_stream("memetic_choice", f"{speaker.id}_{listener.id}") if (context and hasattr(context, "get_stream")) else getattr(context, "random", None)
        roll = rng.random() if rng else 0.5

        cumul = 0.0
        for m_id, p in zip(candidates, probs):
            cumul += p
            if roll <= cumul:
                return m_id

        return candidates[0]

    def is_meme_mainstream(self, meme_id: str) -> bool:
        """Checks if a meme currently holds mainstream status in community Overton window (>= 60% consensus)."""
        return self.community_consensus.get(meme_id, 0.0) >= 0.60

    def is_meme_taboo(self, meme_id: str) -> bool:
        """Checks if a meme is currently taboo / clandestine (< 35% consensus)."""
        return self.community_consensus.get(meme_id, 0.0) < 0.35

    def update_community_overton_window(self, context: Any, tick: int = 0) -> Dict[str, Any]:
        """
        Recalculates community-wide consensus for all memes across alive NPCs:
        1. Consensus = Sum(Acceptance) / Total Population.
        2. Identifies mainstream (>= 50%) and dominant (>= 75%) cultural norms per domain.
        3. Updates community Overton Window discounts for telemetry_alert, guilt, and moral resistance.
        """
        if not context or not hasattr(context, "npcs"):
            return {"overton_updated": False}

        alive_npcs = [n for n in context.npcs.values() if getattr(n, "is_alive", True)]
        pop_count = max(1, len(alive_npcs))

        new_consensus: Dict[str, float] = {}

        # Memetic Decay for un-reinforced memes
        for n in alive_npcs:
            for m_id, adoption in list(self.agent_adoptions.get(n.id, {}).items()):
                if (tick - adoption.last_exposed_tick) >= 1440 and adoption.acceptance_score < 0.80:
                    adoption.acceptance_score = max(0.0, round(adoption.acceptance_score - 0.005, 3))
                    if adoption.acceptance_score < 0.50:
                        adoption.has_adopted = False

        for m_id in self.memes.keys():
            total_acc = sum(self.get_agent_adoption(n.id, m_id).acceptance_score for n in alive_npcs)
            new_consensus[m_id] = round(total_acc / pop_count, 3)

        self.community_consensus = new_consensus

        cfg = self.get_config()
        o_cfg = cfg.get("overton_window_dynamics", {})
        mainstream_thresh = float(o_cfg.get("mainstream_consensus_threshold", 0.50))

        new_mainstream: Dict[str, str] = {}
        for m_id, spec in self.memes.items():
            cons = new_consensus.get(m_id, 0.0)
            if cons >= mainstream_thresh:
                new_mainstream[spec.domain] = m_id

        self.overton_mainstream = new_mainstream
        return {
            "overton_updated": True,
            "community_consensus": self.community_consensus,
            "mainstream_domains": self.overton_mainstream
        }

    def get_overton_scandal_discount(self, domain: str = "SEXUALITY") -> float:
        """
        Returns dynamic telemetry_alert/shame discount multiplier based on community Overton Window consensus.
        For example, if MEME_LIBERAL_SEXUALITY consensus = 0.80, returns 0.35 (65% reduction in telemetry_alert/shame).
        """
        liberal_consensus = self.community_consensus.get("MEME_LIBERAL_SEXUALITY", 0.0)
        cfg = self.get_config()
        o_cfg = cfg.get("overton_window_dynamics", {})
        mult = float(o_cfg.get("scandal_shame_discount_multiplier", 0.65))

        if liberal_consensus <= 0.20:
            return 1.0 # Full telemetry_alert shame
        else:
            discount = max(0.20, 1.0 - (liberal_consensus * mult))
            return round(discount, 2)

    def get_overton_guilt_discount(self, domain: str = "SEXUALITY") -> float:
        """Returns dynamic guilt discount multiplier based on community Overton consensus."""
        liberal_consensus = self.community_consensus.get("MEME_LIBERAL_SEXUALITY", 0.0)
        cfg = self.get_config()
        o_cfg = cfg.get("overton_window_dynamics", {})
        mult = float(o_cfg.get("guilt_discount_multiplier", 0.60))

        if liberal_consensus <= 0.20:
            return 1.0
        else:
            discount = max(0.25, 1.0 - (liberal_consensus * mult))
            return round(discount, 2)

    def get_nurture_utility_modifier(self, npc: Any, drive_name: str) -> float:
        """Returns dynamic drive utility modifier based on NPC's internal nurture profile."""
        nurture = self.get_or_create_nurture_profile(npc.id)

        if drive_name == "socialize":
            return nurture.get("intimacy_openness", 1.0)
        elif drive_name == "piety_seeking":
            return nurture.get("piety_sensitivity", 1.0)
        elif drive_name == "vice_satisfaction":
            return 1.0 + (1.0 - nurture.get("scandal_shame_sensitivity", 1.0))
        elif drive_name == "artisan_ambition" or drive_name == "work_production":
            return nurture.get("commercial_ambition", 1.0)

        return 1.0