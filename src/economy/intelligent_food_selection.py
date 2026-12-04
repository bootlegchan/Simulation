"""
Intelligent Food & Vendor Selection Engine.
Evaluates dining options across inventory, domestic pantry, and settlement food vendors
using multi-attribute utility (travel friction, price-to-wealth, culinary palate match,
freshness/quality, and kinship/trust) with 100% declarative vocational offerings.
"""
from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Dict, List, Optional, Tuple

from src.entities.npc import NPC
from src.entities.item import ItemInstance

class FoodSourceType(Enum):
    INVENTORY_ITEM = "INVENTORY_ITEM"
    HOUSEHOLD_PANTRY = "HOUSEHOLD_PANTRY"
    COMMERCIAL_BAKERY = "COMMERCIAL_BAKERY"
    TAVERN_HOSPITALITY = "TAVERN_HOSPITALITY"
    MARKET_STALL = "MARKET_STALL"
    DIRECT_PRODUCER = "DIRECT_PRODUCER"
    MUNICIPAL_GRANARY = "MUNICIPAL_GRANARY"

class CulinaryPalatePreference(Enum):
    WHOLESOME_HEARTH_BREAD = "WHOLESOME_HEARTH_BREAD"
    ROASTED_MEAT_AND_ALE = "ROASTED_MEAT_AND_ALE"
    RUSTIC_FARM_STEW = "RUSTIC_FARM_STEW"
    SWEET_HONEY_PASTRY = "SWEET_HONEY_PASTRY"
    MONASTIC_PLAIN_LOAF = "MONASTIC_PLAIN_LOAF"
    FRESH_CIDER_AND_FRUIT = "FRESH_CIDER_AND_FRUIT"

@dataclass
class DiningCandidate:
    source_type: FoodSourceType
    source_name: str
    location_id: str
    vendor_id: Optional[str]
    item_def_id: str
    price_gold: float
    quality_score: float
    specialty_palate: CulinaryPalatePreference
    estimated_distance_hops: int
    relationship_score: float = 0.0
    utility_score: float = 0.0
    score_breakdown: Dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_type": self.source_type.value,
            "source_name": self.source_name,
            "location_id": self.location_id,
            "vendor_id": self.vendor_id,
            "item_def_id": self.item_def_id,
            "price_gold": self.price_gold,
            "quality_score": round(self.quality_score, 1),
            "specialty_palate": self.specialty_palate.value,
            "estimated_distance_hops": self.estimated_distance_hops,
            "relationship_score": round(self.relationship_score, 1),
            "utility_score": round(self.utility_score, 2),
            "score_breakdown": {k: round(v, 2) for k, v in self.score_breakdown.items()}
        }

