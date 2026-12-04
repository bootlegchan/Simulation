"""Modular Autonomous Drive Strategies Registry with Relationship-Weighted Social Dynamics & Sales Tax."""
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from src.entities.npc import NPC
from src.behaviours.actions import ActionRegistry
from src.economy.intelligent_food_selection import IntelligentFoodSelector, FoodSourceType

class IDriveStrategy(ABC):
    @abstractmethod
    def execute(self, npc: NPC, context: Any, tick: int, time_iso: str, hour: int, locations: Dict[str, str]) -> str:
        pass

class HungerDriveStrategy(IDriveStrategy):
    def execute(self, npc: NPC, context: Any, tick: int, time_iso: str, hour: int, locations: Dict[str, str]) -> str:
        # Continuous Frugality & Gratification Delay
        from src.configuration.settings import SettingsRegistry
        import math
        cul_cfg = SettingsRegistry.get_instance().get("culinary_economy")
        frugal_cfg = cul_cfg.get("frugality_and_delay_dynamics", {})
        if frugal_cfg.get("enabled", True):
            scarcity_ratio = max(0.0, 1.0 - min(1.0, float(getattr(npc, "wealth", 0.0)) / 25.0))
            base_trig = float(frugal_cfg.get("base_hunger_trigger_threshold", 30.0))
            max_delay = float(frugal_cfg.get("max_frugal_delay_hunger_threshold", 68.0))
            exp_power = float(frugal_cfg.get("frugal_min_max_elasticity_power", 1.5))
            trigger_thresh = base_trig + (max_delay - base_trig) * math.pow(scarcity_ratio, exp_power)

            current_hunger = float(npc.needs.get("hunger", 0.0))
            if current_hunger < trigger_thresh:
                has_free_food = any(any(k in getattr(i, "item_def_id", "").lower() for k in ("food", "bread", "stew", "ration", "pastry")) for i in getattr(npc, "inventory", []))
                hh_eng = context.get_service("household_economy_engine") if hasattr(context, "get_service") else None
                hh = hh_eng.get_household_for_npc(npc.id) if hh_eng else None
                has_pantry_food = (hh and getattr(hh, "pantry_food_rations", 0.0) >= 1.0) if hh else False

                if has_free_food or has_pantry_food:
                    if has_free_food:
                        inv_food = next((i for i in npc.inventory if any(k in getattr(i, "item_def_id", "").lower() for k in ("food", "bread", "stew", "ration", "pastry"))), None)
                        if inv_food:
                            ActionRegistry.eat(npc, inv_food)
                            return "EAT_FROM_STORES"
                    elif has_pantry_food:
                        if hh_eng and hh_eng.consume_pantry_meal(npc, tick):
                            return "EAT_FROM_STORES"
                else:
                    npc.adjust_feeling("stress", 0.5)
                    return "FRUGAL_GRATIFICATION_DELAY"

        choice = IntelligentFoodSelector.select_best_option(npc, context, emergency_hunger=False)
        if choice and choice.source_type == FoodSourceType.INVENTORY_ITEM:
            inv_food = next((i for i in npc.inventory if i.item_def_id == choice.item_def_id), None)
            if inv_food:
                ActionRegistry.eat(npc, inv_food)
            return "EAT_FROM_STORES"
        elif choice and choice.source_type == FoodSourceType.HOUSEHOLD_PANTRY:
            hh_eng = context.get_service("household_economy_engine") if hasattr(context, "get_service") else None
            if hh_eng and hh_eng.consume_pantry_meal(npc, tick):
                return "EAT_FROM_STORES"
        elif choice and choice.price_gold <= npc.wealth and choice.price_gold > 0:
            cost = choice.price_gold
            npc.wealth = max(0.0, round(npc.wealth - cost, 2))
            vendor = context.npcs.get(choice.vendor_id) if choice.vendor_id else None
            if vendor and vendor.id != npc.id:
                from src.configuration.settings import SettingsRegistry
                cul_cfg = SettingsRegistry.get_instance().get("culinary_economy")
                gov_cfg = SettingsRegistry.get_instance().get("civic_governance")
                v_econ = cul_cfg.get("vendor_economics", {})

                # Commercial sales tax (8%) flows to municipal treasury
                comm_cfg = gov_cfg.get("commercial_taxation", {})
                tax_rate = float(comm_cfg.get("sales_tax_rate", 0.08))
                market_tax = round(cost * tax_rate, 2)
                rem_cost = max(0.0, cost - market_tax)

                # Point-of-Sale Direct Trade: Vendor earns full net revenue after civic sales tax
                vendor.wealth = round(vendor.wealth + rem_cost, 2)
                vendor.record_stat("career_earnings_gold", rem_cost)

                # Sales tax dues flow to municipal treasury
                treasury = getattr(context, "municipal_treasury", None)
                if treasury and hasattr(treasury, "balance") and market_tax > 0:
                    treasury.balance = round(treasury.balance + market_tax, 2)

            from src.economy.dynamic_benefits import DynamicMultiAttributeBenefitEngine
            dyn_eng = context.get_service("dynamic_benefit_engine") if (context and hasattr(context, "get_service")) else DynamicMultiAttributeBenefitEngine.get_instance()
            off_spec = {
                "source_type": choice.source_type.value if hasattr(choice.source_type, "value") else str(choice.source_type),
                "item_def_id": choice.item_def_id
            }
            resolved_b = dyn_eng.resolve_offering_benefits(vendor, npc, off_spec, context) if dyn_eng else {}

            h_rel = float(resolved_b.get("hunger_relief", 45.0))
            s_rel = float(resolved_b.get("social_relief", 0.0))
            st_rel = float(resolved_b.get("stress_relief", -4.0))
            c_boost = float(resolved_b.get("contentment_boost", 8.0))

            npc.needs["hunger"] = max(0.0, npc.needs.get("hunger", 0.0) - h_rel)
            if s_rel > 0:
                npc.needs["social"] = min(100.0, npc.needs.get("social", 50.0) + s_rel)
            if c_boost != 0:
                npc.adjust_feeling("contentment", c_boost)
            if st_rel != 0:
                npc.adjust_feeling("stress", st_rel)
            return "BUY_AND_EAT_FOOD"

        # Check Parish Charitable Alms Box (Grassroots sustenance from parish tithes)
        aid_eng = context.get_service("fraternal_aid_engine") if hasattr(context, "get_service") else None
        if aid_eng and "aid_sacred_hearth_alms" in aid_eng.lodges:
            parish_chest = aid_eng.lodges["aid_sacred_hearth_alms"]
            if calculate_agent_capital_satiation(npc, context) < 0.50 and parish_chest.treasury_balance > parish_chest.min_treasury_reserve_gold:
                ration_cost = 0.50
                if parish_chest.treasury_balance >= ration_cost:
                    parish_chest.treasury_balance = round(parish_chest.treasury_balance - ration_cost, 2)
                    npc.needs["hunger"] = max(0.0, npc.needs.get("hunger", 0.0) - 35.0)
                    npc.adjust_feeling("contentment", 6.0)
                    npc.adjust_feeling("stress", -5.0)
                    npc.record_biographical_entry(
                        tick, time_iso, "PARISH_ALMS_RECEIVED",
                        f"Received charitable sustenance bread from Parish Alms Box in {npc.location_id}."
                    )
                    return "PARISH_ALMS_EAT"

        # Off-Hour Cottage Subsistence Gardening for Commoners
        if float(getattr(npc, "wealth", 0.0)) < 15.0:
            r_low = (npc.location_id or "").lower()
            if any(k in r_low for k in ("cottage", "lodgings", "bedroom", "home", "farmhouse")):
                g_res = ActionRegistry.tend_backyard_garden(npc, context)
                if g_res.get("success"):
                    return "TEND_BACKYARD_GARDEN"

        # Means-End Volition Problem Solving: Opportunistically seeks alternative sustenance
        volition_eng = context.get_service("means_end_volition_engine") if hasattr(context, "get_service") else None
        if volition_eng:
            sol_res = volition_eng.execute_sustenance_problem_solving(npc, context, tick)
            if sol_res.get("success"):
                return sol_res.get("action", "EAT_FROM_STORES")

        # If NO food was available through conventional, compensatory, or transgressive means:
        npc.adjust_feeling("stress", 5.0)
        npc.adjust_feeling("contentment", -8.0)
        return "STARVATION_HUNGER_UNMET" 

