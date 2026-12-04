"""
Political Factions, Guild Agendas, Continuous Grievances, and Labor Strikes.
Operates 100% on declarative platforms from data/settings/factions.json.
"""
from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Set, Tuple

from src.configuration.settings import SettingsRegistry

@dataclass
class Faction:
    faction_id: str
    name: str
    agenda: str = "POPULAR_WELFARE"
    leader_id: Optional[str] = None
    leader_role: Optional[str] = None
    member_ids: List[str] = field(default_factory=list)
    eligible_occupations: List[str] = field(default_factory=list)
    favored_decrees: List[str] = field(default_factory=list)
    opposed_decrees: List[str] = field(default_factory=list)
    strike_threshold: float = 70.0
    base_influence: float = 35.0
    current_grievance: float = 0.0
    is_on_strike: bool = False
    strike_started_tick: int = 0
    platform_priorities: Optional[Any] = None
    eligible_classes: Optional[Any] = None
    min_crime_propensity: float = 0.0

    @property
    def id(self) -> str:
        return self.faction_id

    def is_npc_eligible(self, npc: Any) -> bool:
        """Determines if an NPC meets recruitment eligibility for this faction."""
        occ = (getattr(npc, "occupation", "") or "").lower()
        if not self.eligible_occupations:
            return True
        return any(k.lower() in occ for k in self.eligible_occupations)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "faction_id": self.faction_id,
            "name": self.name,
            "agenda": self.agenda,
            "leader_id": self.leader_id,
            "member_count": len(self.member_ids),
            "current_grievance": round(self.current_grievance, 2),
            "is_on_strike": self.is_on_strike,
            "strike_started_tick": self.strike_started_tick,
            "base_influence": self.base_influence
        }

