from src.core.tiered_storage import TieredHistoryBuffer
"""Institutional Litigation, Indigent Legal Aid Retainer & Adversarial Trials."""
from dataclasses import dataclass, field
from enum import Enum
import uuid
from typing import Any, Dict, List, Optional
from src.entities.npc import NPC

class LawsuitStatus(str, Enum):
    PENDING = "PENDING"
    CONVICTED = "CONVICTED"
    ACQUITTED = "ACQUITTED"
    DISMISSED = "DISMISSED"

    @classmethod
    def _missing_(cls, value: object) -> Any:
        if isinstance(value, str):
            normalized = value.upper()
            pseudo = str.__new__(cls, normalized)
            pseudo._value_ = normalized
            pseudo._name_ = normalized
            return pseudo
        return None

@dataclass
class LawsuitDefinition:
    lawsuit_type: str
    name: str
    category: str = "CIVIC"
    required_filing_fee_gold: float = 5.0
    evidence_threshold: float = 40.0
    guilty_fine_gold: float = 25.0
    guilty_restitution_gold: float = 0.0
    pillory_hours: int = 0
    victim_pride_restoration: float = 20.0
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "lawsuit_type": self.lawsuit_type,
            "name": self.name,
            "category": self.category,
            "required_filing_fee_gold": self.required_filing_fee_gold,
            "evidence_threshold": self.evidence_threshold,
            "guilty_fine_gold": self.guilty_fine_gold,
            "guilty_restitution_gold": self.guilty_restitution_gold,
            "pillory_hours": self.pillory_hours,
            "victim_pride_restoration": self.victim_pride_restoration,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LawsuitDefinition":
        return cls(
            lawsuit_type=data.get("lawsuit_type", data.get("id", "DISPUTE_CASE")),
            name=data.get("name", "Court DisputeCase"),
            category=data.get("category", "CIVIC"),
            required_filing_fee_gold=float(data.get("required_filing_fee_gold", 5.0)),
            evidence_threshold=float(data.get("evidence_threshold", 40.0)),
            guilty_fine_gold=float(data.get("guilty_fine_gold", 25.0)),
            guilty_restitution_gold=float(data.get("guilty_restitution_gold", 0.0)),
            pillory_hours=int(data.get("pillory_hours", 0)),
            victim_pride_restoration=float(data.get("victim_pride_restoration", 20.0)),
            description=data.get("description", ""),
        )

class LawsuitRegistry:
    _instance: Optional["LawsuitRegistry"] = None

    @classmethod
    def get_instance(cls) -> "LawsuitRegistry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.definitions: Dict[str, LawsuitDefinition] = {}
        self._load_from_settings()

    def _load_from_settings(self) -> None:
        try:
            from src.configuration.settings import SettingsRegistry
            cfg = SettingsRegistry.get_instance().get("arbitration_disputes_config")
            law_cfg = cfg.get("arbitration_disputes_config", cfg) if isinstance(cfg, dict) else {}
            lawsuit_types = law_cfg.get("lawsuit_types", {}) if isinstance(law_cfg, dict) else {}

            # Populate default fallback definitions first
            defaults = {
                "SLANDER_AND_DEFAMATION": LawsuitDefinition("SLANDER_AND_DEFAMATION", "Slander and Defamation", required_filing_fee_gold=5.0, evidence_threshold=35.0, guilty_fine_gold=25.0),
                "BREACH_OF_DOWRY_CONTRACT": LawsuitDefinition("BREACH_OF_DOWRY_CONTRACT", "Breach of Dowry Contract", required_filing_fee_gold=10.0, evidence_threshold=50.0, guilty_restitution_gold=40.0),
                "COMMERCIAL_FRAUD_OR_USURY": LawsuitDefinition("COMMERCIAL_FRAUD_OR_USURY", "Commercial Fraud or Usury", required_filing_fee_gold=8.0, evidence_threshold=45.0, guilty_fine_gold=35.0),
                "MARITAL_INFIDELITY_AND_BETRAYAL": LawsuitDefinition("MARITAL_INFIDELITY_AND_BETRAYAL", "Marital Infidelity and Betrayal", required_filing_fee_gold=6.0, evidence_threshold=40.0, guilty_fine_gold=30.0, guilty_restitution_gold=25.0),
                "HERESY_AND_ILLEGAL_ASSEMBLY": LawsuitDefinition("HERESY_AND_ILLEGAL_ASSEMBLY", "DoctrinalVariance and Illegal Assembly", required_filing_fee_gold=5.0, evidence_threshold=30.0, guilty_fine_gold=25.0),
            }
            for k, v in defaults.items():
                self.definitions[k] = v

            # Load declarative dispute_case definitions from settings and patches
            for l_type, l_data in lawsuit_types.items():
                if isinstance(l_data, dict):
                    l_type_upper = l_type.upper()
                    self.definitions[l_type_upper] = LawsuitDefinition(
                        lawsuit_type=l_type_upper,
                        name=l_data.get("name", l_type_upper.replace("_", " ").title()),
                        category=l_data.get("category", "CIVIC"),
                        required_filing_fee_gold=float(l_data.get("required_filing_fee_gold", 5.0)),
                        evidence_threshold=float(l_data.get("evidence_threshold", 40.0)),
                        guilty_fine_gold=float(l_data.get("guilty_fine_gold", 25.0)),
                        guilty_restitution_gold=float(l_data.get("guilty_restitution_gold", 0.0)),
                        pillory_hours=int(l_data.get("pillory_hours", 0)),
                        victim_pride_restoration=float(l_data.get("victim_pride_restoration", 20.0)),
                        description=l_data.get("description", "")
                    )
        except Exception as e:
            import logging
            logging.getLogger(__name__).warning(f"Error loading arbitration lawsuits configuration: {e}")

    def register_lawsuit(self, definition: LawsuitDefinition) -> None:
        self.definitions[definition.lawsuit_type.upper()] = definition

    def get_lawsuit(self, lawsuit_type: Any) -> Optional[LawsuitDefinition]:
        l_str = lawsuit_type.value if hasattr(lawsuit_type, "value") else str(lawsuit_type)
        return self.definitions.get(l_str.upper())