class RestDriveStrategy(IDriveStrategy):
    def execute(self, npc: NPC, context: Any, tick: int, time_iso: str, hour: int, locations: Dict[str, str]) -> str:
        # Check if NPC has acute stress or vitality deficit needing care before standard rest
        stress_val = float(npc.get_feeling("stress")) if hasattr(npc, "get_feeling") else 0.0
        health_val = float(getattr(npc, "health", 100.0))
        if stress_val >= 45.0 or health_val < 80.0:
            volition_eng = context.get_service("means_end_volition_engine") if hasattr(context, "get_service") else None
            if volition_eng and hasattr(volition_eng, "execute_vitality_problem_solving"):
                vit_res = volition_eng.execute_vitality_problem_solving(npc, context, tick)
                if vit_res.get("success"):
                    return vit_res.get("action", "VITALITY_CARE")

        ActionRegistry.sleep(npc)
        return "SLEEP_REST"

def calculate_agent_capital_satiation(npc: NPC, context: Any) -> float:
    """
    Universal Capital Satiation Ratio (R_sat) = Controlled Wealth / Baseline Reserve
    Applies universally across all agents and entities.
    """
    liquid = float(getattr(npc, "wealth", 0.0))
    base_reserve = 5.0 # Personal survival baseline
    if len(getattr(npc, "inventory", [])) > 2 or hasattr(npc, "skills"):
        base_reserve += 15.0 # Enterprise / craft operating baseline
    
    treasury = getattr(context, "municipal_treasury", None)
    if treasury and hasattr(treasury, "balance") and (getattr(npc, "is_civic_role", False) or npc.has_capability("CIVIC") or npc.has_capability("SECURITY")):
        if float(treasury.balance) > 20.0:
            base_reserve += 30.0
            liquid += float(treasury.balance) * 0.5 # Evaluates public liquid pool under dynamic stewardship

    return liquid / max(1.0, base_reserve)

