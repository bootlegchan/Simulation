"""
Domestic Household Economy, Flexible Cohabitation & Overcrowding Dynamics.
Operates 100% on declarative policies from data/settings/desire_hierarchy.json.
Supports:
1. MARITAL_COMMUNION: Married couples who agreed to shared wealth pooling.
2. COHABITING_PARTNERS: AffinityTier couples living together with separate individual wallets.
3. COLLECTIVE_LODGERS: Non-affinity_tier roommates sharing living space due to affordability,
   maintaining strictly separate wallets and private accounts.
4. Overcrowding comfort penalties and sleep/rest efficiency drag.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set

from src.configuration.settings import SettingsRegistry


class HouseholdType(str, Enum):
    MARITAL_COMMUNION = "MARITAL_COMMUNION"         # Married couple with shared wealth pooling
    COHABITING_PARTNERS = "COHABITING_PARTNERS"     # AffinityTier partners living together, separate wallets
    COLLECTIVE_LODGERS = "COLLECTIVE_LODGERS"       # Non-affinity_tier roommates splitting dwelling, separate wallets
    SINGLE_DWELLING = "SINGLE_DWELLING"             # Sole occupant


@dataclass
class Household:
    household_id: str
    home_location_id: str
    household_type: HouseholdType = HouseholdType.SINGLE_DWELLING
    member_ids: List[str] = field(default_factory=list)
    shares_wealth: bool = False
    shared_treasury_gold: float = 0.0
    pantry_food_rations: float = 10.0
    standard_capacity: int = 2
    overcrowding_drag: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "household_id": self.household_id,
            "home_location_id": self.home_location_id,
            "household_type": self.household_type.value if hasattr(self.household_type, "value") else str(self.household_type),
            "member_ids": list(self.member_ids),
            "shares_wealth": self.shares_wealth,
            "shared_treasury_gold": round(self.shared_treasury_gold, 2),
            "pantry_food_rations": round(self.pantry_food_rations, 2),
            "standard_capacity": self.standard_capacity,
            "overcrowding_drag": round(self.overcrowding_drag, 2)
        }


class HouseholdEconomyEngine:
    """
    Central Household and Cohabitation Engine.
    Discovers households based on dwelling occupancy, assigns appropriate cohabitation models
    (marital communion vs separate wallets for roommates/partners), tracks domestic food pantries,
    and calculates overcrowding comfort penalties.
    """
    _instance: Optional["HouseholdEconomyEngine"] = None

    @classmethod
    def get_instance(cls) -> "HouseholdEconomyEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.households: Dict[str, Household] = {}

    def clear(self) -> None:
        self.households.clear()

    def get_household_for_npc(self, npc_id: str) -> Optional[Household]:
        for h in self.households.values():
            if npc_id in h.member_ids:
                return h
        return None

    def get_household_by_id(self, hid: str) -> Optional[Household]:
        return self.households.get(hid)

    def calculate_subjective_solvency_reserve(self, npc: Any) -> float:
        """
        DYNAMIC AGENT AUTONOMY:
        NPC calculates their own subjective personal solvency goal based on personality traits,
        financial anxiety, stress, generosity, and perceived risk—no arbitrary fixed limits!
        """
        p = getattr(npc, "personality", {}) or {}
        sp = getattr(npc, "social_profile", {}) or {}
        feelings = getattr(npc, "feelings", {}) or {}

        cons = float(p.get("conscientiousness", 0.5))
        neuro = float(p.get("neuroticism", 0.5))
        generosity = float(sp.get("moral_values", {}).get("generosity", 0.5))
        stress = float(feelings.get("stress", 0.0)) / 100.0

        # High conscientiousness & neuroticism/stress drive higher self-preservation reserves.
        # High generosity lowers individual hoard goals in favor of family sharing.
        base_reserve = 5.0 + (cons * 18.0) + (neuro * 12.0) + (stress * 15.0) - (generosity * 10.0)
        return round(max(2.0, base_reserve), 2)

    def calculate_subjective_household_contribution_ratio(self, npc: Any, spouse: Optional[Any] = None, context: Any = None) -> float:
        """
        NPC dynamically decides what percentage of surplus earnings to contribute to joint household funds.
        Scales with spousal trust, generosity, and marital harmony.
        """
        sp = getattr(npc, "social_profile", {}) or {}
        generosity = float(sp.get("moral_values", {}).get("generosity", 0.5))
        
        trust_factor = 0.50
        if spouse and context and hasattr(context, "get_service"):
            rom_eng = context.get_service("affinity_link_engine")
            if rom_eng and hasattr(rom_eng, "get_or_create_bond"):
                bond = rom_eng.get_or_create_bond(npc.id, spouse.id)
                trust_factor = float(bond.trust) / 100.0

        ratio = 0.10 + (generosity * 0.25) + (trust_factor * 0.25)
        return round(max(0.05, min(0.60, ratio)), 2)

    def get_total_available_wealth(self, npc: Any, context: Any = None) -> float:
        """
        DYNAMIC AGENT AUTONOMY:
        Calculates purchasing power based on personal wallet, perceived spousal willingness to share,
        and available shared household funds.
        """
        personal = float(getattr(npc, "wealth", 0.0))
        spouse_wealth = 0.0
        accessible_ratio = 0.50

        if context and hasattr(context, "npcs"):
            sp_profile = getattr(npc, "social_profile", {}) or {}
            spouse_id = sp_profile.get("spouse_id") if isinstance(sp_profile, dict) else None
            if spouse_id and spouse_id in context.npcs:
                spouse = context.npcs[spouse_id]
                if getattr(spouse, "is_alive", True):
                    spouse_wealth = float(getattr(spouse, "wealth", 0.0))
                    rom_eng = context.get_service("affinity_link_engine") if hasattr(context, "get_service") else None
                    sp_trust = 50.0
                    if rom_eng and hasattr(rom_eng, "get_or_create_bond"):
                        bond = rom_eng.get_or_create_bond(npc.id, spouse.id)
                        sp_trust = float(bond.trust)
                    sp_generosity = float(getattr(spouse, "social_profile", {}).get("moral_values", {}).get("generosity", 0.5))
                    accessible_ratio = max(0.10, min(0.90, (sp_trust / 100.0 * 0.50) + (sp_generosity * 0.40)))

        h = self.get_household_for_npc(npc.id)
        shared = float(h.shared_treasury_gold) if (h and getattr(h, "shares_wealth", False)) else 0.0

        total_available = personal + (spouse_wealth * accessible_ratio) + shared
        return round(max(0.0, total_available), 2)

    def consume_pantry_meal(self, npc: Any, current_tick: int = 0) -> bool:
        """Any cohabitant can eat from the shared domestic pantry."""
        h = self.get_household_for_npc(npc.id)
        if h and h.pantry_food_rations >= 1.0:
            h.pantry_food_rations = max(0.0, round(h.pantry_food_rations - 1.0, 2))
            npc.needs["hunger"] = max(0.0, npc.needs.get("hunger", 0.0) - 35.0)
            return True
        return False

    def restock_pantry(self, npc: Any, rations: float = 5.0) -> bool:
        h = self.get_household_for_npc(npc.id)
        if h:
            h.pantry_food_rations = round(h.pantry_food_rations + rations, 2)
            return True
        return False

    def deposit_income_share(self, npc: Any, earned_gold: float, context: Any = None) -> None:
        """
        DYNAMIC NEED-DRIVEN HOUSEHOLD FINANCIAL ALLOCATION:
        NPC dynamically calculates their personal solvency reserve goal and decides how much
        surplus wealth to contribute to the shared household treasury—no arbitrary fixed limits!
        """
        h = self.get_household_for_npc(npc.id)
        if not h or not h.shares_wealth or earned_gold <= 0:
            return

        personal_wealth = float(getattr(npc, "wealth", 0.0))
        solvency_reserve = self.calculate_subjective_solvency_reserve(npc)

        spouse = None
        if context and hasattr(context, "npcs"):
            sp_id = getattr(npc, "social_profile", {}).get("spouse_id")
            if sp_id and sp_id in context.npcs:
                spouse = context.npcs[sp_id]

        contrib_ratio = self.calculate_subjective_household_contribution_ratio(npc, spouse, context)

        # Only pool surplus wealth above the NPC's subjective reserve goal
        surplus = max(0.0, personal_wealth - solvency_reserve)
        if surplus > 0:
            share = round(min(surplus, earned_gold * contrib_ratio), 2)
            if share > 0.05:
                npc.wealth = round(npc.wealth - share, 2)
                h.shared_treasury_gold = round(h.shared_treasury_gold + share, 2)

    def draw_from_shared_treasury(self, npc: Any, amount: float) -> float:
        """Only communion members can draw from shared treasury."""
        h = self.get_household_for_npc(npc.id)
        if h and h.shares_wealth and h.shared_treasury_gold > 0:
            drawn = min(h.shared_treasury_gold, amount)
            h.shared_treasury_gold = round(h.shared_treasury_gold - drawn, 2)
            npc.wealth = round(npc.wealth + drawn, 2)
            return drawn
        return 0.0

    def get_room_overcrowding_drag(self, room_id: str) -> float:
        """Calculates continuous overcrowding drag if dwelling occupants exceed capacity."""
        if not room_id:
            return 0.0
        cfg = SettingsRegistry.get_instance().get("desire_hierarchy").get("desire_hierarchy", {}).get("cohabitation_dynamics", {})
        std_cap = int(cfg.get("standard_room_capacity", 2))
        pen = float(cfg.get("overcrowding_penalty_per_excess_occupant", 0.25))
        max_drag = float(cfg.get("max_overcrowding_drag", 0.60))

        for h in self.households.values():
            if h.home_location_id == room_id:
                excess = max(0, len(h.member_ids) - h.standard_capacity)
                return min(max_drag, round(excess * pen, 2))
        return 0.0

    def auto_discover_households(self, npcs: Dict[str, Any]) -> None:
        """
        Discovers households from NPC dwelling locations:
        - Groups cohabitants by home_location_id.
        - Identifies married communion vs cohabiting partners vs non-affinity_tier lodger roommates.
        - Enforces strict wealth separation for non-married cohabitants.
        """
        self.households.clear()
        cfg = SettingsRegistry.get_instance().get("desire_hierarchy").get("desire_hierarchy", {}).get("cohabitation_dynamics", {})
        std_cap = int(cfg.get("standard_room_capacity", 2))
        pen = float(cfg.get("overcrowding_penalty_per_excess_occupant", 0.25))
        max_drag = float(cfg.get("max_overcrowding_drag", 0.60))

        # Group NPCs by home_location_id
        home_groups: Dict[str, List[Any]] = {}
        for npc in npcs.values():
            home = getattr(npc, "home_location_id", None) or f"home_{npc.id}"
            home_groups.setdefault(home, []).append(npc)

        for home_loc, cohabitants in home_groups.items():
            hid = f"hh_{home_loc.replace('room_', '')}"
            member_ids = [m.id for m in cohabitants]
            num_members = len(cohabitants)

            # Capacity and overcrowding drag
            room_cap = 3 if "bedroom" in home_loc or "loft" in home_loc else std_cap
            excess = max(0, num_members - room_cap)
            drag = min(max_drag, round(excess * pen, 2))

            # Determine Household Type & Wealth Sharing Agreement
            hh_type = HouseholdType.SINGLE_DWELLING
            shares_wealth = False
            initial_vault = 0.0

            if num_members == 1:
                hh_type = HouseholdType.SINGLE_DWELLING
                shares_wealth = False
            elif num_members == 2:
                npc_a, npc_b = cohabitants[0], cohabitants[1]
                sp_a = getattr(npc_a, "social_profile", {}) or {}
                sp_b = getattr(npc_b, "social_profile", {}) or {}

                is_married = (sp_a.get("spouse_id") == npc_b.id and sp_b.get("spouse_id") == npc_a.id)
                is_partnered = (sp_a.get("partner_id") == npc_b.id or sp_b.get("partner_id") == npc_a.id)

                if is_married:
                    # Married couple with mutual agreement: marital communion
                    hh_type = HouseholdType.MARITAL_COMMUNION
                    shares_wealth = True
                    # Small initial shared household savings pooled from private wealth
                    initial_vault = 20.0
                elif is_partnered:
                    # Unmarried affinity_tier couple cohabitating: separate wallets!
                    hh_type = HouseholdType.COHABITING_PARTNERS
                    shares_wealth = False
                else:
                    # Non-affinity_tier roommates sharing living space
                    hh_type = HouseholdType.COLLECTIVE_LODGERS
                    shares_wealth = False
            else:
                # 3 or more occupants: check if family or collective lodgers
                has_married_pair = False
                for i in range(num_members):
                    for j in range(i + 1, num_members):
                        na, nb = cohabitants[i], cohabitants[j]
                        if getattr(na, "social_profile", {}).get("spouse_id") == nb.id:
                            has_married_pair = True
                            break

                if has_married_pair:
                    hh_type = HouseholdType.MARITAL_COMMUNION
                    shares_wealth = True
                    initial_vault = 20.0
                else:
                    # Non-affinity_tier lodgers / apprentice cluster: strictly separate wallets!
                    hh_type = HouseholdType.COLLECTIVE_LODGERS
                    shares_wealth = False

            household = Household(
                household_id=hid,
                home_location_id=home_loc,
                household_type=hh_type,
                member_ids=member_ids,
                shares_wealth=shares_wealth,
                shared_treasury_gold=initial_vault,
                pantry_food_rations=12.0 if num_members > 1 else 6.0,
                standard_capacity=room_cap,
                overcrowding_drag=drag
            )
            self.households[hid] = household

            for npc in cohabitants:
                npc.household_id = hid


    def calculate_dynamic_building_rent(self, building: Any, room_id: Optional[str] = None) -> float:
        """
        Calculates dynamic daily rental price based on:
        1. Floor area and room capacity.
        2. Structural integrity and condition state (disrepair drops rent, repairs raise rent).
        3. Contained fixtures and quality tier.
        """
        if not building:
            return 0.25

        # 1. Size & Capacity Factor
        total_area = 24.0
        if hasattr(building, "rooms") and building.rooms:
            total_area = sum(float(getattr(r, "physical_bounds", {}).get("floor_area_sqm", 24.0)) for r in building.rooms.values())
        size_factor = max(0.5, total_area / 24.0)

        # 2. Structural Integrity Factor (Disrepair drops rent dynamically!)
        integrity = float(getattr(building, "structural_integrity", 100.0))
        integrity_factor = max(0.15, integrity / 100.0)

        # 3. Fixture Quality Bonus
        fixture_count = 1
        if hasattr(building, "rooms") and building.rooms:
            fixture_count = max(1, sum(len(getattr(r, "contained_object_ids", [])) for r in building.rooms.values()))
        fixture_bonus = 1.0 + (fixture_count * 0.08)

        base_rate = 0.25
        calculated_rent = base_rate * size_factor * integrity_factor * fixture_bonus

        # Clamp rent between $0.05g (disrepair floor) and $2.00g (deluxe suite ceiling)
        return max(0.05, min(2.00, round(calculated_rent, 2)))

    def process_daily_residential_rent(self, context: Any, tick: int) -> float:
        """Processes closed-loop residential rent payments from tenant lodgers to homeowners/treasury."""
        from src.configuration.settings import SettingsRegistry
        gov_cfg = SettingsRegistry.get_instance().get("civic_governance")
        re_cfg = gov_cfg.get("real_estate", {})
        if not re_cfg.get("enabled", True):
            return 0.0

        total_rent = 0.0
        treasury = getattr(context, "municipal_treasury", None)

        for hh in self.households.values():
            if len(hh.member_ids) > 0 and hh.home_location_id:
                home_bldg = context.find_building_by_room_id(hh.home_location_id) if hasattr(context, "find_building_by_room_id") else None
                owner_id = getattr(home_bldg, "owner_id", None) if home_bldg else None
                owner = context.npcs.get(owner_id) if owner_id and hasattr(context, "npcs") else None

                # Calculate dynamic building rent based on size, integrity/disrepair, and fixtures
                building_rent = self.calculate_dynamic_building_rent(home_bldg, hh.home_location_id)

                # Shared Housing: Rent is split across tenant lodgers in the household
                num_tenants = len(hh.member_ids)
                individual_rent = max(0.05, round(building_rent / max(1, num_tenants), 2))

                for m_id in hh.member_ids:
                    # Homeowner / Spouse exemption: Owners & immediate spouses do not pay rent on their own home!
                    if owner and (m_id == owner.id or (hasattr(owner, "social_profile") and owner.social_profile.get("spouse_id") == m_id)):
                        continue

                    lodger = context.npcs.get(m_id) if hasattr(context, "npcs") else None
                    if lodger and getattr(lodger, "is_alive", True):
                        actual_rent = min(round(lodger.wealth * 0.5, 2), individual_rent) if lodger.wealth < individual_rent else individual_rent
                        if actual_rent > 0.01:
                            lodger.wealth = round(lodger.wealth - actual_rent, 2)
                            total_rent += actual_rent

                            # Rent proceeds flow to Homeowner (or Municipal Treasury for public/unowned housing)
                            if owner and getattr(owner, "is_alive", True) and owner.id != lodger.id:
                                owner.wealth = round(owner.wealth + actual_rent, 2)
                                owner.record_stat("career_earnings_gold", actual_rent)
                            elif treasury and hasattr(treasury, "balance"):
                                treasury.balance = round(treasury.balance + actual_rent, 2)

        return round(total_rent, 2)