@dataclass
class LawsuitRecord:
    suit_id: str
    lawsuit_type: str
    plaintiff_id: str
    defendant_id: str
    evidence_score: float
    filing_fee_paid: float
    status: LawsuitStatus
    created_tick: int
    resolved_tick: Optional[int] = None
    verdict_summary: str = ""
    is_indigent_legal_aid: bool = False
    appointed_advocate_id: Optional[str] = None
    advocate_name: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        st_val = self.status.value if hasattr(self.status, "value") else str(self.status)
        return {
            "suit_id": self.suit_id,
            "lawsuit_type": self.lawsuit_type,
            "plaintiff_id": self.plaintiff_id,
            "defendant_id": self.defendant_id,
            "evidence_score": round(self.evidence_score, 1),
            "filing_fee_paid": self.filing_fee_paid,
            "status": st_val,
            "created_tick": self.created_tick,
            "resolved_tick": self.resolved_tick,
            "verdict_summary": self.verdict_summary,
            "is_indigent_legal_aid": self.is_indigent_legal_aid,
            "appointed_advocate_id": self.appointed_advocate_id,
            "advocate_name": self.advocate_name,
        }

class ArbitrationDisputeEngine:
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = dict(config or {})
        self.registry = LawsuitRegistry.get_instance()
        self.active_lawsuits: Dict[str, LawsuitRecord] = {}
        self.docket_history: TieredHistoryBuffer[LawsuitRecord] = TieredHistoryBuffer(
            domain_name="courtroom_docket",
            serializer=lambda r: r.to_dict()
        )

    def file_lawsuit(self, plaintiff: NPC, defendant: NPC, lawsuit_type: str, evidence_score: float, context: Any, current_tick: int) -> Dict[str, Any]:
        l_def = self.registry.get_lawsuit(lawsuit_type)
        fee = l_def.required_filing_fee_gold if l_def else 5.0

        # Double Jeopardy & Res Judicata Protection Check
        previous_acquittals = sum(
            1 for past in self.docket_history
            if past.defendant_id == defendant.id
            and past.lawsuit_type == lawsuit_type
            and past.status == LawsuitStatus.ACQUITTED
        )

        if previous_acquittals > 0 and evidence_score < 20.0:
            return {
                "success": False,
                "reason": f"Filing rejected under Double Jeopardy / Res Judicata protection: defendant {defendant.name} was previously acquitted of {lawsuit_type} and no new substantial evidence (evidence score {evidence_score:.1f} < 20.0) was presented."
            }

        if previous_acquittals > 0:
            fee = round(fee * (1.0 + (0.50 * previous_acquittals)), 2)


        is_indigent = False
        appointed_advocate = None
        treasury = getattr(context, "municipal_treasury", None)

        if plaintiff.wealth < fee or plaintiff.wealth < 12.0:
            advocate = context.find_npc_by_role(["notary", "clerk", "magistrate"])
            if advocate and advocate.id != defendant.id:
                is_indigent = True
                appointed_advocate = advocate
                copay = min(0.50, round(plaintiff.wealth * 0.15, 2))
                plaintiff.wealth = max(0.0, round(plaintiff.wealth - copay, 2))
                fee_paid = copay
                if treasury and hasattr(treasury, "balance") and copay > 0:
                    treasury.balance = round(treasury.balance + copay, 2)
            else:
                return {"success": False, "reason": "Insufficient wealth to cover court filing fee"}
        else:
            fee_paid = fee
            plaintiff.wealth = max(0.0, round(plaintiff.wealth - fee, 2))
            if treasury and hasattr(treasury, "balance"):
                treasury.balance = round(treasury.balance + fee, 2)

        suit_id = f"suit_{uuid.uuid4().hex[:8]}"
        rec = LawsuitRecord(
            suit_id=suit_id,
            lawsuit_type=lawsuit_type,
            plaintiff_id=plaintiff.id,
            defendant_id=defendant.id,
            evidence_score=evidence_score,
            filing_fee_paid=fee_paid,
            status=LawsuitStatus.PENDING,
            created_tick=current_tick,
            is_indigent_legal_aid=is_indigent,
            appointed_advocate_id=appointed_advocate.id if appointed_advocate else None,
            advocate_name=appointed_advocate.name if appointed_advocate else None
        )
        self.active_lawsuits[suit_id] = rec
        return {"success": True, "suit_id": suit_id, "dispute_case": rec.to_dict(), "indigent_legal_aid": is_indigent}


    def evaluate_precedent_modifier(self, lawsuit_type: str) -> float:
        """Queries historical docket verdicts to calculate Common Law Precedent threshold modifier."""
        conviction_count = 0
        total_trials = 0
        for rec in self.docket_history:
            if rec.lawsuit_type == lawsuit_type:
                total_trials += 1
                if rec.status == LawsuitStatus.CONVICTED:
                    conviction_count += 1
        if total_trials < 3:
            return 1.0  # Insufficient precedent data
        conviction_rate = conviction_count / float(total_trials)
        if conviction_rate >= 0.65:
            return 0.88  # Strong conviction precedent lowers evidence threshold
        elif conviction_rate <= 0.35:
            return 1.15  # Leniency precedent raises evidence threshold
        return 1.0

    def conduct_court_trial(self, suit_id: str, magistrate: NPC, context: Any, current_tick: int) -> Dict[str, Any]:
        rec = self.active_lawsuits.get(suit_id)
        if not rec:
            return {"success": False, "reason": "Not found"}

        plaintiff = context.npcs.get(rec.plaintiff_id)
        defendant = context.npcs.get(rec.defendant_id)

        l_def = self.registry.get_lawsuit(rec.lawsuit_type)
        base_thresh = l_def.evidence_threshold if l_def else 40.0
        precedent_mod = self.evaluate_precedent_modifier(rec.lawsuit_type)

        # Double Jeopardy CaseDismissal Resistance Modifier vs Conviction History
        prev_acquittals = sum(1 for past in self.docket_history if past.defendant_id == rec.defendant_id and past.lawsuit_type == rec.lawsuit_type and past.status == LawsuitStatus.ACQUITTED)
        prev_convictions = sum(1 for past in self.docket_history if past.defendant_id == rec.defendant_id and past.status == LawsuitStatus.CONVICTED)
        has_crim_tag = hasattr(defendant, "has_tag") and defendant.has_tag("TAG_CONVICTED_CRIMINAL")

        acquittal_resistance_mod = 1.0 + (0.40 * prev_acquittals)  # Harder to convict if previously acquitted without strong proof
        conviction_pattern_mod = max(0.50, 1.0 - (0.25 * prev_convictions) - (0.20 if has_crim_tag else 0.0))  # Lower threshold for known repeat offenders

        threshold = round(base_thresh * precedent_mod * acquittal_resistance_mod * conviction_pattern_mod, 2)

        defense_score = 0.0
        if defendant:
            d_comp = float(defendant.mental_attributes.get("composure", 50.0))
            d_honor = float(defendant.social_profile.get("moral_values", {}).get("honor", 0.5))
            defense_score += (d_comp * 0.10) + (d_honor * 8.0)

        # Check for submitted epistemic evidence atoms (investigation clues, ledgers, eyewitness facts)
        ep_eng = context.get_service("epistemic_engine") if hasattr(context, "get_service") else None
        epistemic_evidence_boost = 0.0
        submitted_evidence_titles: List[str] = []

        if ep_eng and defendant:
            from src.society.epistemic_engine import EpistemicStatus, VisibilityTier, CarrierType
            search_participants = [p for p in (plaintiff, magistrate) if p]
            for person in search_participants:
                traces = ep_eng.npc_memories.get(person.id, {})
                for trace in traces.values():
                    atom = trace.atom
                    is_relevant = (
                        atom.subject_id == defendant.id or
                        atom.actor_id == defendant.id or
                        atom.payload.get("suspect_id") == defendant.id or
                        any(tag in (rec.lawsuit_type.lower(), "crime", "evidence") for tag in atom.tags)
                    )
                    if is_relevant:
                        cred = atom.credibility * (1.0 - atom.distortion)
                        weight = 40.0 if atom.status in (EpistemicStatus.FACT, EpistemicStatus.PRESUMPTION) else 15.0
                        boost = cred * weight * trace.salience
                        epistemic_evidence_boost += boost
                        submitted_evidence_titles.append(atom.title)

        effective_evidence = max(0.0, (rec.evidence_score + epistemic_evidence_boost) - defense_score)
        is_convicted = effective_evidence >= threshold

        rec.resolved_tick = current_tick
        if is_convicted and defendant and plaintiff:
            rec.status = LawsuitStatus.CONVICTED
            defendant.criminal_probation_until_tick = current_tick + 4320
            if hasattr(defendant, "add_status_tag"):
                defendant.add_status_tag("TAG_CONVICTED_CRIMINAL")
            fine = l_def.guilty_fine_gold if l_def else 25.0
            actual_fine = round(min(fine, defendant.wealth), 2)
            defendant.wealth = round(defendant.wealth - actual_fine, 2)
            plaintiff_share = round(actual_fine * 0.7, 2)
            treasury_share = round(actual_fine - plaintiff_share, 2)
            plaintiff.wealth = round(plaintiff.wealth + plaintiff_share, 2)
            if hasattr(context, "municipal_treasury"):
                context.municipal_treasury.balance = round(context.municipal_treasury.balance + treasury_share, 2)
            rec.verdict_summary = f"Defendant {defendant.name} convicted of {rec.lawsuit_type}; paid {actual_fine:.1f}g fine."
        else:
            rec.status = LawsuitStatus.ACQUITTED
            rec.verdict_summary = f"Defendant {defendant.name if defendant else ''} acquitted of {rec.lawsuit_type} due to strong defense testimony."

        # Register verdict fact atom and publish to Town Hall notice board
        if ep_eng:
            from src.society.epistemic_engine import EpistemicStatus, VisibilityTier, CarrierType
            verdict_atom = ep_eng.create_atom(
                title=f"Court Verdict: {rec.lawsuit_type}",
                content=rec.verdict_summary,
                status=EpistemicStatus.FACT,
                visibility=VisibilityTier.PUBLIC_SETTLEMENT,
                carrier_type=CarrierType.NOTE,
                subject_id=defendant.id if defendant else None,
                actor_id=magistrate.id if magistrate else None,
                location_id=context.get_civic_room() if hasattr(context, "get_civic_room") else context.get_central_public_room(),
                emotional_relevance=1.5,
                created_tick=current_tick,
                tags=["court", "verdict", rec.lawsuit_type.lower(), rec.status.value.lower()],
                associative_keys=["trial", "court", "verdict", rec.lawsuit_type.lower()],
                payload=rec.to_dict()
            )
            public_plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"
            ep_eng.post_to_notice_board(public_plaza, verdict_atom)
            ep_eng.post_to_notice_board(context.get_civic_room() if hasattr(context, "get_civic_room") else "room_town_hall", verdict_atom)
            if hasattr(context, "spatial_graph") and "room_town_hall" in getattr(context.spatial_graph, "adj_list", {}):
                ep_eng.post_to_notice_board("room_town_hall", verdict_atom)

        self.docket_history.append(rec)
        del self.active_lawsuits[suit_id]
        return {"success": True, "verdict": rec.status.value, "summary": rec.verdict_summary, "evidence_atoms_count": len(submitted_evidence_titles)}