class FactionPoliticalEngine:
    """
    Central Faction Political & Labor Agitation Engine.
    Tracks member grievances, evaluates labor strikes, and coordinates faction influence.
    """
    _instance: Optional["FactionPoliticalEngine"] = None

    @classmethod
    def get_instance(cls) -> "FactionPoliticalEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.factions: Dict[str, Faction] = {}
        self.total_strikes_declared: int = 0
        self.total_strikes_resolved: int = 0
        self._load_from_settings()

    def _load_from_settings(self) -> None:
        f_cfg = SettingsRegistry.get_instance().get("factions")
        factions_data = f_cfg.get("factions", {})
        for f_id, data in factions_data.items():
            is_active = bool(data.get("is_active_at_start", True))
            self.factions[f_id] = Faction(
                faction_id=f_id,
                name=data.get("name", "Faction"),
                agenda=data.get("agenda", "GENERAL_WELFARE"),
                leader_role=data.get("leader_role"),
                eligible_occupations=list(data.get("eligible_occupations", [])),
                favored_decrees=list(data.get("favored_decrees", [])),
                opposed_decrees=list(data.get("opposed_decrees", [])),
                strike_threshold=float(data.get("strike_threshold", 70.0)),
                base_influence=float(data.get("base_influence", 30.0))
            )
            setattr(self.factions[f_id], "is_active", is_active)
            setattr(self.factions[f_id], "organic_trigger", data.get("organic_formation_trigger"))

    def auto_discover_members(self, context: Any) -> None:
        """Discovers settlement NPCs and registers them into eligible factions."""
        if not hasattr(context, "npcs") or not context.npcs:
            return
        if not self.factions:
            self._load_from_settings()

        for npc in context.npcs.values():
            if not getattr(npc, "is_alive", True):
                continue
            for faction in self.factions.values():
                if faction.is_npc_eligible(npc) and npc.id not in faction.member_ids:
                    faction.member_ids.append(npc.id)
                    # Assign leader if matching leader role
                    if not faction.leader_id and faction.leader_role:
                        if faction.leader_role in (npc.occupation or "").lower():
                            faction.leader_id = npc.id

    def calculate_faction_grievance(self, faction: Faction, context: Any) -> float:
        """
        Calculates continuous faction grievance from member well-being and active decrees:
        G = (1/|M|) * sum(Resentment + (100 - Contentment)*0.4 + Poverty*0.3) + DecreeTension
        """
        if not faction.member_ids or not hasattr(context, "npcs"):
            return 0.0

        total_member_grievance = 0.0
        member_count = 0

        for m_id in faction.member_ids:
            member = context.npcs.get(m_id)
            if not member or not getattr(member, "is_alive", True):
                continue
            resentment = float(member.feelings.get("resentment", 0.0))
            contentment = float(member.feelings.get("contentment", 50.0))
            wealth = float(getattr(member, "wealth", 50.0))
            poverty_strain = max(0.0, 30.0 - wealth)

            member_g = resentment + ((100.0 - contentment) * 0.40) + (poverty_strain * 0.50)
            total_member_grievance += member_g
            member_count += 1

        base_g = (total_member_grievance / max(1, member_count)) if member_count > 0 else 0.0

        # Opposed decree tension
        decree_eng = context.get_service("municipal_decree_engine")
        decree_tension = 0.0
        if decree_eng and hasattr(decree_eng, "active_decrees"):
            for d_id in decree_eng.active_decrees:
                if d_id in faction.opposed_decrees:
                    decree_tension += 15.0

        # Continuous Supply Chain Scarcity Index (S_i(t))
        sc_eng = context.get_service("supply_chain_engine") if hasattr(context, "get_service") else None
        scarcity_tension = 0.0
        if sc_eng and hasattr(sc_eng, "commodity_stocks"):
            safety_reserves = {"food_bread": 20.0, "firewood": 30.0, "iron_tools": 10.0, "raw_wheat": 25.0, "flour": 15.0}
            for item_id, target_reserve in safety_reserves.items():
                curr_stock = sc_eng.get_stock_level(item_id)
                if curr_stock < target_reserve:
                    deficit_ratio = (target_reserve - curr_stock) / max(0.1, target_reserve)
                    market_p = sc_eng.calculate_market_price(item_id)
                    price_mult = max(1.0, market_p / 1.20)
                    s_index = math.pow(deficit_ratio, 1.5) * price_mult * 8.0
                    scarcity_tension += s_index

                # Merchant Guild Cartel Price Fixing Tension
        cartel_tension = 0.0
        if sc_eng and hasattr(sc_eng, "cartel_price_floors") and sc_eng.cartel_price_floors:
            cartel_tension += 25.0
            # Route price floor perception through ActionReactionEngine for commoner NPCs
            if context and hasattr(context, "npcs"):
                from src.society.action_reaction_engine import ActionReactionEngine
                rx_eng = ActionReactionEngine.get_instance()
                for npc in context.npcs.values():
                    if getattr(npc, "is_alive", True) and float(getattr(npc, "wealth", 0.0)) < 25.0:
                        npc.adjust_feeling("indignation", 1.5)
                        npc.adjust_feeling("stress", 1.0)
            if faction.agenda in ("AGRARIAN_PROTECTIONISM", "MORAL_ORTHODOXY_AND_RELIEF", "POPULAR_WELFARE", "LABOR_GUILD", "GENERAL_WELFARE"):
                cartel_tension += 20.0

        final_grievance = round(base_g + decree_tension + scarcity_tension + cartel_tension, 2)
        faction.current_grievance = final_grievance
        return final_grievance

    def evaluate_daily_faction_agitation(
        self,
        factions: Dict[str, Faction],
        npcs: Dict[str, Any],
        context: Any,
        tick: int
    ) -> List[Dict[str, Any]]:
        """
        Evaluates daily faction grievances and triggers/resolves labor strikes.
        """
        self.auto_discover_members(context)
        strike_events = []
        info_eng = context.get_service("unified_information_engine")
        public_plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"

        for faction in (factions or self.factions).values():
            grievance = self.calculate_faction_grievance(faction, context)

            # 1. Strike Trigger (Grievance exceeds strike threshold)
            if grievance >= faction.strike_threshold and not faction.is_on_strike:
                faction.is_on_strike = True
                faction.strike_started_tick = tick
                self.total_strikes_declared += 1

                event_desc = f"{faction.name} declared a general labor strike over economic and regulatory grievances (grievance: {grievance:.1f})."
                # Emergency Legislative Petition: High grievance triggers an emergency town council petition (with 3-day cooldown)
                decree_eng = context.get_service("municipal_decree_engine") if hasattr(context, "get_service") else None
                if decree_eng and hasattr(decree_eng, "convene_town_council") and grievance >= 70.0:
                    last_emergency_tick = getattr(decree_eng, "_last_emergency_council_tick", -9999)
                    if (tick - last_emergency_tick >= 4320) or last_emergency_tick == -9999:
                        setattr(decree_eng, "_emergency_council_requested", True)
                        setattr(decree_eng, "_last_emergency_council_tick", tick)
                strike_events.append({"action": "STRIKE_DECLARED", "faction_id": faction.id, "grievance": grievance})

                if info_eng:
                    info_eng.publish_item(
                        channel="CIVIC_NOTICES",
                        topic="LABOR_STRIKE_DECLARED",
                        headline=f"Municipal Crisis: {faction.name} Enters Labor Strike",
                        content=event_desc,
                        target_location_id=public_plaza,
                        current_tick=tick,
                        custom_duration=7200
                    )

            # 2. Strike Resolution (Grievance drops below threshold buffer)
            elif faction.is_on_strike and grievance < (faction.strike_threshold - 10.0):
                faction.is_on_strike = False
                self.total_strikes_resolved += 1

                event_desc = f"{faction.name} resolved its labor strike as member contentment recovered (grievance: {grievance:.1f})."
                strike_events.append({"action": "STRIKE_RESOLVED", "faction_id": faction.id, "grievance": grievance})

                if info_eng:
                    info_eng.publish_item(
                        channel="CIVIC_NOTICES",
                        topic="LABOR_STRIKE_RESOLVED",
                        headline=f"Civic Notice: {faction.name} Resumes Labor Operations",
                        content=event_desc,
                        target_location_id=public_plaza,
                        current_tick=tick,
                        custom_duration=4320
                    )

        return strike_events

    def process_daily_grievance_decay(self, factions: Dict[str, Faction]) -> None:
        """Applies passive daily relaxation of political grievance."""
        for faction in (factions or self.factions).values():
            if faction.current_grievance > 0.0:
                faction.current_grievance = max(0.0, round(faction.current_grievance - 0.50, 2))

    def is_member_on_strike(self, npc: Any) -> bool:
        """Returns True if the citizen belongs to an active striking faction."""
        for faction in self.factions.values():
            if faction.is_on_strike and npc.id in faction.member_ids:
                return True
        return False


    def evaluate_faction_grievances_and_protests(self, context: Any, current_tick: int) -> Dict[str, Any]:
        """Evaluates political grievances; triggers plaza protests and council petitions when grievances flare."""
        if not hasattr(self, "factions") or not self.factions:
            return {"protests": 0}

        protests_count = 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
        plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"

        for f_id, faction in self.factions.items():
            grievance = float(getattr(faction, "grievance_level", 0.0))
            if grievance >= 65.0:
                protests_count += 1
                f_name = getattr(faction, "name", f_id)
                info_eng = context.get_service("unified_information_engine")
                if info_eng and hasattr(info_eng, "publish_item"):
                    from src.society.information_networks import InformationChannelType
                    info_eng.publish_item(
                        channel=InformationChannelType.CIVIC_NOTICES,
                        topic="POLITICAL_PROTEST_RALLY",
                        headline=f"Civic Protest: {f_name} Assembles in Village Square",
                        content=f"Members of {f_name} assemble at {plaza} demanding economic reforms and lower market tariffs (Grievance: {grievance:.1f}).",
                        target_location_id=plaza,
                        current_tick=current_tick
                    )
        return {"protests": protests_count}
    def evaluate_organic_faction_formation(self, context: Any, current_tick: int) -> List[str]:
        formed_factions = []
        if not hasattr(context, "npcs") or not context.npcs:
            return formed_factions

        laborers = [n for n in context.npcs.values() if (getattr(n, "occupation", "") or "").lower() in ("laborer", "commoner", "apprentice")]
        if not laborers:
            return formed_factions

        poor_laborers = [n for n in laborers if float(getattr(n, "wealth", 0.0)) < 5.0]
        poverty_ratio = len(poor_laborers) / float(len(laborers))

        for f_id, faction in self.factions.items():
            if getattr(faction, "is_active", True):
                continue
            trigger = getattr(faction, "organic_trigger", None)
            if trigger and isinstance(trigger, dict):
                p_thresh = float(trigger.get("poverty_laborer_ratio_threshold", 0.35))
                if poverty_ratio >= p_thresh or faction.current_grievance >= float(trigger.get("laborer_grievance_threshold", 40.0)):
                    setattr(faction, "is_active", True)
                    formed_factions.append(f_id)

                    info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
                    if info_eng and hasattr(info_eng, "publish_official_notice"):
                        info_eng.publish_official_notice(
                            headline=f"Organic Faction Formation: {faction.name}",
                            content=f"{faction.name} formed organically among commoners due to deteriorating labor conditions ({poverty_ratio*100:.1f}% poverty ratio).",
                            category="CIVIC_NOTICE",
                            room_id=context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square",
                            tick=current_tick
                        )
        return formed_factions