class WorkProductionDriveStrategy(IDriveStrategy):
    def execute(self, npc: NPC, context: Any, tick: int, time_iso: str, hour: int, locations: Dict[str, str]) -> str:
        # 1. Universal Capital Satiation & Dynamic Reinvestment Model
        r_sat = calculate_agent_capital_satiation(npc, context)

        # 2. Opportunistic Liquidity & Financial Solvency Problem Solving for Low-Capital Agents
        if r_sat < 0.50 and float(getattr(npc, "wealth", 0.0)) < 5.0:
            volition_eng = context.get_service("means_end_volition_engine") if hasattr(context, "get_service") else None
            if volition_eng and hasattr(volition_eng, "execute_liquidity_problem_solving"):
                liq_res = volition_eng.execute_liquidity_problem_solving(npc, context, tick)
                if liq_res.get("success"):
                    return liq_res.get("action", "LIQUIDITY_SOLVED")
        p_profile = getattr(npc, "personality", {}) or {}
        p_conscientiousness = float(p_profile.get("conscientiousness", 0.5))
        p_extraversion = float(p_profile.get("extraversion", 0.5))
        p_openness = float(p_profile.get("openness", 0.5))
        sp = getattr(npc, "social_profile", {}) or {}
        moral_vals = sp.get("moral_values", {}) if isinstance(sp, dict) else {}
        p_generosity = float(moral_vals.get("generosity", 0.5)) if isinstance(moral_vals, dict) else 0.5

        # DYNAMIC CAPITAL REINVESTMENT (Softmax Utility Selection across Candidate Opportunities)
        if r_sat > 1.0 and hasattr(context, "npcs"):
            peers = [p for p in context.npcs.values() if p.id != npc.id and getattr(p, "is_alive", True)]
            local_peers = [p for p in peers if p.location_id == npc.location_id]

            reinvest_options = []

            # Option A: Public Works Commission
            treasury = getattr(context, "municipal_treasury", None)
            if treasury and hasattr(treasury, "balance") and treasury.balance >= 15.0:
                if getattr(npc, "is_civic_role", False) or npc.has_capability("CIVIC") or npc.has_capability("SECURITY"):
                    workers = [p for p in peers if p.has_capability("CARPENTRY") or p.has_capability("MASONRY") or p.has_capability("SMITHING") or p.has_capability("WOODCUTTING") or getattr(p, "economic_role", "") in ("UNSKILLED_LABOR", "PRIMARY_PRODUCER")]
                    if workers:
                        target_worker = min(workers, key=lambda w: float(getattr(w, "wealth", 0.0)))
                        score_pw = (p_conscientiousness * 40.0) + (r_sat * 10.0)
                        reinvest_options.append((score_pw, "PUBLIC_WORKS", target_worker))

            # Option B: Hire Assistant
            strained_peers = [p for p in local_peers if float(getattr(p, "wealth", 0.0)) < 12.0]
            if strained_peers:
                score_asst = (p_extraversion * 30.0) + (p_conscientiousness * 25.0) + (r_sat * 15.0)
                reinvest_options.append((score_asst, "HIRE_ASSISTANT", strained_peers[0]))

            # Option C: Commission Custom Artisan Craft
            artisans = [p for p in local_peers if p.has_capability("SMITHING") or p.has_capability("TAILOR") or p.has_capability("CARPENTRY") or p.has_capability("CRAFTING")]
            if artisans:
                artisan = artisans[0]
                item_def_id = "master_craftsman_toolkit" if artisan.has_capability("SMITHING") else ("fine_velvet_doublet" if artisan.has_capability("TAILOR") else "furniture")
                score_craft = (p_openness * 35.0) + (p_extraversion * 20.0) + (r_sat * 12.0)
                reinvest_options.append((score_craft, "CRAFT_GOODS", artisan, item_def_id))

            # Option D: Micro-Credit Loan
            struggling_tradespeople = [p for p in local_peers if float(getattr(p, "wealth", 0.0)) < 10.0 and hasattr(p, "skills")]
            if struggling_tradespeople:
                borrower = struggling_tradespeople[0]
                score_loan = (p_generosity * 45.0) + (r_sat * 10.0)
                reinvest_options.append((score_loan, "LOAN", borrower))

            # Option E: High-Risk Dungeon Expedition Sponsorship
            explorers = [p for p in peers if p.has_capability("SCAVENGING") or p.has_capability("SECURITY") or getattr(p, "occupation", "").lower() in ("scavenger", "town guard", "outlaw", "laborer")]
            if explorers and npc.wealth >= 18.0:
                explorer = explorers[0]
                score_exp = (p_openness * 40.0) + (p_extraversion * 20.0) + (r_sat * 15.0)
                reinvest_options.append((score_exp, "SPONSOR_EXPEDITION", explorer))

            # Option F: Storehouse Cellar Preservation Upgrade (Reduces Spoilage)
            if not getattr(npc, "facility_preservation_level", 0.0) and npc.wealth >= 15.0:
                carpenters = [p for p in peers if p.has_capability("CARPENTRY") or p.has_capability("MASONRY") or getattr(p, "occupation", "").lower() in ("carpenter", "mason")]
                if carpenters:
                    score_pres = (p_conscientiousness * 45.0) + (r_sat * 12.0)
                    reinvest_options.append((score_pres, "UPGRADE_PRESERVATION", carpenters[0]))

            # Option G: Workstation Quality Tooling Upgrade (Boosts Masterwork Quality)
            if not getattr(npc, "masterwork_tooling_level", 0.0) and npc.wealth >= 20.0:
                smiths = [p for p in peers if p.has_capability("SMITHING") or getattr(p, "occupation", "").lower() in ("blacksmith", "smith")]
                if smiths:
                    score_tool = (p_conscientiousness * 35.0) + (p_openness * 25.0) + (r_sat * 12.0)
                    reinvest_options.append((score_tool, "UPGRADE_TOOLING", smiths[0]))

            # Option H: Facility Aesthetics & Customer Comfort Upgrade
            if not getattr(npc, "facility_comfort_level", 0.0) and npc.wealth >= 14.0:
                drapers = [p for p in peers if p.has_capability("TAILOR") or getattr(p, "occupation", "").lower() in ("guild_draper", "tailor", "merchant")]
                if drapers:
                    score_comf = (p_extraversion * 35.0) + (p_openness * 30.0) + (r_sat * 10.0)
                    reinvest_options.append((score_comf, "UPGRADE_COMFORT", drapers[0]))

            # Option I: Backward Forward Futures Supply Contract (20% Wholesale Discount)
            if not getattr(npc, "has_active_futures_contract", False) and npc.wealth >= 15.0:
                producers = [p for p in peers if p.has_capability("FARMING") or p.has_capability("WOODCUTTING") or getattr(p, "occupation", "").lower() in ("farmer", "woodcutter", "miller", "brewer")]
                if producers:
                    score_fut = (p_conscientiousness * 40.0) + (r_sat * 12.0)
                    reinvest_options.append((score_fut, "PURCHASE_FUTURES", producers[0]))

            # Option J: Sub-Lease Spare Room to Landless Tenant
            landless = [p for p in peers if p.wealth >= 1.50 and getattr(p, "rented_lodging_room_id", None) is None and getattr(p, "home_location_id", None) is None]
            if landless and npc.wealth >= 20.0:
                score_sub = (p_generosity * 35.0) + (r_sat * 10.0)
                reinvest_options.append((score_sub, "SUBLEASE_ROOM", landless[0]))

            # Option K: Secondary Debt Note Purchase
            lenders = [p for p in peers if p.wealth >= 10.0 and p.has_capability("BARGAINING")]
            if lenders and npc.wealth >= 15.0:
                score_debt = (p_conscientiousness * 35.0) + (r_sat * 12.0)
                reinvest_options.append((score_debt, "BUY_SECONDARY_DEBT", lenders[0]))

            # Option L: Business Equity Share Purchase
            master_v = [p for p in local_peers if float(getattr(p, "wealth", 0.0)) >= 30.0 and hasattr(p, "skills")]
            if master_v and npc.wealth >= 15.0:
                score_eq = (p_openness * 35.0) + (r_sat * 12.0)
                reinvest_options.append((score_eq, "BUY_EQUITY_SHARES", master_v[0]))

            # Option M: Piece-Rate Apprentice Subcontracting
            apprentices = [p for p in local_peers if getattr(p, "economic_role", "") in ("UNSKILLED_LABOR", "APPRENTICE") or float(getattr(p, "wealth", 0.0)) < 8.0]
            if apprentices and npc.wealth >= 12.0:
                score_subc = (p_conscientiousness * 40.0) + (r_sat * 10.0)
                reinvest_options.append((score_subc, "PIECE_RATE_SUBCONTRACT", apprentices[0]))

            # Option N: Commission Custom Non-Functional Estate Aesthetic Feature
            sculptors = [p for p in peers if p.has_capability("MASONRY") or p.has_capability("CARPENTRY") or getattr(p, "occupation", "").lower() in ("mason", "carpenter")]
            if sculptors and npc.wealth >= 30.0:
                score_aes = (p_openness * 45.0) + (p_extraversion * 25.0) + (r_sat * 15.0)
                reinvest_options.append((score_aes, "COMMISSION_ESTATE_AESTHETIC", sculptors[0]))

            # Option O: Sponsor Civic Legacy Contest
            if npc.wealth >= 25.0:
                score_leg = (p_extraversion * 45.0) + (p_generosity * 30.0) + (r_sat * 15.0)
                reinvest_options.append((score_leg, "SPONSOR_LEGACY_CONTEST", peers[0] if peers else npc))

            # Option P: Bid Municipal Tax Farming Rights
            if not getattr(npc, "has_active_tax_farm_contract", False) and npc.wealth >= 35.0:
                score_tf = (p_conscientiousness * 40.0) + (r_sat * 15.0)
                reinvest_options.append((score_tf, "BID_TAX_FARMING", npc))

            if reinvest_options:
                reinvest_options.sort(key=lambda x: x[0], reverse=True)
                best_op = reinvest_options[0]
                op_type = best_op[1]

                if op_type == "PUBLIC_WORKS":
                    res = ActionRegistry.commission_municipal_public_works(npc, best_op[2], "INFRASTRUCTURE_REPAIR", payment_gold=4.00, context=context)
                    if res.get("success"):
                        return "COMMISSION_MUNICIPAL_PUBLIC_WORKS"
                elif op_type == "HIRE_ASSISTANT":
                    res = ActionRegistry.hire_business_assistant(npc, best_op[2], wage_gold=3.00, context=context)
                    if res.get("success"):
                        return "HIRE_BUSINESS_ASSISTANT"
                elif op_type == "CRAFT_GOODS":
                    res = ActionRegistry.commission_private_artisan_craft(npc, best_op[2], best_op[3], fee_gold=5.00, context=context)
                    if res.get("success"):
                        return "COMMISSION_PRIVATE_ARTISAN_CRAFT"
                elif op_type == "LOAN":
                    credit_eng = context.get_service("micro_credit_engine") if hasattr(context, "get_service") else None
                    if credit_eng and hasattr(credit_eng, "issue_loan"):
                        loan_res = credit_eng.issue_loan(npc, best_op[2], principal_gold=8.00, interest_rate=0.10, term_ticks=2880, context=context, current_tick=tick)
                        if loan_res and loan_res.get("status") == "ACTIVE":
                            return "ISSUE_MICRO_CREDIT_LOAN"
                elif op_type == "SPONSOR_EXPEDITION":
                    res = ActionRegistry.sponsor_dungeon_expedition(npc, best_op[2], context=context)
                    if res.get("success"):
                        return f"SPONSOR_DUNGEON_EXPEDITION_{res.get('outcome', 'EXECUTED')}"
                elif op_type == "UPGRADE_PRESERVATION":
                    res = ActionRegistry.upgrade_facility_preservation(npc, best_op[2], context=context)
                    if res.get("success"):
                        return "UPGRADE_FACILITY_PRESERVATION"
                elif op_type == "UPGRADE_TOOLING":
                    res = ActionRegistry.upgrade_quality_tooling(npc, best_op[2], context=context)
                    if res.get("success"):
                        return "UPGRADE_QUALITY_TOOLING"
                elif op_type == "UPGRADE_COMFORT":
                    res = ActionRegistry.upgrade_facility_comfort(npc, best_op[2], context=context)
                    if res.get("success"):
                        return "UPGRADE_FACILITY_COMFORT"
                elif op_type == "PURCHASE_FUTURES":
                    res = ActionRegistry.purchase_futures_contract(npc, best_op[2], context=context)
                    if res.get("success"):
                        return "PURCHASE_FUTURES_CONTRACT"
                elif op_type == "SUBLEASE_ROOM":
                    res = ActionRegistry.sublease_room_to_tenant(npc, best_op[2], context=context)
                    if res.get("success"):
                        return "SUBLEASE_ROOM_TO_TENANT"
                elif op_type == "BUY_SECONDARY_DEBT":
                    res = ActionRegistry.resell_secondary_debt_note(best_op[2], npc, "debt_note_1", context=context)
                    if res.get("success"):
                        return "BUY_SECONDARY_DEBT_NOTE"
                elif op_type == "BUY_EQUITY_SHARES":
                    res = ActionRegistry.issue_equity_shares(best_op[2], npc, context=context)
                    if res.get("success"):
                        return "BUY_EQUITY_SHARES"
                elif op_type == "PIECE_RATE_SUBCONTRACT":
                    res = ActionRegistry.post_piece_rate_subcontract(npc, best_op[2], "SUB_ASSEMBLY", context=context)
                    if res.get("success"):
                        return "POST_PIECE_RATE_SUBCONTRACT"
                elif op_type == "COMMISSION_ESTATE_AESTHETIC":
                    res = ActionRegistry.commission_estate_aesthetic_feature(npc, best_op[2], "CARVED_OAK_MANTEL", context=context)
                    if res.get("success"):
                        return "COMMISSION_ESTATE_AESTHETIC_FEATURE"
                elif op_type == "SPONSOR_LEGACY_CONTEST":
                    res = ActionRegistry.sponsor_civic_legacy_contest(npc, "FOLK_BALLAD_PAGEANT", context=context)
                    if res.get("success"):
                        return "SPONSOR_CIVIC_LEGACY_CONTEST"
                elif op_type == "BID_TAX_FARMING":
                    res = ActionRegistry.bid_tax_farming_contract(npc, context=context)
                    if res.get("success"):
                        return "BID_TAX_FARMING_CONTRACT"

        # Dynamic Maintenance Checks: Gear or furniture repair evaluated via utility
        if float(getattr(npc, "wealth", 0.0)) >= 2.0 and hasattr(context, "npcs"):
            worn_items = [i for i in getattr(npc, "inventory", []) if getattr(i, "durability", 100.0) < 85.0]
            if worn_items:
                peers = [p for p in context.npcs.values() if p.id != npc.id and p.location_id == npc.location_id and getattr(p, "is_alive", True)]
                artisan = next((p for p in peers if p.has_capability("SMITHING") or p.has_capability("TAILOR") or p.has_capability("CARPENTRY") or p.has_capability("CRAFTING")), None)
                if artisan:
                    res = ActionRegistry.repair_garments_and_gear(npc, artisan, worn_items[0], fee_gold=1.50, context=context)
                    if res.get("success"):
                        return "REPAIR_GARMENTS_AND_GEAR"

            # Property Owner Structural Building Repair (Owners restore integrity & rental value; tenants do not pay!)
            if float(getattr(npc, "wealth", 0.0)) >= 5.0 and hasattr(context, "settlements"):
                owned_bldgs = []
                for sett in context.settlements.values():
                    for bldg in sett.buildings.values():
                        if bldg.owner_id == npc.id and bldg.structural_integrity < 85.0:
                            owned_bldgs.append(bldg)
                if owned_bldgs:
                    peers = [p for p in context.npcs.values() if p.id != npc.id and getattr(p, "is_alive", True)]
                    artisan = next((p for p in peers if p.has_capability("CARPENTRY") or p.has_capability("MASONRY") or p.has_capability("CRAFTING")), None)
                    if artisan:
                        res = ActionRegistry.repair_building_structure(npc, artisan, owned_bldgs[0], fee_gold=4.00, context=context)
                        if res.get("success"):
                            return "REPAIR_BUILDING_STRUCTURE"

            if context and hasattr(context, "objects"):
                worn_objs = [o for o in context.objects.values() if o.location_id == npc.location_id and getattr(o, "durability", 100.0) < 85.0]
                if worn_objs:
                    peers = [p for p in context.npcs.values() if p.id != npc.id and p.location_id == npc.location_id and getattr(p, "is_alive", True)]
                    carpenter = next((p for p in peers if p.has_capability("CARPENTRY") or p.has_capability("CRAFTING") or p.has_capability("SMITHING")), None)
                    if carpenter:
                        res = ActionRegistry.repair_room_furniture(npc, carpenter, worn_objs[0], fee_gold=2.50, context=context)
                        if res.get("success"):
                            return "REPAIR_ROOM_FURNITURE"

        # Check Dynamic Attire Upgrade & Living Standards Improvement
        hh_eng = context.get_service("household_economy_engine") if (context and hasattr(context, "get_service")) else None
        if not hh_eng:
            from src.society.household_economy import HouseholdEconomyEngine
            hh_eng = HouseholdEconomyEngine.get_instance()

        eff_wealth = hh_eng.get_total_available_wealth(npc, context) if hasattr(hh_eng, "get_total_available_wealth") else float(npc.wealth)
        curr_attire = getattr(npc, "attire_style_id", "COARSE_PAUPER_RAGS")

        # DYNAMIC AGENT AUTONOMY: Continuous Attire Utility without arbitrary hardcoded wealth gates
        # NPC evaluates status satisfaction deficit, personality vanity, and affordability
        feelings = getattr(npc, "feelings", {}) or {}
        p = getattr(npc, "personality", {}) or {}
        ancillary_drives = getattr(npc, "ancillary_drives", {}) or {}

        status_sat = float(feelings.get("status_satisfaction", 50.0))
        vanity = float(p.get("extraversion", 0.5)) * 0.5 + float(p.get("openness", 0.5)) * 0.5
        exhibitionism = float(ancillary_drives.get("exhibitionism", 0.0)) / 100.0

        target_upgrade = None
        # Evaluate candidate styles based on affordability and personality appeal
        if eff_wealth >= 35.0 and curr_attire != "PATRICIAN_VELVET_ROBES":
            desire_score = ((100.0 - status_sat) * 0.40) + (vanity * 35.0) + (eff_wealth / 35.0 * 10.0)
            if desire_score >= 35.0:
                target_upgrade = "PATRICIAN_VELVET_ROBES"
        elif eff_wealth >= 30.0 and exhibitionism >= 0.25 and curr_attire != "COURTESAN_SCANDALOUS_BODICE":
            target_upgrade = "COURTESAN_SCANDALOUS_BODICE"
        elif eff_wealth >= 12.0 and curr_attire == "COARSE_PAUPER_RAGS":
            desire_score = ((100.0 - status_sat) * 0.50) + (eff_wealth / 12.0 * 15.0)
            if desire_score >= 25.0:
                target_upgrade = "WORKSHOP_APRON_SUIT"

        if target_upgrade and hasattr(context, "npcs"):
            peers = [p for p in context.npcs.values() if p.id != npc.id and p.location_id == npc.location_id and getattr(p, "is_alive", True)]
            merchant = next((p for p in peers if p.has_capability("TAILOR") or p.has_capability("MERCHANT") or getattr(p, "occupation", "").lower() in ("merchant", "tailor", "notary")), None)
            res = ActionRegistry.purchase_and_equip_attire(npc, target_attire_style_id=target_upgrade, merchant=merchant, context=context)
            if res.get("success"):
                return "PURCHASE_UPGRADED_ATTIRE" 