class IntelligentFoodSelector:
    """Evaluates dining options across inventory, pantry, and town vendors with multi-attribute utility."""

    @staticmethod
    def infer_palate_preference(npc: NPC) -> CulinaryPalatePreference:
        """Dynamically resolves palate preference from character profile or vocational declaration."""
        # 1. Declared personal taste preference in character profile
        cog = getattr(npc, "cognition", {}) or {}
        sp = getattr(npc, "social_profile", {}) or {}
        declared = cog.get("taste_preference") or sp.get("taste_preference")
        if declared:
            for p in CulinaryPalatePreference:
                if p.value == declared or declared in p.value:
                    return p

        # 2. Declarative vocational palate from occupations.json
        from src.entities.occupations import OccupationRegistry
        occ_reg = OccupationRegistry.get_instance()
        pal_str = occ_reg.get_palate_preference(getattr(npc, "occupation", ""))
        for p in CulinaryPalatePreference:
            if p.value == pal_str or pal_str in p.value:
                return p

        return CulinaryPalatePreference.WHOLESOME_HEARTH_BREAD

    @classmethod
    def evaluate_distance_hops(cls, start_room: str, target_room: str, context: Any) -> int:
        if not start_room or not target_room or start_room == target_room:
            return 0
        graph = getattr(context, "spatial_graph", None)
        if graph and hasattr(graph, "find_shortest_path"):
            path = graph.find_shortest_path(start_room, target_room)
            if path:
                return max(0, len(path) - 1)
        return 2

    @classmethod
    def evaluate_vendor_relationship(cls, customer: NPC, vendor: NPC, context: Any) -> float:
        score = 50.0
        if customer.id == vendor.id:
            return 100.0
        if customer.social_profile.get("spouse_id") == vendor.id or customer.social_profile.get("partner_id") == vendor.id:
            score += 35.0
        elif getattr(customer, "household_id", None) and customer.household_id == getattr(vendor, "household_id", None):
            score += 25.0

        op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None
        if op_eng and hasattr(op_eng, "get_net_opinion"):
            score += max(-40.0, min(40.0, op_eng.get_net_opinion(customer.id, vendor.id) * 0.5))

        grudge_eng = context.get_service("memory_grudge_engine") if hasattr(context, "get_service") else None
        if grudge_eng and hasattr(grudge_eng, "has_grudge_against"):
            if grudge_eng.has_grudge_against(customer.id, vendor.id):
                score -= 45.0
        return max(0.0, min(100.0, score))

    @classmethod
    def assemble_candidates(cls, diner: NPC, context: Any, emergency_hunger: bool = False) -> List[DiningCandidate]:
        candidates: List[DiningCandidate] = []
        central_plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"
        curr_loc = diner.location_id or central_plaza

        # 1. Personal Inventory Food
        for item in diner.inventory:
            i_def = getattr(item, "item_def_id", "").lower()
            if any(k in i_def for k in ("food", "bread", "cider", "apple", "stew", "meat", "pastry")):
                candidates.append(DiningCandidate(
                    source_type=FoodSourceType.INVENTORY_ITEM,
                    source_name=f"Personal Inventory ({item.item_def_id})",
                    location_id=curr_loc,
                    vendor_id=diner.id,
                    item_def_id=item.item_def_id,
                    price_gold=0.0,
                    quality_score=getattr(item, "quality", 1.0) * 30.0 + getattr(item, "freshness", 100.0) * 0.4,
                    specialty_palate=CulinaryPalatePreference.WHOLESOME_HEARTH_BREAD,
                    estimated_distance_hops=0,
                    relationship_score=100.0
                ))

        # 2. Household Pantry
        hh_eng = context.get_service("household_economy_engine") if hasattr(context, "get_service") else None
        home_loc = diner.home_location_id or curr_loc
        if hh_eng:
            hh = hh_eng.get_household_for_npc(diner.id)
            if hh and getattr(hh, "pantry_food_rations", 0) >= 1.0:
                dist = cls.evaluate_distance_hops(curr_loc, home_loc, context)
                candidates.append(DiningCandidate(
                    source_type=FoodSourceType.HOUSEHOLD_PANTRY,
                    source_name=f"Household Pantry Stores ({hh.household_id})",
                    location_id=home_loc,
                    vendor_id=None,
                    item_def_id="hearth_pantry_ration",
                    price_gold=0.0,
                    quality_score=60.0 + (15.0 if "hearth" in curr_loc.lower() else 0.0),
                    specialty_palate=CulinaryPalatePreference.RUSTIC_FARM_STEW,
                    estimated_distance_hops=dist,
                    relationship_score=95.0
                ))

        # 3. Commercial Vendors (Evaluated dynamically via OccupationRegistry offerings)
        sc_eng = context.get_service("supply_chain_engine") if hasattr(context, "get_service") else None
        from src.configuration.settings import SettingsRegistry
        cul_cfg = SettingsRegistry.get_instance().get("culinary_economy")
        def_prices = cul_cfg.get("default_commodity_prices", {})

        if sc_eng and hasattr(sc_eng, "get_stock_level"):
            bread_p = sc_eng.calculate_market_price("food_bread")
        else:
            bread_p = float(def_prices.get("food_bread", 1.20))

        from src.entities.occupations import OccupationRegistry
        occ_reg = OccupationRegistry.get_instance()

        for npc in context.npcs.values():
            if npc.id == diner.id or not getattr(npc, "is_alive", True):
                continue

            offering = occ_reg.get_food_offering(getattr(npc, "occupation", ""))
            if offering:
                work_loc = npc.work_location_id or npc.location_id or central_plaza
                dist = cls.evaluate_distance_hops(curr_loc, work_loc, context)

                # Bounded Subjective Epistemic Horizon Check
                is_colocated = (work_loc == curr_loc)
                is_acquaintance = (npc.id in diner.acquaintances if hasattr(diner, "acquaintances") else False)
                is_home_vendor = (getattr(diner, "home_location_id", None) == work_loc or getattr(diner, "work_location_id", None) == work_loc)

                info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
                knows_via_ledger = False
                if info_eng and hasattr(info_eng, "npc_knowledge_ledger"):
                    known_set = info_eng.npc_knowledge_ledger.get(diner.id, set())
                    for item_id in known_set:
                        item = info_eng.active_items.get(item_id)
                        if item and (item.payload.get("vendor_id") == npc.id or item.target_location_id == work_loc):
                            knows_via_ledger = True
                            break

                hunger = float(diner.needs.get("hunger", 0.0))
                # Uninformed agents do not telepathically discover far vendors (>2 hops) unless desperate (hunger >= 70.0)
                if not is_colocated and not is_acquaintance and not is_home_vendor and not knows_via_ledger and dist > 2 and hunger < 70.0:
                    continue
            if offering:
                work_loc = npc.work_location_id or npc.location_id or central_plaza
                s_type_str = offering.get("source_type", "DIRECT_PRODUCER")
                v_type = FoodSourceType(s_type_str) if s_type_str in FoodSourceType._value2member_map_ else FoodSourceType.DIRECT_PRODUCER
                item_def = offering.get("item_def_id", "food_bread")
                price = bread_p * float(offering.get("price_multiplier", 1.0))
                skill_name = offering.get("skill_eval", "crafting")
                base_qual = float(offering.get("quality_baseline", 60.0)) + (npc.get_skill(skill_name) * 0.20)
                pal_str = offering.get("palate", "WHOLESOME_HEARTH_BREAD")
                v_palate = CulinaryPalatePreference(pal_str) if pal_str in CulinaryPalatePreference._value2member_map_ else CulinaryPalatePreference.WHOLESOME_HEARTH_BREAD

                dist = cls.evaluate_distance_hops(curr_loc, work_loc, context)
                rel = cls.evaluate_vendor_relationship(diner, npc, context)

                # Emotion-Modulated Crafting Quality & Culinary Care
                # Heartbreak, grief, and severe stress degrade culinary quality and freshness;
                # Contentment, pride, and tenderness elevate quality and care!
                v_feelings = getattr(npc, "feelings", {}) or {}
                grief_val = float(v_feelings.get("grief", 0.0))
                stress_val = float(v_feelings.get("stress", 0.0))
                content_val = float(v_feelings.get("contentment", 50.0))
                pride_val = float(v_feelings.get("pride", 50.0))
                tenderness_val = float(v_feelings.get("tenderness", 20.0))

                emotion_qual_mod = (
                    (0.25 * (content_val / 100.0)) +
                    (0.20 * (pride_val / 100.0)) +
                    (0.15 * (tenderness_val / 100.0)) -
                    (0.40 * (grief_val / 100.0)) -
                    (0.30 * (stress_val / 100.0))
                )
                base_qual = max(10.0, min(100.0, base_qual + (emotion_qual_mod * 35.0)))

                # 1. Main Standard Vendor Offering First
                candidates.append(DiningCandidate(
                    source_type=v_type,
                    source_name=f"{npc.name}'s {getattr(npc, 'occupation', 'Goods')}",
                    location_id=work_loc,
                    vendor_id=npc.id,
                    item_def_id=item_def,
                    price_gold=round(price, 2),
                    quality_score=round(base_qual, 1),
                    specialty_palate=v_palate,
                    estimated_distance_hops=dist,
                    relationship_score=rel
                ))

                # 2. Offer Tier 1 Basic & Tier 3 Luxury food alternatives
                if "baker" in (npc.occupation or "").lower() or "cook" in (npc.occupation or "").lower():
                    candidates.append(DiningCandidate(
                        source_type=v_type,
                        source_name=f"{npc.name}'s Basic Bakery Counter",
                        location_id=work_loc,
                        vendor_id=npc.id,
                        item_def_id="coarse_barley_bread",
                        price_gold=0.35,
                        quality_score=45.0,
                        specialty_palate=v_palate,
                        estimated_distance_hops=dist,
                        relationship_score=rel
                    ))
                    if getattr(diner, "wealth", 0.0) >= 50.0:
                        candidates.append(DiningCandidate(
                            source_type=v_type,
                            source_name=f"{npc.name}'s Luxury Pastry Counter",
                            location_id=work_loc,
                            vendor_id=npc.id,
                            item_def_id="fine_pastry_loaf",
                            price_gold=3.50,
                            quality_score=90.0,
                            specialty_palate=CulinaryPalatePreference.SWEET_HONEY_PASTRY,
                            estimated_distance_hops=dist,
                            relationship_score=rel
                        ))
                elif "inn" in (npc.occupation or "").lower() or "tavern" in (npc.occupation or "").lower() or "brewer" in (npc.occupation or "").lower():
                    candidates.append(DiningCandidate(
                        source_type=v_type,
                        source_name=f"{npc.name}'s Basic Taproom Bowl",
                        location_id=work_loc,
                        vendor_id=npc.id,
                        item_def_id="rustic_pottage",
                        price_gold=0.25,
                        quality_score=40.0,
                        specialty_palate=CulinaryPalatePreference.RUSTIC_FARM_STEW,
                        estimated_distance_hops=dist,
                        relationship_score=rel
                    ))
                    if getattr(diner, "wealth", 0.0) >= 50.0:
                        candidates.append(DiningCandidate(
                            source_type=v_type,
                            source_name=f"{npc.name}'s Royal Feast Table",
                            location_id=work_loc,
                            vendor_id=npc.id,
                            item_def_id="royal_roast_feast",
                            price_gold=5.50,
                            quality_score=95.0,
                            specialty_palate=CulinaryPalatePreference.ROASTED_MEAT_AND_ALE,
                            estimated_distance_hops=dist,
                            relationship_score=rel
                        ))

                # Dynamic State-Driven Lewd / AncillaryDrive Stock Expansion
                # If merchant internal state reflects high titillation, ancillary_drive drive, or moral erosion:
                titillation_val = float(v_feelings.get("titillation", 0.0))
                passion_val = float(v_feelings.get("drive_p", 0.0))
                vices_cfg = getattr(npc, "ancillary_drives", {}) or {}
                vice_drive = float(vices_cfg.get("vice_drive", 0.0)) if isinstance(vices_cfg, dict) else 0.0
                sp_profile = getattr(npc, "social_profile", {}) or {}
                crime_p = float(sp_profile.get("crime_propensity", 0.0)) if isinstance(sp_profile, dict) else 0.0

                if titillation_val >= 20.0 or vice_drive >= 20.0 or passion_val >= 35.0 or crime_p >= 0.35:
                    exotic_item = "aphrodisiac_spiced_wine" if "brew" in getattr(npc, "occupation", "").lower() or "inn" in getattr(npc, "occupation", "").lower() else "contraband_delicacy"
                    candidates.append(DiningCandidate(
                        source_type=v_type,
                        source_name=f"{npc.name}'s Exotic & AncillaryDrive Reserves",
                        location_id=work_loc,
                        vendor_id=npc.id,
                        item_def_id=exotic_item,
                        price_gold=round(price * 2.2, 2),
                        quality_score=round(max(35.0, base_qual + 15.0), 1),
                        specialty_palate=CulinaryPalatePreference.ROASTED_MEAT_AND_ALE,
                        estimated_distance_hops=dist,
                        relationship_score=rel
                    ))

        # 4. Municipal Granary Buffer
        granary = context.get_service("granary_engine") if hasattr(context, "get_service") else None
        if granary and getattr(granary, "stored_bread_loaves", 0) > 0:
            granary_room = getattr(granary, "location_id", central_plaza) or central_plaza
            dist = cls.evaluate_distance_hops(curr_loc, granary_room, context)
            candidates.append(DiningCandidate(
                source_type=FoodSourceType.MUNICIPAL_GRANARY,
                source_name="Municipal Granary Buffer",
                location_id=granary_room,
                vendor_id=None,
                item_def_id="granary_relief_loaf",
                price_gold=0.0,
                quality_score=40.0,
                specialty_palate=CulinaryPalatePreference.MONASTIC_PLAIN_LOAF,
                estimated_distance_hops=dist,
                relationship_score=50.0
            ))

        return candidates

    @classmethod
    def evaluate_and_rank_candidates(
        cls,
        diner: NPC,
        candidates: List[DiningCandidate],
        emergency_hunger: bool = False,
        context: Any = None
    ) -> List[DiningCandidate]:
        from src.configuration.settings import SettingsRegistry
        cul_cfg = SettingsRegistry.get_instance().get("culinary_economy")
        w_default = cul_cfg.get("multi_attribute_weights", {}).get("default", {})
        w_emerg = cul_cfg.get("multi_attribute_weights", {}).get("emergency", {})
        scoring_mods = cul_cfg.get("scoring_modifiers", {})

        palate = cls.infer_palate_preference(diner)
        wealth = float(getattr(diner, "wealth", 0.0))
        hunger = float(diner.needs.get("hunger", 0.0))

        # Continuous S-curve urgency interpolation (eliminates binary hunger >= 80.0 step cliff)
        urgency = 1.0 if emergency_hunger else (1.0 / (1.0 + math.exp(-0.08 * (hunger - 65.0))))

        w_dist_def = float(w_default.get("distance", 25.0))
        w_dist_em = float(w_emerg.get("distance", 40.0))
        w_dist = w_dist_def + (w_dist_em - w_dist_def) * urgency

        # Continuous Logistic Affordance Function
        w_cost = 10.0 + (35.0 / (1.0 + math.exp(0.12 * (wealth - 15.0))))

        w_taste_def = float(w_default.get("taste", 25.0))
        w_taste_em = float(w_emerg.get("taste", 15.0))
        w_taste = w_taste_def + (w_taste_em - w_taste_def) * urgency

        w_qual_def = float(w_default.get("quality", 20.0))
        w_qual_em = float(w_emerg.get("quality", 10.0))
        w_qual = w_qual_def + (w_qual_em - w_qual_def) * urgency

        w_rel_def = float(w_default.get("relationship", 15.0))
        w_rel_em = float(w_emerg.get("relationship", 10.0))
        w_rel = w_rel_def + (w_rel_em - w_rel_def) * urgency

        unaffordable_penalty = float(scoring_mods.get("unaffordable_penalty", -9999.0))
        granary_civic_shame = float(scoring_mods.get("granary_civic_shame", -30.0))
        pal_exact_mult = float(scoring_mods.get("palate_exact_multiplier", 1.0))
        pal_rel_mult = float(scoring_mods.get("palate_related_multiplier", 0.70))
        pal_mis_mult = float(scoring_mods.get("palate_mismatch_multiplier", 0.30))
        dist_decay = float(scoring_mods.get("distance_hop_decay", 0.45))
        cost_mult = float(scoring_mods.get("cost_ratio_multiplier", 0.80))

        for cand in candidates:
            breakdown = {}
            if cand.price_gold > wealth:
                cand.utility_score = unaffordable_penalty
                cand.score_breakdown = {"unaffordable": unaffordable_penalty}
                continue

            cost_ratio = cand.price_gold / max(1.0, wealth)
            u_cost = max(0.0, 1.0 - min(1.0, cost_ratio * cost_mult)) * w_cost
            breakdown["affordability"] = u_cost

            hops = cand.estimated_distance_hops
            u_dist = (1.0 / (1.0 + (hops * dist_decay))) * w_dist
            breakdown["proximity"] = u_dist

            if cand.specialty_palate == palate:
                u_taste = w_taste * pal_exact_mult
            elif (palate in (CulinaryPalatePreference.WHOLESOME_HEARTH_BREAD, CulinaryPalatePreference.RUSTIC_FARM_STEW)
                  and cand.specialty_palate in (CulinaryPalatePreference.WHOLESOME_HEARTH_BREAD, CulinaryPalatePreference.RUSTIC_FARM_STEW)):
                u_taste = w_taste * pal_rel_mult
            else:
                u_taste = w_taste * pal_mis_mult
            breakdown["taste_match"] = u_taste

            u_qual = (cand.quality_score / 100.0) * w_qual
            breakdown["quality"] = u_qual

            u_rel = (cand.relationship_score / 100.0) * w_rel
            breakdown["relationship"] = u_rel

            if cand.source_type == FoodSourceType.MUNICIPAL_GRANARY and wealth >= 5.0:
                breakdown["civic_shame"] = granary_civic_shame

            # Dynamic Need & Context Trade-off (Social Atmosphere vs Domestic Hearth vs Convenience)
            social_need = float(diner.needs.get("social", 50.0))
            energy_need = float(diner.needs.get("energy", 100.0))

            cont_cfg = cul_cfg.get("continuous_field_dynamics", {})
            log_w_weight = float(cont_cfg.get("log_wealth_cost_weight", 35.0))
            gamma = float(cont_cfg.get("price_wealth_ratio_scaling", 8.0))

            # 1. Continuous Logarithmic Marginal Wealth Elasticity Utility
            price_ratio = cand.price_gold / max(0.10, wealth)
            u_log_cost = -1.0 * log_w_weight * math.log(1.0 + gamma * price_ratio)
            breakdown["relative_wealth_elasticity"] = u_log_cost

            # 2. Continuous Satiety & Novelty Habituation Dynamics (Tier 2 Emotional Kinetics)
            feelings = getattr(diner, "feelings", {}) or {}
            satiety = float(feelings.get("culinary_satiety", 0.0))
            w_hab = float(cont_cfg.get("satiety_habituation_weight", 25.0))
            w_hearth = float(cont_cfg.get("hearth_longing_weight", 20.0))

            from src.economy.dynamic_benefits import DynamicMultiAttributeBenefitEngine
            dyn_eng = context.get_service("dynamic_benefit_engine") if (context and hasattr(context, "get_service")) else DynamicMultiAttributeBenefitEngine.get_instance()
            dyn_mods = dyn_eng.calculate_candidate_utility_modifiers(diner, cand, context) if dyn_eng else {}
            breakdown.update(dyn_mods)

            # 3. Continuous Frugality & Value-Density Utility (Low-wealth NPCs min-max benefit per coin)
            frugal_cfg = cul_cfg.get("frugality_and_delay_dynamics", {})
            if frugal_cfg.get("enabled", True):
                w_density = float(frugal_cfg.get("value_density_utility_weight", 28.0))
                exp_power = float(frugal_cfg.get("frugal_min_max_elasticity_power", 1.5))
                scarcity_ratio = max(0.0, 1.0 - min(1.0, wealth / 25.0))
                if scarcity_ratio > 0.0 and w_density > 0.0:
                    pos_benefit_sum = sum(v for v in breakdown.values() if v > 0.0) + 35.0
                    val_density = pos_benefit_sum / max(0.10, cand.price_gold)
                    u_frugal_density = w_density * math.log(1.0 + val_density) * math.pow(scarcity_ratio, exp_power)
                    breakdown["frugal_value_density"] = u_frugal_density

            if cand.source_type in (FoodSourceType.TAVERN_HOSPITALITY, FoodSourceType.COMMERCIAL_BAKERY):
                u_habituation = -1.0 * w_hab * math.pow(min(100.0, max(0.0, satiety)) / 100.0, 1.2)
                breakdown["culinary_habituation"] = u_habituation
            elif cand.source_type == FoodSourceType.HOUSEHOLD_PANTRY:
                u_hearth = w_hearth * (min(100.0, max(0.0, satiety)) / 100.0)
                u_home_bonus = max(0.0, (cand.relationship_score / 100.0) * 14.0)
                breakdown["domestic_hearth_longing"] = u_hearth + u_home_bonus
            elif cand.source_type == FoodSourceType.INVENTORY_ITEM:
                u_conv_bonus = max(0.0, (1.0 - (energy_need / 100.0)) * 12.0)
                breakdown["instant_convenience"] = u_conv_bonus

            cand.utility_score = sum(breakdown.values())
            cand.score_breakdown = breakdown

        candidates.sort(key=lambda c: c.utility_score, reverse=True)
        return candidates

    @classmethod
    def select_best_option(
        cls,
        diner: NPC,
        context: Any,
        emergency_hunger: bool = False
    ) -> Optional[DiningCandidate]:
        candidates = cls.assemble_candidates(diner, context, emergency_hunger)
        ranked = cls.evaluate_and_rank_candidates(diner, candidates, emergency_hunger, context=context)
        valid = [c for c in ranked if c.utility_score > -500.0]
        if not valid:
            return None
        chosen = valid[0]

        # Update continuous culinary satiety feeling state when commercial food chosen
        if chosen.source_type in (FoodSourceType.TAVERN_HOSPITALITY, FoodSourceType.COMMERCIAL_BAKERY):
            from src.configuration.settings import SettingsRegistry
            cul_cfg = SettingsRegistry.get_instance().get("culinary_economy")
            cont_cfg = cul_cfg.get("continuous_field_dynamics", {})
            s_gain = float(cont_cfg.get("satiety_gain_per_commercial_meal", 30.0))
            if not hasattr(diner, "feelings") or not isinstance(diner.feelings, dict):
                diner.feelings = {}
            curr_satiety = float(diner.feelings.get("culinary_satiety", 0.0))
            diner.feelings["culinary_satiety"] = min(100.0, curr_satiety + s_gain * (1.0 - curr_satiety / 100.0))

        return chosen


    @classmethod
    def evaluate_perception_adjusted_price(cls, buyer: NPC, vendor: NPC, base_price: float, context: Any) -> float:
        """
        PERCEPTION PIPELINE 4: Subjective Pricing of Goods & Services.
        Adjusts transaction prices based on perceived scarcity, perceived craftsmanship quality,
        and vendor perceived competence / moral purity.
        """
        from src.society.subjective_perception import SubjectivePerceptionEngine
        subj_eng = SubjectivePerceptionEngine.get_instance()
        imp = subj_eng.get_impression(buyer.id, vendor.id)

        mult = 1.0

        # High vendor competence boosts quality price tolerance
        if imp.perceived_competence >= 70.0:
            mult += 0.15
        elif imp.perceived_competence < 35.0:
            mult -= 0.15

        # High moral purity boosts fair-trade price trust
        if imp.moral_purity >= 65.0:
            mult -= 0.05  # Vendor gives honest, fair price
        elif "EXPOSED_HYPOCRITE" in imp.perceived_tags:
            mult += 0.20  # Buyer suspects price gouging/usury

        final_price = round(max(0.10, base_price * mult), 2)
        return final_price