class SocializeDriveStrategy(IDriveStrategy):
    def execute(self, npc: NPC, context: Any, tick: int, time_iso: str, hour: int, locations: Dict[str, str]) -> str:
        # Check active rivals in room
        peers = [p for p in context.npcs.values() if p.id != npc.id and p.location_id == npc.location_id and getattr(p, "is_alive", True)] if hasattr(context, "npcs") else []
        grudge_eng = context.get_service("memory_grudge_engine") if hasattr(context, "get_service") else None
        has_active_rival = any(grudge_eng.has_grudge_against(npc.id, p.id, context) for p in peers) if (grudge_eng and peers) else False

        # Sponsor Communal Feast if wealthy & generous/extraverted and NOT co-located with active rival
        if not has_active_rival and float(getattr(npc, "wealth", 0.0)) >= 35.0 and hasattr(context, "npcs"):
            p_profile = getattr(npc, "personality", {}) or {}
            generosity = float(getattr(npc, "social_profile", {}).get("moral_values", {}).get("generosity", 0.5)) if isinstance(getattr(npc, "social_profile", None), dict) else 0.5
            extraversion = float(p_profile.get("extraversion", 0.5))
            if generosity >= 0.50 or extraversion >= 0.55:
                tavernier = next((p for p in peers if p.has_capability("HOSPITALITY") or p.has_capability("BAKING")), None)
                if tavernier and len(peers) >= 2:
                    res = ActionRegistry.sponsor_communal_feast(npc, tavernier, budget_gold=6.00, context=context)
                    if res.get("success"):
                        return "SPONSOR_COMMUNAL_FEAST"
        # Check Rumor-Driven Spousal Suspicion & Investigation Loop
        spouse_id = npc.social_profile.get("spouse_id") if hasattr(npc, "social_profile") else None
        suspicion_val = float(npc.get_feeling("suspicion"))
        sp_profile = getattr(npc, "social_profile", {}) or {}
        evidence_score = float(sp_profile.get("suspicion_evidence_score", 0.0))

        rom_eng = context.get_service("affinity_link_engine") if hasattr(context, "get_service") else None
        if spouse_id and (suspicion_val >= 18.0 or evidence_score >= 15.0) and hasattr(context, "npcs"):
            unfaithful_spouse = context.npcs.get(spouse_id)
            if unfaithful_spouse and getattr(unfaithful_spouse, "is_alive", True):
                peers_present = [
                    p for p in context.npcs.values()
                    if p.id != npc.id and p.location_id == npc.location_id and getattr(p, "is_alive", True)
                ]
                if evidence_score >= 50.0:
                    # DYNAMIC AGENT AUTONOMY: Softmax Utility Resolution for Spousal Betrayal
                    # Replaces rigid trait branches with continuous multi-attribute utility sampling
                    p_prof = getattr(npc, "personality", {}) or {}
                    sp_values = getattr(npc, "social_profile", {}).get("moral_values", {}) or {}
                    feelings = getattr(npc, "feelings", {}) or {}

                    agreeable = float(p_prof.get("agreeableness", 0.5))
                    conscientious = float(p_prof.get("conscientiousness", 0.5))
                    honor = float(sp_values.get("honor", 0.5))
                    piety = float(sp_values.get("piety", 0.5))
                    resentment = float(feelings.get("resentment", 0.0)) / 100.0
                    indignation = float(feelings.get("indignation", 0.0)) / 100.0

                    sp_bond = rom_eng.get_or_create_bond(npc.id, unfaithful_spouse.id, context=context) if rom_eng else None
                    affinity_metric_a = float(sp_bond.affinity_metric_a) / 100.0 if sp_bond else 0.2

                    # Utility Candidates
                    u_reconcile = (agreeable * 35.0) + (affinity_metric_a * 30.0) + (piety * 20.0) - (resentment * 25.0)
                    u_lawsuit = (conscientious * 35.0) + (honor * 25.0) + (evidence_score * 0.20) - (affinity_metric_a * 15.0)
                    u_estrange = (resentment * 35.0) + (indignation * 25.0) - (agreeable * 20.0)

                    import math
                    temp = 12.0
                    exp_r = math.exp(max(-10.0, min(10.0, u_reconcile / temp)))
                    exp_l = math.exp(max(-10.0, min(10.0, u_lawsuit / temp)))
                    exp_e = math.exp(max(-10.0, min(10.0, u_estrange / temp)))
                    tot_exp = exp_r + exp_l + exp_e

                    p_r = exp_r / tot_exp
                    p_l = exp_l / tot_exp

                    rng_stream = context.get_stream("spousal_resolution", npc.id) if hasattr(context, "get_stream") else (context.random if context else None)
                    roll = rng_stream.random() if rng_stream else 0.5

                    if roll < p_r:
                        # Reconcile / Counseling Candidate
                        priest = next((p for p in peers_present if p.has_capability("PASTORAL")), None)
                        if priest:
                            ActionRegistry.seek_spiritual_confession(npc, priest, context)
                            npc.adjust_feeling("suspicion", -25.0)
                            sp_profile["suspicion_evidence_score"] = max(0.0, evidence_score - 25.0)
                            npc.record_biographical_entry(tick, time_iso, "PASTORAL_MARRIAGE_COUNSELING", f"Sought pastoral guidance from {priest.name} to address marital strain with {unfaithful_spouse.name}.")
                            return "PASTORAL_MARRIAGE_COUNSELING"
                        else:
                            npc.adjust_feeling("grief", 20.0)
                            npc.adjust_feeling("suspicion", -15.0)
                            npc.record_biographical_entry(tick, time_iso, "PRIVATE_MARRIAGE_CONFRONTATION", f"Confronted {unfaithful_spouse.name} in emotional distress, seeking answers and marital reconciliation.")
                            return "PRIVATE_MARRIAGE_CONFRONTATION"
                    elif roll < (p_r + p_l):
                        # DisputeCase Candidate
                        court_eng = context.get_service("arbitration_dispute_engine") if hasattr(context, "get_service") else None
                        if court_eng and hasattr(court_eng, "file_lawsuit"):
                            court_eng.file_lawsuit(
                                plaintiff=npc,
                                defendant=unfaithful_spouse,
                                lawsuit_type="MARITAL_INFIDELITY_AND_BETRAYAL",
                                evidence_score=evidence_score,
                                context=context,
                                current_tick=tick
                            )
                        npc.social_profile["spouse_id"] = None
                        unfaithful_spouse.social_profile["spouse_id"] = None
                        if sp_bond:
                            from src.society.affinity_link import RelationshipStage
                            sp_bond.stage = RelationshipStage.ESTRANGED
                            sp_bond.trust = 0.0
                        npc.adjust_feeling("suspicion", -50.0)
                        sp_profile["suspicion_evidence_score"] = 0.0
                        npc.record_biographical_entry(tick, time_iso, "SPOUSAL_DIVORCE_CONFRONTATION", f"Confronted {unfaithful_spouse.name} with evidence of betrayal, dissolving marital vows and initiating civil litigation.")
                        return "SPOUSAL_DIVORCE_CONFRONTATION"
                    else:
                        # Direct Estrangement Candidate
                        npc.social_profile["spouse_id"] = None
                        unfaithful_spouse.social_profile["spouse_id"] = None
                        if sp_bond:
                            from src.society.affinity_link import RelationshipStage
                            sp_bond.stage = RelationshipStage.ESTRANGED
                            sp_bond.trust = 0.0
                        npc.adjust_feeling("resentment", 35.0)
                        npc.adjust_feeling("suspicion", -50.0)
                        sp_profile["suspicion_evidence_score"] = 0.0
                        npc.record_biographical_entry(tick, time_iso, "SPOUSAL_ESTRANGEMENT", f"Estranged from {unfaithful_spouse.name} following evidence of unfaithfulness.")
                        return "SPOUSAL_ESTRANGEMENT" 

                if unfaithful_spouse.location_id != npc.location_id:
                    spy_res = ActionRegistry.spy_on_unfaithful_spouse(npc, unfaithful_spouse, context=context)
                    if spy_res.get("success"):
                        return "SPY_ON_UNFAITHFUL_SPOUSE"
                elif peers_present:
                    other_peers = [p for p in peers_present if p.id != unfaithful_spouse.id]
                    if other_peers:
                        interr_res = ActionRegistry.interrogate_peer_about_spouse(npc, other_peers[0], unfaithful_spouse, context=context)
                        if interr_res.get("success"):
                            return "INTERROGATE_PEER_ABOUT_SPOUSE"
        """
        Relationship-Weighted Socializing:
        Fulfillment, stress relief, and feelings scale dynamically based on WHO is in the room.
        - Friends/Lovers: High contentment gain, strong stress & loneliness relief.
        - Rivals/Enemies/Grudges: Ineffective socialization, increases stress and vigilance.
        - Modesty is a two-way street: Proposers will not propose interaction_b in rooms they themselves
          find public/uncomfortable; instead, they propose retiring together to private bedchambers.
        """
        op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None
        grudge_eng = context.get_service("memory_grudge_engine") if hasattr(context, "get_service") else None

        peers = [
            n for n in context.npcs.values()
            if n.id != npc.id and n.location_id == npc.location_id and getattr(n, "is_alive", True)
        ] if hasattr(context, "npcs") else []

        avg_affinity = 0.0
        has_active_rival = False

        if peers:
            affinities = []
            for p in peers:
                net_op = op_eng.get_net_opinion(npc.id, p.id) if op_eng and hasattr(op_eng, "get_net_opinion") else 0.0
                if grudge_eng and hasattr(grudge_eng, "has_grudge_against") and grudge_eng.has_grudge_against(npc.id, p.id):
                    net_op -= 50.0
                    has_active_rival = True
                affinities.append(net_op)
            avg_affinity = sum(affinities) / len(affinities)

        # If no peers present in the room, agent evaluates solitary hobbies dynamically over room affordances & mood
        if not peers:
            p = getattr(npc, "personality", {}) or {}
            openness = float(p.get("openness", 0.5))
            cons = float(p.get("conscientiousness", 0.5))
            ext = float(p.get("extraversion", 0.5))
            grief_val = float(npc.get_feeling("grief"))
            guilt_val = float(npc.get_feeling("guilt"))
            r_low = (npc.location_id or "").lower()

            hobby_candidates = []

            # 1. Botanical Foraging (Outdoor affordance + creative/botanical interest)
            if any(k in r_low for k in ("square", "plaza", "field", "garden", "quay", "road", "street")) and openness >= 0.60:
                score_forage = (openness * 20.0) + 5.0
                hobby_candidates.append((score_forage, "herbal_foraging_botany", "HERBAL_FORAGING_BOTANY"))

            # 2. Calligraphy & Journaling (Writing affordance + high openness/conscientiousness OR high grief/guilt catharsis)
            if (openness >= 0.65 and cons >= 0.65) or grief_val > 25.0 or guilt_val > 25.0:
                score_journal = (openness * 15.0) + (cons * 15.0) + (grief_val * 0.30) + (guilt_val * 0.30)
                hobby_candidates.append((score_journal, "calligraphy_journaling", "CALLIGRAPHY_JOURNALING"))

            # 3. Wood Whittling (Workshop / craft affordance + high conscientiousness/openness)
            if any(k in r_low for k in ("shop", "loft", "workshop")) and cons >= 0.65 and openness >= 0.55:
                score_whittle = (cons * 18.0) + (openness * 12.0)
                hobby_candidates.append((score_whittle, "wood_carving_whittling", "WOOD_CARVING_WHITTLING"))

            # 4. Lute Minstrelsy (Expressive music affordance + high extraversion/openness)
            if ext >= 0.65 and openness >= 0.60:
                score_lute = (ext * 20.0) + (openness * 15.0)
                hobby_candidates.append((score_lute, "lute_minstrelsy", "LUTE_MINSTRELSY"))

            # 5. Solitary Reflection (Baseline for unexpressed agents)
            hobby_candidates.append((15.0, "solitary_reflection", "SOLITARY_REFLECTION"))

            hobby_candidates.sort(key=lambda x: x[0], reverse=True)
            chosen_hobby = hobby_candidates[0]

            if chosen_hobby[1] != "solitary_reflection":
                ActionRegistry.engage_personal_hobby(npc, chosen_hobby[1], context)
                return chosen_hobby[2]
            else:
                npc.adjust_feeling("loneliness", 3.0)
                return "SOLITARY_REFLECTION" 

        # Scale outcomes based on affinity
        if has_active_rival or avg_affinity < -20.0:
            social_gain = 10.0
            stress_delta = 8.0
            contentment_delta = -5.0
            loneliness_delta = -5.0
        elif avg_affinity > 25.0:
            social_gain = 35.0
            stress_delta = -12.0
            contentment_delta = 10.0
            loneliness_delta = -20.0
        else:
            social_gain = 25.0
            stress_delta = -6.0
            contentment_delta = 6.0
            loneliness_delta = -10.0

        npc.needs["social"] = min(100.0, npc.needs.get("social", 50.0) + social_gain)
        npc.adjust_feeling("stress", stress_delta)
        npc.adjust_feeling("loneliness", loneliness_delta)
        npc.adjust_feeling("contentment", contentment_delta)

        # Epistemic Engine & Relational Social Prioritization
        ep_eng = context.get_service("epistemic_engine") if hasattr(context, "get_service") else None
        if ep_eng and peers:
            peers.sort(key=lambda p: ep_eng.calculate_relational_priority(npc, p, context), reverse=True)

        # Ambient communication, prestige gear perception & gossip diffusion during social interactions
        info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
        if peers:
            partner = peers[0]
            ActionRegistry.notice_luxury_and_prestige_gear(npc, partner, context)
            ActionRegistry.notice_luxury_and_prestige_gear(partner, npc, context)
            if info_eng:
                info_eng.share_gossip(npc, partner, context, tick)

            # DYNAMIC DUAL-TIER OVERTON MEMETIC DISSEMINATION
            cul_eng = context.get_service("culture_and_memetics_engine") if hasattr(context, "get_service") else None
            if cul_eng and hasattr(cul_eng, "memes") and cul_eng.memes:
                occ_title = (getattr(npc, "occupation", "") or "").lower()
                from src.configuration.settings import SettingsRegistry
                voc_groups = SettingsRegistry.get_instance().get("occupations").get("vocation_groups", {})
                orator_roles = voc_groups.get("clergy_roles", []) + voc_groups.get("civic_officials", []) + ["bard"]
                is_orator = any(r in occ_title for r in orator_roles) or npc.has_capability("PASTORAL")
                last_oration = getattr(npc, "_last_oration_tick", -9999)

                # Public Orators select topics that are currently MAINSTREAM or DEBATABLE in community Overton Window!
                if is_orator and (tick - last_oration) >= 2880:
                    npc._last_oration_tick = tick
                    # Select candidate public memes supported by speaker vocation and current Overton consensus
                    if "priest" in occ_title or "clergy" in occ_title or "monk" in occ_title or npc.has_capability("PASTORAL"):
                        chosen_meme = "MEME_DEVOUT_MONASTICISM" if cul_eng.is_meme_mainstream("MEME_DEVOUT_MONASTICISM") else "MEME_ASCETIC_CHASTITY"
                    elif "mayor" in occ_title or "magistrate" in occ_title:
                        chosen_meme = "MEME_MERCANTILE_CAPITALISM"
                    else:
                        chosen_meme = "MEME_POPULIST_EGALITARIANISM"
                    ActionRegistry.deliver_public_oration_or_sermon(npc, chosen_meme, context=context)
                else:
                    # ZERO-CODE COUPLING & SOFTMAX CHOICE: Selects meme dynamically across ALL data-driven memes!
                    chosen_dyadic = cul_eng.select_dyadic_meme_softmax(npc, partner, context=context)
                    ActionRegistry.exchange_ideological_ideas(npc, partner, chosen_dyadic, context=context)

            if ep_eng:
                from src.society.epistemic_engine import VisibilityTier
                thread = ep_eng.get_dyadic_thread(npc.id, partner.id)
                working_mem = ep_eng.get_active_working_memory(npc, tick)
                for trace in working_mem:
                    atom = trace.atom
                    if atom.atom_id not in thread.discussed_atom_ids:
                        can_share = False
                        if atom.visibility == VisibilityTier.PUBLIC_SETTLEMENT:
                            can_share = True
                        elif atom.visibility == VisibilityTier.PRIVATE_DYADIC and avg_affinity >= 10.0:
                            can_share = True
                        elif atom.visibility == VisibilityTier.CONFIDENTIAL and avg_affinity >= 30.0:
                            can_share = True
                        elif atom.visibility == VisibilityTier.SECRET and avg_affinity >= 50.0:
                            can_share = True

                        if can_share:
                            ep_eng.impart_knowledge(partner, atom, tick, salience=0.9, confided_by_id=npc.id)
                            ep_eng.record_dyadic_exchange(npc, partner, atom, context, tick)
                            break

        # Dyadic Courtship Affinity Accumulation for Single NPCs socializing in gathering hubs
        rom_eng = context.get_service("affinity_link_engine") if hasattr(context, "get_service") else None
        if rom_eng and peers:
            spouse_id = npc.social_profile.get("spouse_id") if hasattr(npc, "social_profile") else None
            partner_id = npc.social_profile.get("partner_id") if hasattr(npc, "social_profile") else None
            if not spouse_id and not partner_id:
                for p in peers:
                    p_sp = p.social_profile.get("spouse_id") if hasattr(p, "social_profile") else None
                    p_pa = p.social_profile.get("partner_id") if hasattr(p, "social_profile") else None
                    if not p_sp and not p_pa:
                        bond = rom_eng.get_or_create_bond(npc.id, p.id, context=context)
                        ext_a = float(npc.personality.get("extraversion", 0.5)) if hasattr(npc, "personality") else 0.5
                        ext_b = float(p.personality.get("extraversion", 0.5)) if hasattr(p, "personality") else 0.5
                        aff_boost = round(0.45 * (0.8 + (ext_a + ext_b) * 0.4), 2)
                        attr_boost = round(0.35 * (0.8 + (ext_a + ext_b) * 0.4), 2)
                        bond.affinity_metric_a = min(100.0, bond.affinity_metric_a + aff_boost)
                        bond.physical_attraction = min(100.0, bond.physical_attraction + attr_boost)

                        from src.society.affinity_link import RelationshipStage
                        if bond.affinity_metric_a >= 50.0 and bond.stage in (RelationshipStage.ACQUAINTANCE, RelationshipStage.CRUSH):
                            bond.stage = RelationshipStage.BETROTHED
                            npc.social_profile["partner_id"] = p.id
                            p.social_profile["partner_id"] = npc.id
                        elif bond.affinity_metric_a >= 25.0 and bond.stage == RelationshipStage.ACQUAINTANCE:
                            bond.stage = RelationshipStage.CRUSH
                        break

        # Autonomous AffinityTier & InteractionB Engagement (Spousal Loyalty vs Extra-Marital Temptation)
        rom_eng = context.get_service("affinity_link_engine") if hasattr(context, "get_service") else None
        if rom_eng and peers:
            partner_cand = None
            spouse_id = npc.social_profile.get("spouse_id") if hasattr(npc, "social_profile") else None
            partner_id = npc.social_profile.get("partner_id") if hasattr(npc, "social_profile") else None

            # Check if actor is in a committed relationship/marriage
            main_partner_id = spouse_id or partner_id
            spouse_in_room = next((p for p in peers if p.id == main_partner_id), None)

            drive_p = float(npc.get_feeling("drive_p"))
            titill = float(npc.get_feeling("titillation"))
            vices_cfg = getattr(npc, "ancillary_drives", {}) or {}
            alcohol_d = float(vices_cfg.get("alcohol_dependence", 0.0)) if isinstance(vices_cfg, dict) else 0.0
            crime_p = float(getattr(npc, "social_profile", {}).get("crime_propensity", 0.0)) if isinstance(getattr(npc, "social_profile", None), dict) else 0.0

            # Assess marital satisfaction & temptation threshold
            is_tempted = False
            if main_partner_id:
                m_bond = rom_eng.get_or_create_bond(npc.id, main_partner_id, context=context)
                m_trust = m_bond.trust
                m_aff = m_bond.affinity_metric_a
                # Temptation triggers if marital bond is weak or if drive_p/alcohol/ancillary_drives/titillation exceed moral resistance
                if m_trust < 45.0 or m_aff < 45.0 or drive_p >= 30.0 or titill >= 20.0 or alcohol_d >= 15.0 or crime_p >= 0.30:
                    is_tempted = True

            # OverrideLeverage InteractionB Check: If actor holds hard tier_2_override influence_weight over a co-located peer
            coercive_eng = context.get_service("override_leverage_engine") if context and hasattr(context, "get_service") else None
            if coercive_eng and hasattr(coercive_eng, "get_leverage"):
                from src.society.override_leverage import LeverageTier, DemandType
                for p in peers:
                    lev = coercive_eng.get_leverage(npc.id, p.id)
                    if lev and getattr(lev, "tier", None) == LeverageTier.HARD_SINISTER and getattr(lev, "leverage_strength", 0.0) >= 30.0 and not lev.is_broken_retaliated:
                        c_res = coercive_eng.execute_coerced_demand(npc, p, DemandType.DEMAND_COERCED_INTIMACY, context, tick=tick)
                        if c_res.get("executed"):
                            npc.unmet_intimacy_tension = max(0.0, getattr(npc, "unmet_intimacy_tension", 10.0) - 35.0)
                            return "COERCED_INTIMACY_EXPLOITATION"

            if spouse_in_room and not is_tempted:
                # Loyal behavior: Choose spouse/partner
                partner_cand = spouse_in_room
            else:
                # Evaluate rival non-spouse peers for extra-marital flirting / secret affair if tempted or single
                rival_cands = []
                for p in peers:
                    if p.id != main_partner_id:
                        bond = rom_eng.get_or_create_bond(npc.id, p.id, context=context)
                        if bond.affinity_metric_a >= 20.0 or bond.physical_attraction >= 25.0 or drive_p >= 25.0 or titill >= 15.0 or alcohol_d >= 15.0:
                            rival_cands.append((bond.physical_attraction + bond.affinity_metric_a, p))

                if rival_cands:
                    rival_cands.sort(key=lambda x: x[0], reverse=True)
                    partner_cand = rival_cands[0][1]
                elif spouse_in_room:
                    partner_cand = spouse_in_room

            if partner_cand:
                bond = rom_eng.get_or_create_bond(npc.id, partner_cand.id, context=context)
                drive_p = float(npc.get_feeling("drive_p"))
                tension = float(getattr(npc, "unmet_intimacy_tension", 0.0))

                room_id = (npc.location_id or "").lower()
                priv_keywords = ["bedroom", "quarters", "loft", "cellar", "chambers", "cottage", "secluded"]
                is_private_room = any(k in room_id for k in priv_keywords)
                witnesses = [n for n in peers if n.id not in (npc.id, partner_cand.id)]

                # Check the actor's own comfort first! Modesty is a two-way street!
                actor_willing, actor_score, actor_reason = rom_eng.calculate_public_intimacy_willingness(
                    npc, len(witnesses), is_private_room, bond, context=context
                )

                # Check physiological energy and interaction_b tension (energy >= 20.0, drive_p/tension >= 15.0)
                actor_energy = float(npc.needs.get("energy", 100.0))
                has_intimacy_desire = (drive_p >= 15.0 or tension >= 15.0) and actor_energy >= 20.0

                if (is_private_room or actor_willing) and has_intimacy_desire:
                    if drive_p >= 20.0 or tension >= 20.0:
                        res = ActionRegistry.execute_private_interaction_channel_b(npc, partner_cand, current_tick=tick, context=context)
                        if res.get("success"):
                            npc.unmet_intimacy_tension = max(0.0, getattr(npc, "unmet_intimacy_tension", 10.0) - 35.0)
                            return "PRIVATE_INTERACTION_CHANNEL_B"
                    elif bond.affinity_metric_a >= 25.0:
                        ActionRegistry.public_affection_display(npc, partner_cand, context=context)
                        return "PUBLIC_AFFECTION_DISPLAY"
                else:
                    # Actor is modest in public: Do NOT propose interaction_b here! Propose retiring to quarters!
                    if drive_p >= 20.0 or tension >= 20.0:
                        invite_res = ActionRegistry.invite_to_private_quarters(npc, partner_cand, context=context)
                        if invite_res.get("success"):
                            return "INVITE_TO_PRIVATE_QUARTERS"
                    elif bond.affinity_metric_a >= 25.0:
                        ActionRegistry.public_affection_display(npc, partner_cand, context=context)
                        return "PUBLIC_AFFECTION_DISPLAY"

        # 2. Spiritual Confession or Companion Confiding for Guilty NPCs
        if float(npc.get_feeling("guilt")) >= 30.0:
            dil_eng = context.get_service("moral_dilemma_engine") if hasattr(context, "get_service") else None
            r_low = (npc.location_id or "").lower()
            if any(k in r_low for k in ("chapel", "sanctuary", "church")):
                priest = next((p for p in peers if p.has_capability("PASTORAL")), None)
                if priest:
                    conf_res = ActionRegistry.seek_spiritual_confession(npc, priest, context)
                    if conf_res.get("success"):
                        return "SPIRITUAL_CONFESSION"
            elif op_eng:
                high_trust_peer = next((p for p in peers if op_eng.get_net_opinion(npc.id, p.id) >= 60.0), None)
                if high_trust_peer:
                    confide_res = ActionRegistry.confide_secret(npc, high_trust_peer, "private transgressions", context)
                    if confide_res.get("success"):
                        return "CONFIDE_SECRET"

        # 3. Fraternal Social Club Gatherings
        club_eng = context.get_service("social_club_engine") if hasattr(context, "get_service") else None
        if club_eng and hasattr(club_eng, "clubs"):
            for club in club_eng.clubs.values():
                if npc.id in club.member_ids:
                    conclave = club_eng.evaluate_club_gathering(club.club_id, npc.location_id or "", context, tick)
                    if conclave and conclave.get("success"):
                        return "CLUB_GATHERING"

        # 3b. Transgressive Opportunism & Clandestine Mark Appraisal
        sp = getattr(npc, "social_profile", {}) or {}
        crime_prop = float(sp.get("crime_propensity", 0.0)) if isinstance(sp, dict) else 0.0
        moral_ero = float(getattr(npc, "moral_erosion", 10.0))

        if (crime_prop >= 0.40 or moral_ero >= 25.0) and peers:
            r_low = (npc.location_id or "").lower()
            if any(k in r_low for k in ("tavern", "inn", "square", "quay", "alley")) and float(getattr(npc, "wealth", 0.0)) >= 3.0:
                scav = next((p for p in peers if any(i.item_def_id in ("illicit_contraband", "narcotic_herb", "vice_substance") for i in getattr(p, "inventory", [])) or float(getattr(p.social_profile, "crime_propensity", 0.0)) > 0.40 or any(k in (getattr(p, "occupation", "") or "").lower() for k in ("scavenger", "smuggler", "outlaw"))), None)
                if scav:
                    sub_eng = context.get_service("ancillary_drive_engine") if hasattr(context, "get_service") else None
                    addict_rec = sub_eng.get_addiction_record(npc.id) if sub_eng else None
                    withdrawal = addict_rec.withdrawal_severity if addict_rec else 0.0
                    stress_val = float(npc.get_feeling("stress")) if hasattr(npc, "get_feeling") else 0.0
                    ancillary_drives = getattr(npc, "ancillary_drives", {}) or {}
                    vice_drive = float(ancillary_drives.get("vice_drive", 0.0)) if isinstance(ancillary_drives, dict) else 0.0

                    u_buy_contraband = (withdrawal * 0.50) + (stress_val * 0.30) + (vice_drive * 0.40) + (crime_prop * 25.0)
                    u_refrain = 35.0

                    if u_buy_contraband >= u_refrain:
                        cb_res = ActionRegistry.buy_contraband_substance(npc, scav, context)
                        if cb_res.get("success"):
                            return "BUY_CONTRABAND_SUBSTANCE"

            wealthy_mark = next((p for p in peers if float(getattr(p, "wealth", 0.0)) >= 50.0 and p.id != npc.id), None)
            if wealthy_mark:
                ancillary_drives = getattr(npc, "ancillary_drives", {}) or {}
                subterfuge = float(ancillary_drives.get("subterfuge", 10.0)) if isinstance(ancillary_drives, dict) else 10.0
                u_appraise = (crime_prop * 40.0) + (subterfuge * 0.8)
                if u_appraise >= 25.0:
                    mark_res = ActionRegistry.appraise_wealthy_mark(npc, context)
                    if mark_res.get("success"):
                        return "APPRAISE_WEALTHY_MARK" 

                # 3c. Active Multi-Tier OverrideLeverage Manipulation & InfluenceWeight Strategy
        if (crime_prop >= 0.50 or (moral_ero >= 40.0 and float(getattr(npc, "wealth", 50.0)) < 10.0)) and peers:
            # Select demand type dynamically based on current NPC drives & needs
            drive_p = float(npc.feelings.get("drive_p", 0.0)) if hasattr(npc, "feelings") else 0.0
            energy = float(npc.feelings.get("energy", 100.0)) if hasattr(npc, "feelings") else 100.0

            # Check if manipulator possesses hard evidence / dossier / telemetry_alert on peer before demanding resource_claim
            has_dossier = any(i.item_def_id == "item_blackmail_cipher_dossier" for i in getattr(npc, "inventory", []))

            # Dynamic Demand Selection based on Manipulator's Actual Active Deficits & Desires
            demand_scores = []
            npc_wealth = float(getattr(npc, "wealth", 0.0))
            is_homeless = getattr(npc, "home_location_id", None) is None and getattr(npc, "rented_lodging_room_id", None) is None

            # ResourceClaim Gold Score (if manipulator is low on wealth)
            if has_dossier:
                score_gold = max(0.0, (20.0 - npc_wealth) * 3.0) + 20.0
                demand_scores.append((score_gold, "DEMAND_GOLD_EXTORTION"))

            # Free Lodging Score (if manipulator is homeless)
            if is_homeless:
                demand_scores.append((50.0, "DEMAND_FREE_LODGING"))

            # Gratis Service Score (if manipulator runs a trade workshop needing supplies)
            if getattr(npc, "occupation", "") in ("Blacksmith", "Carpenter", "Baker", "Farmer", "Miller", "Weaver", "Mason"):
                demand_scores.append((35.0, "DEMAND_GRATIS_SERVICE"))

            # Coerced InteractionB Score (if manipulator has high drive_p & hard dossier)
            if drive_p >= 60.0 and has_dossier:
                demand_scores.append(((drive_p - 50.0) * 1.5, "DEMAND_COERCED_INTIMACY"))

            # Fallback soft favor
            demand_scores.append((10.0, "DEMAND_GRATIS_SERVICE"))

            demand_scores.sort(key=lambda x: x[0], reverse=True)
            selected_demand = demand_scores[0][1]

            for p in peers:
                if p.id == npc.id:
                    continue
                ext_res = ActionRegistry.execute_coercive_manipulation(npc, p, demand_type=selected_demand, demand_gold=12.0, context=context)
                if ext_res.get("success"):
                    return "EXECUTE_COERCIVE_MANIPULATION"

        # 4. Dynamic Leisure Recreation Contests & Tavern Wagers (Evaluates all registered games)
        game_eng = context.get_service("recreation_game_engine") if hasattr(context, "get_service") else None
        if game_eng and peers and float(getattr(npc, "wealth", 0.0)) >= 0.50:
            r_low = (npc.location_id or "").lower()
            valid_games = []
            for g_id, g_spec in game_eng.games.items():
                if any(pref in r_low for pref in g_spec.preferred_rooms):
                    valid_games.append(g_id)
            if not valid_games:
                valid_games = list(game_eng.games.keys())

            if valid_games:
                context.random.shuffle(valid_games)
                candidate_game = valid_games[0]
                shuffled_peers = list(peers)
                context.random.shuffle(shuffled_peers)
                for opp in shuffled_peers:
                    game_res = ActionRegistry.play_recreation_game(npc, opp, candidate_game, context)
                    if game_res.get("success"):
                        return f"PLAY_{candidate_game.upper()}"

        # Execute Spontaneous Ad-Hoc Social Circle if 2+ companions present
        if len(peers) >= 1:
            circle_res = ActionRegistry.execute_spontaneous_social_circle(npc, peers, context)
            if circle_res.get("success"):
                return "SPONTANEOUS_SOCIAL_CIRCLE"

        return "COMMUNITY_SOCIALIZE" 

class CommunalDiningDriveStrategy(IDriveStrategy):
    def execute(self, npc: NPC, context: Any, tick: int, time_iso: str, hour: int, locations: Dict[str, str]) -> str:
        # Dynamic Item-Specific Pricing & Sponsored Feast Check
        sponsored_feasts = getattr(context, "sponsored_feasts", {}) or {}
        is_sponsored_feast_active = (sponsored_feasts.get(npc.location_id, 0) >= tick)

        hunger = float(npc.needs.get("hunger", 0.0))
        innkeeper = context.find_npc_by_role(["innkeeper", "barkeep"]) if hasattr(context, "find_npc_by_role") else None
        treasury = getattr(context, "municipal_treasury", None)

        if is_sponsored_feast_active:
            # 1. SPONSORED FEAST: Patron eats & drinks for FREE (covered 100% by sponsor)
            h_relief = 45.0
            npc.needs["hunger"] = max(0.0, hunger - h_relief)
            npc.adjust_feeling("contentment", 15.0)
            npc.adjust_feeling("stress", -8.0)
            npc.needs["social"] = min(100.0, npc.needs.get("social", 50.0) + 30.0)
            return "COMMUNAL_DINING"

        # 2. NON-SPONSORED TAVERN CONSUMPTION: Price varies based on what customer ordered or setting override
        from src.configuration.settings import SettingsRegistry
        cul_cfg = SettingsRegistry.get_instance().get("culinary_economy") or {}
        cd_cfg = cul_cfg.get("communal_dining", {})
        custom_override_price = cd_cfg.get("tavern_meal_price_gold")

        sc_eng = context.get_service("supply_chain_engine") if hasattr(context, "get_service") else None
        consumed_commodity = "oakwood_ale" if hunger < 25.0 else "food_bread"

        # Rational Cost-Plus Profit Margin: Vendor ensures retail menu price covers acquisition cost + 30% margin
        unit_cost = 0.0
        if sc_eng and hasattr(sc_eng, "get_vendor_unit_cost"):
            unit_cost = sc_eng.get_vendor_unit_cost(innkeeper, consumed_commodity)

        if custom_override_price is not None and abs(float(custom_override_price) - 1.20) > 0.01:
            item_price = float(custom_override_price)
            h_relief = float(cd_cfg.get("hunger_relief", 35.0))
        elif hunger < 25.0:
            base_menu_price = 0.40
            item_price = max(base_menu_price, round(unit_cost * 1.30, 2))
            h_relief = 10.0
        elif hunger < 55.0:
            base_menu_price = 1.10
            item_price = max(base_menu_price, round(unit_cost * 1.30, 2))
            h_relief = 30.0
        else:
            base_menu_price = 2.20
            item_price = max(base_menu_price, round(unit_cost * 1.30, 2))
            h_relief = 50.0

        if npc.wealth >= item_price:
            npc.wealth = round(npc.wealth - item_price, 2)

            # Consume physical commodity stock at tavern (oakwood_ale / food_bread)
            sc_eng = context.get_service("supply_chain_engine") if hasattr(context, "get_service") else None
            if sc_eng and hasattr(sc_eng, "consume_stock"):
                consumed_commodity = "oakwood_ale" if item_price <= 0.50 else "food_bread"
                sc_eng.consume_stock(consumed_commodity, 1.0, room_id=npc.location_id)

            # Point-of-Sale Direct Tavern Trade: Innkeeper earns net revenue after civic sales tax
            tax = round(item_price * 0.08, 2)
            net_pay = max(0.0, round(item_price - tax, 2))

            if treasury and hasattr(treasury, "balance") and tax > 0:
                treasury.balance = round(treasury.balance + tax, 2)

            if innkeeper and innkeeper.id != npc.id:
                innkeeper.wealth = round(innkeeper.wealth + net_pay, 2)
                innkeeper.record_stat("career_earnings_gold", net_pay)

            npc.needs["hunger"] = max(0.0, hunger - h_relief)
            npc.adjust_feeling("stress", -6.0)
            npc.adjust_feeling("contentment", 8.0)
        else:
            # Cannot afford item; only receives taproom company without food
            npc.adjust_feeling("stress", 2.0)

        s_relief = 20.0
        npc.needs["social"] = min(100.0, npc.needs.get("social", 50.0) + s_relief)
        return "COMMUNAL_DINING" 

class DriveStrategyRegistry:
    def __init__(self):
        self.strategies: Dict[str, IDriveStrategy] = {
            "satisfy_hunger": HungerDriveStrategy(),
            "rest": RestDriveStrategy(),
            "work_production": WorkProductionDriveStrategy(),
            "socialize": SocializeDriveStrategy(),
            "communal_dining": CommunalDiningDriveStrategy(),
        }

    def execute_drive(self, chosen_drive: str, npc: NPC, context: Any, tick: int, time_iso: str, hour: int, locations: Dict[str, str]) -> str:
        strat = self.strategies.get(chosen_drive, self.strategies["rest"])
        return strat.execute(npc, context, tick, time_iso, hour, locations)
