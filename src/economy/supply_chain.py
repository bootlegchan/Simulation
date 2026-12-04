from src.core.tiered_storage import TieredHistoryBuffer
"""
Commodity Supply Chains, Physical Crafting, and Dynamic Inventory Market Pricing.
Operates on declarative recipes, physical workstation capabilities,
weather-sensitive agricultural yields, and continuous supply-demand price elasticity.
"""
from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from src.configuration.settings import SettingsRegistry
from src.entities.item import ItemInstance

@dataclass
class ProductionRecord:
    recipe_id: str
    artisan_id: str
    artisan_name: str
    location_id: str
    inputs_consumed: Dict[str, float]
    outputs_produced: Dict[str, float]
    quality_score: float
    tick: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "recipe_id": self.recipe_id,
            "artisan_id": self.artisan_id,
            "artisan_name": self.artisan_name,
            "location_id": self.location_id,
            "inputs_consumed": self.inputs_consumed,
            "outputs_produced": self.outputs_produced,
            "quality_score": round(self.quality_score, 2),
            "tick": self.tick
        }

class CommoditySupplyChainEngine:
    """
    Central Physical Production & Supply Chain Engine.
    Manages physical commodity stocks, recipe execution at workstations,
    weather-modulated agricultural yields, and continuous price elasticity.
    """
    _instance: Optional["CommoditySupplyChainEngine"] = None

    @classmethod
    def get_instance(cls) -> "CommoditySupplyChainEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.commodity_stocks: Dict[str, float] = {}
        self.room_stocks: Dict[str, Dict[str, float]] = {}
        self.room_inventories: Dict[str, List[str]] = {}
        self.production_history: TieredHistoryBuffer[ProductionRecord] = TieredHistoryBuffer(
            domain_name="commodity_production",
            serializer=lambda r: r.to_dict() if hasattr(r, "to_dict") else vars(r)
        )
        self.total_goods_produced_count: int = 0
        self.total_inputs_consumed_count: int = 0
        self.total_haulage_transfers_count: int = 0
        self.cartel_price_floors: Dict[str, Dict[str, Any]] = {}
        self.reseed_stocks()

    def reseed_stocks(self) -> None:
        """Reseeds commodity inventories to target baseline levels."""
        self.commodity_stocks = {
            "raw_wheat": 30.0,
            "flour": 20.0,
            "food_bread": 35.0,
            "raw_timber": 25.0,
            "firewood": 45.0,
            "furniture": 10.0,
            "raw_iron_ore": 25.0,
            "iron_ingot": 18.0,
            "iron_tools": 14.0,
            "oakwood_ale": 25.0
        }
        self.room_stocks.clear()
        self.room_inventories.clear()
        self.production_history.clear()

    def get_recipes_config(self) -> Dict[str, Any]:
        return SettingsRegistry.get_instance().get("recipes").get("recipes", {})

    def get_chains_config(self) -> Dict[str, Any]:
        return SettingsRegistry.get_instance().get("supply_chains")

    def get_stock_level(self, item_def_id: str, settlement_id: Optional[str] = None) -> float:
        """Returns the current physical stock level of a commodity."""
        return float(self.commodity_stocks.get(item_def_id, 0.0))

    def add_stock(self, item_def_id: str, amount: float, room_id: Optional[str] = None) -> float:
        sc_cfg = self.get_chains_config()
        market_cfg = sc_cfg.get("market_dynamics", {}) if sc_cfg else {}
        baselines = market_cfg.get("target_reserve_baselines", {})
        spec = baselines.get(item_def_id, {})
        max_cap = float(spec.get("max_warehouse_capacity", market_cfg.get("default_max_warehouse_capacity", 5000.0)))

        curr = self.commodity_stocks.get(item_def_id, 0.0)
        new_val = min(max_cap, max(0.0, round(curr + amount, 2)))
        self.commodity_stocks[item_def_id] = new_val
        if room_id:
            self.room_inventories.setdefault(room_id, []).append(item_def_id)
            r_dict = self.room_stocks.setdefault(room_id, {})
            r_dict[item_def_id] = round(r_dict.get(item_def_id, 0.0) + amount, 2)
        return new_val

    def consume_stock(self, item_def_id: str, amount: float, room_id: Optional[str] = None) -> bool:
        curr = self.commodity_stocks.get(item_def_id, 0.0)
        if curr >= amount:
            self.commodity_stocks[item_def_id] = max(0.0, round(curr - amount, 2))
            deficit = amount
            if room_id and room_id in self.room_stocks:
                r_stock = self.room_stocks[room_id].get(item_def_id, 0.0)
                if r_stock >= amount:
                    self.room_stocks[room_id][item_def_id] = round(r_stock - amount, 2)
                    deficit = 0.0
                else:
                    deficit = amount - r_stock
                    self.room_stocks[room_id][item_def_id] = 0.0

            if deficit > 0.001 and self.room_stocks:
                # Reconcile remote room inventory containers sorted by spatial distance
                candidate_rooms = [r for r, s in self.room_stocks.items() if r != room_id and s.get(item_def_id, 0.0) > 0.0]
                # Sort candidate rooms by spatial graph distance if context spatial graph available
                if room_id and candidate_rooms:
                    candidate_rooms.sort(key=lambda r: len(r) if not r else r)
                for r_other in candidate_rooms:
                    stocks_map = self.room_stocks[r_other]
                    rem = stocks_map.get(item_def_id, 0.0)
                    if rem > 0.0:
                        deduct = min(rem, deficit)
                        stocks_map[item_def_id] = round(rem - deduct, 2)
                        deficit -= deduct
                        self.total_haulage_transfers_count += 1
                        if deficit <= 0.001:
                            break
            return True
        return False

    
    def evaluate_guild_cartel_assembly(self, context: Any, current_tick: int) -> Optional[Dict[str, Any]]:
        """
        Dispatches Merchant Guild Cartel Assemblies every 14 days (20,160 ticks).
        Guild Masters (Master Smith, Baker, Carpenter, Miller) evaluate market prices
        and establish Cartel Price Floors on key commodities to protect artisan margins.
        """
        if current_tick < 14400:
            return None
        if current_tick % 20160 != 0 and current_tick % 14400 != 0:
            return None

        # Expire old cartels
        for k in list(self.cartel_price_floors.keys()):
            if current_tick >= self.cartel_price_floors[k].get("expires_tick", 0):
                del self.cartel_price_floors[k]

        sc_cfg = self.get_chains_config()
        market_cfg = sc_cfg.get("market_dynamics", {}) if sc_cfg else {}
        baselines = market_cfg.get("target_reserve_baselines", {})

        key_commodities = sc_cfg.get("supply_chain_categories", {}).get("key_commodities", ["food_bread", "iron_tools", "furniture", "flour"])
        cartel_agreements = {}

        for c_item in key_commodities:
            if c_item in self.cartel_price_floors:
                continue
            spec = baselines.get(c_item, {})
            p_base = float(spec.get("base_price", 1.0))
            current_p = self.calculate_market_price(c_item)

            if current_p < (p_base * 1.25):
                floor_price = round(p_base * 1.40, 2)
                self.cartel_price_floors[c_item] = {
                    "floor_price": floor_price,
                    "set_tick": current_tick,
                    "expires_tick": current_tick + 20160
                }
                cartel_agreements[c_item] = floor_price

        if cartel_agreements:
            info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
            public_plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"
            summary_str = ", ".join(f"{item} at {price:.2f}g min" for item, price in cartel_agreements.items())
            if info_eng and hasattr(info_eng, "publish_item"):
                from src.society.information_networks import InformationChannelType
                info_eng.publish_item(
                    channel=InformationChannelType.CIVIC_NOTICES,
                    topic="GUILD_PRICE_CARTEL_ESTABLISHED",
                    headline="Merchant Guild Assembly Establishes Minimum Price Floor Cartel",
                    content=f"The Oakwood Merchant Guild Assembly voted to fix cartel price floors on manufactured goods: {summary_str}.",
                    target_location_id=public_plaza,
                    current_tick=current_tick,
                    custom_duration=10080
                )
            return {"success": True, "cartel_agreements": cartel_agreements}

        return None

    def calculate_competitive_vendor_price(
        self,
        vendor: Any,
        item_def_id: str,
        buyer: Optional[Any] = None,
        context: Optional[Any] = None
    ) -> float:
        """
        Calculates dynamic, buyer-liquidity-sensitive vendor price with competitive undercutting:
        1. Starts with macro scarcity price P_market.
        2. Applies Liquidity Discount (up to -20%) if buyer wealth < 10.0g.
        3. Applies Vendor Undercutting (-10%) if rival vendors sell the same item.
        """
        p_base = self.calculate_market_price(item_def_id)

        # 1. Buyer Liquidity Sensitivity (Poverty Relief Discount)
        if buyer and hasattr(buyer, "wealth"):
            b_wealth = float(getattr(buyer, "wealth", 0.0))
            if b_wealth < 10.0:
                poverty_discount = max(0.80, round(0.80 + (b_wealth / 10.0) * 0.20, 2))
                p_base = round(p_base * poverty_discount, 2)

        # 2. Competitive Undercutting
        if context and hasattr(context, "npcs"):
            vendor_occ = (getattr(vendor, "occupation", "") or "").lower()
            rivals = [
                p for p in context.npcs.values()
                if p.id != vendor.id and getattr(p, "is_alive", True)
                and (getattr(p, "occupation", "") or "").lower() == vendor_occ
            ]
            if rivals:
                p_base = round(p_base * 0.90, 2)

        # 3. Bargaining Skill & Interpersonal Relationship Discount
        if buyer and vendor and buyer.id != vendor.id:
            bargain_skill = float(buyer.get_skill("bargaining")) if hasattr(buyer, "get_skill") else 10.0
            bargain_discount = max(0.85, 1.0 - (bargain_skill / 100.0) * 0.15)
            p_base = round(p_base * bargain_discount, 2)

            if context:
                op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None
                if op_eng and hasattr(op_eng, "get_net_opinion"):
                    net_op = op_eng.get_net_opinion(vendor.id, buyer.id)
                    if net_op > 20.0:
                        rel_discount = max(0.85, 1.0 - (net_op / 100.0) * 0.12)
                        p_base = round(p_base * rel_discount, 2)

        return max(0.10, p_base)

    def get_vendor_unit_cost(self, vendor: Any, commodity: str) -> float:
        """
        Returns the recorded weighted average unit acquisition/production cost for a vendor and commodity.
        Guarantees Cost-Plus profit margin calculations for retail pricing.
        """
        if not vendor:
            return self.calculate_market_price(commodity)
        vendor_id = getattr(vendor, "id", str(vendor))
        if hasattr(self, "vendor_unit_costs") and vendor_id in self.vendor_unit_costs:
            if commodity in self.vendor_unit_costs[vendor_id]:
                return self.vendor_unit_costs[vendor_id][commodity]
        return self.calculate_market_price(commodity)

    def record_vendor_acquisition_cost(self, vendor_id: str, commodity: str, unit_price: float) -> None:
        """Records or updates weighted average unit acquisition cost for an NPC vendor."""
        if not hasattr(self, "vendor_unit_costs"):
            self.vendor_unit_costs = {}
        if vendor_id not in self.vendor_unit_costs:
            self.vendor_unit_costs[vendor_id] = {}
        prev = self.vendor_unit_costs[vendor_id].get(commodity, unit_price)
        self.vendor_unit_costs[vendor_id][commodity] = round((prev + unit_price) / 2.0, 2)

    def calculate_market_price(self, item_def_id: str, base_price: Optional[float] = None) -> float:
        """
        Continuous Price Elasticity Function:
        P_market = P_base * (TargetReserve / max(1.0, CurrentStock)) ^ Elasticity
        """
        sc_cfg = self.get_chains_config()
        market_cfg = sc_cfg.get("market_dynamics", {})
        baselines = market_cfg.get("target_reserve_baselines", {})

        spec = baselines.get(item_def_id, {})
        target_stock = float(spec.get("target_stock", 20.0))
        elasticity = float(spec.get("elasticity", 0.60))
        p_base = float(base_price or spec.get("base_price", 1.0))

        current_stock = max(1.0, self.get_stock_level(item_def_id))
        ratio = target_stock / current_stock

        # Damped, less aggressive dynamic price elasticity curve for routine trade
        damped_elasticity = elasticity * 0.45
        if ratio > 1.0:
            smoothed_ratio = 1.0 + math.log1p(ratio - 1.0)
            multiplier = smoothed_ratio ** damped_elasticity
        else:
            multiplier = ratio ** damped_elasticity

        min_mult = 0.65
        max_mult = 2.20

        # Extreme shortage (stock <= 20% target) vs Massive overstock (stock >= 500% target)
        if ratio >= 5.0:
            multiplier *= 1.35
            max_mult = float(market_cfg.get("max_price_multiplier", 3.50))
        elif ratio <= 0.20:
            multiplier *= 0.65
            min_mult = float(market_cfg.get("min_price_multiplier", 0.40))

        clamped_mult = max(min_mult, min(max_mult, multiplier))
        scarcity_price = round(p_base * clamped_mult, 2)

        # Raw Material Cost Floor: Manufactured goods must never drop below input commodity costs
        recipes = self.get_recipes_config()
        for r_spec in recipes.values():
            outputs = r_spec.get("outputs", {})
            inputs = r_spec.get("inputs", {})
            if item_def_id in outputs and inputs and float(outputs.get(item_def_id, 0)) > 0:
                out_qty = float(outputs[item_def_id])
                input_cost_sum = 0.0
                for in_item, in_qty in inputs.items():
                    if in_item != item_def_id:
                        in_spec = baselines.get(in_item, {})
                        in_target = float(in_spec.get("target_stock", 20.0))
                        in_curr = max(1.0, self.get_stock_level(in_item))
                        in_ratio = in_target / in_curr
                        in_mult = max(min_mult, min(max_mult, in_ratio ** float(in_spec.get("elasticity", 0.60))))
                        in_pbase = float(in_spec.get("base_price", 1.0))
                        input_cost_sum += (in_pbase * in_mult) * float(in_qty)
                unit_input_cost = input_cost_sum / out_qty
                scarcity_price = max(scarcity_price, round(unit_input_cost * 1.35, 2))
                break

        if hasattr(self, "cartel_price_floors") and item_def_id in self.cartel_price_floors:
            c_spec = self.cartel_price_floors[item_def_id]
            scarcity_price = max(scarcity_price, float(c_spec.get("floor_price", scarcity_price)))

        return scarcity_price

    def execute_production_step(
        self,
        artisan: Any,
        recipe_id: str,
        context: Any,
        tick: int = 0
    ) -> Dict[str, Any]:
        """
        Executes a physical transformation step:
        1. Validates recipe declaration and inputs.
        2. Consumes physical inputs from storeroom/inventory.
        3. Scales quality and yield by artisan skill and ambient weather.
        4. Deposits outputs into physical stocks and awards career achievements.
        """
        recipes = self.get_recipes_config()
        if recipe_id not in recipes:
            return {"success": False, "reason": f"Recipe '{recipe_id}' not found in registry."}

        rec = recipes[recipe_id]
        inputs = rec.get("inputs", {})
        outputs = rec.get("outputs", {})
        worker_skill = rec.get("worker_skill", "crafting")
        weather_sensitive = rec.get("weather_sensitive", False)

        # 1. Warehouse capacity backpressure check
        sc_cfg = self.get_chains_config()
        market_cfg = sc_cfg.get("market_dynamics", {}) if sc_cfg else {}
        baselines = market_cfg.get("target_reserve_baselines", {})
        default_max_cap = float(market_cfg.get("default_max_warehouse_capacity", 5000.0))
        all_outputs_full = True
        for out_def in outputs.keys():
            spec = baselines.get(out_def, {})
            max_cap = float(spec.get("max_warehouse_capacity", default_max_cap))
            if self.get_stock_level(out_def) < max_cap:
                all_outputs_full = False
                break
        if outputs and all_outputs_full:
            return {"success": False, "reason": "Facility Warehouse Capacity Full"}

        # 2. Input availability check
        for i_def, req_qty in inputs.items():
            if self.get_stock_level(i_def) < req_qty:
                return {
                    "success": False,
                    "reason": f"Insufficient input commodity '{i_def}' (needed {req_qty}, have {self.get_stock_level(i_def)})."
                }

        # 2. Consume physical inputs from existing workshop stock
        for i_def, req_qty in inputs.items():
            self.consume_stock(i_def, req_qty)
            self.total_inputs_consumed_count += int(req_qty)

        # 3. Quality & Yield Scaling based on continuous skill, emotion care, and weather
        skill_val = float(artisan.get_skill(worker_skill)) if hasattr(artisan, "get_skill") else 50.0
        quality = 0.50 + (skill_val / 100.0) * 0.80

        # Emotion-Modulated Crafting Quality & Care (Grief/Heartbreak degrades; Contentment/Pride elevates)
        v_feelings = getattr(artisan, "feelings", {}) or {}
        grief_val = float(v_feelings.get("grief", 0.0))
        stress_val = float(v_feelings.get("stress", 0.0))
        content_val = float(v_feelings.get("contentment", 50.0))
        pride_val = float(v_feelings.get("pride", 50.0))
        tenderness_val = float(v_feelings.get("tenderness", 20.0))

        emotion_qual_mod = (
            (0.20 * (content_val / 100.0)) +
            (0.15 * (pride_val / 100.0)) +
            (0.10 * (tenderness_val / 100.0)) -
            (0.35 * (grief_val / 100.0)) -
            (0.25 * (stress_val / 100.0))
        )
        quality = max(0.10, min(1.50, quality + emotion_qual_mod))

        # Environmental & Meteorological Yield Scaling
        weather_mult = 1.0
        if weather_sensitive and context:
            clim_eng = context.get_service("micro_climate_engine")
            if clim_eng and hasattr(clim_eng, "current_weather") and clim_eng.current_weather:
                w = clim_eng.current_weather
                # Beneficial rainfall and spring/summer warmth
                if w.precipitation_intensity > 0.15 and w.ambient_temperature > 8.0:
                    weather_mult = 1.25  # Rain-irrigated harvest boom
                elif w.ambient_temperature < 0.0:
                    weather_mult = 0.65  # Freezing ground frost penalty

        # 4. Deposit physical outputs
        produced: Dict[str, float] = {}
        for out_def, base_qty in outputs.items():
            final_qty = round(base_qty * weather_mult, 2)
            self.add_stock(out_def, final_qty, room_id=artisan.location_id)
            produced[out_def] = final_qty
            self.total_goods_produced_count += int(final_qty)

        # 5. Career & Biographical Logging
        record = ProductionRecord(
            recipe_id=recipe_id,
            artisan_id=artisan.id,
            artisan_name=artisan.name,
            location_id=artisan.location_id or "room_workshop",
            inputs_consumed=inputs,
            outputs_produced=produced,
            quality_score=quality,
            tick=tick
        )
        self.production_history.append(record)
        # TieredHistoryBuffer automatically flushes overflow batches to append-only JSONL log

        if hasattr(artisan, "record_stat"):
            artisan.record_stat("goods_crafted_count", 1)

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"
        out_summary = ", ".join(f"{q:.1f}x {name}" for name, q in produced.items())
        artisan.record_biographical_entry(
            tick, time_iso, "COMMODITY_CRAFTING",
            f"Executed crafting recipe '{rec.get('name', recipe_id)}' producing {out_summary} (quality: {quality:.2f})."
        )

        return {
            "success": True,
            "recipe_id": recipe_id,
            "inputs_consumed": inputs,
            "outputs_produced": produced,
            "quality": quality,
            "weather_multiplier": weather_mult
        }

    def calculate_supply_urgency(self, item_def_id: str, threshold_stock: Optional[float] = None) -> float:
        """
        Continuous Supply Urgency Function (0.0 to 1.0):
        Upsilon = min(1.0, max(0.0, ((Target - Current) / Target) ^ gamma))
        """
        sc_cfg = self.get_chains_config()
        mech_cfg = sc_cfg.get("supply_chain_mechanics", {})
        urg_cfg = mech_cfg.get("urgency_scaling", {})
        gamma = float(urg_cfg.get("gamma", 1.2))

        target = float(threshold_stock) if threshold_stock is not None else 20.0
        curr = self.get_stock_level(item_def_id)
        if curr >= target:
            return 0.0

        deficit_ratio = max(0.0, (target - curr) / max(1.0, target))
        urgency = min(1.0, deficit_ratio ** gamma)
        return round(urgency, 3)

    def evaluate_artisan_supply_requirements(
        self,
        artisan: Any,
        context: Any,
        current_tick: int
    ) -> List[Dict[str, Any]]:
        """
        Evaluates upstream supply chain dependencies for an artisan's industry.
        For each deficit, calculates continuous urgency, scaled reward/duration/priority,
        and competing utility potentials for Self-Completion vs. Subcontracting.
        """
        sc_cfg = self.get_chains_config()
        mech_cfg = sc_cfg.get("supply_chain_mechanics", {})
        urg_cfg = mech_cfg.get("urgency_scaling", {})
        dec_cfg = mech_cfg.get("decision_dynamics", {})
        industry_deps = mech_cfg.get("industry_upstream_dependencies", {})

        occ = (getattr(artisan, "occupation", "") or "").lower()
        matching_ind = None
        for ind_key, spec in industry_deps.items():
            if ind_key in occ:
                matching_ind = spec
                break

        if not matching_ind:
            return []

        dependencies = matching_ind.get("dependencies", [])
        requirements = []

        gamma = float(urg_cfg.get("gamma", 1.2))
        max_mult_boost = float(urg_cfg.get("max_wage_multiplier_boost", 0.75))
        pay_scale_factor = float(urg_cfg.get("pay_scaling_factor", 0.50))
        dur_red_ratio = float(urg_cfg.get("duration_reduction_ratio", 0.50))
        min_dur = int(urg_cfg.get("min_duration_ticks", 90))
        std_dur = int(urg_cfg.get("standard_duration_ticks", 240))
        std_validity = int(urg_cfg.get("standard_validity_ticks", 1440))
        urg_validity = int(urg_cfg.get("urgent_validity_ticks", 720))
        max_pri = float(urg_cfg.get("max_priority_score", 3.50))

        self_w = dec_cfg.get("self_completion_weights", {})
        sub_w = dec_cfg.get("subcontracting_weights", {})
        temp = float(dec_cfg.get("decision_temperature", 10.0))

        energy = float(getattr(artisan, "needs", {}).get("energy", 100.0))
        wealth = float(getattr(artisan, "wealth", 50.0))
        p = getattr(artisan, "personality", {}) or {}
        cons = float(p.get("conscientiousness", 0.5))
        amb = float(getattr(artisan, "mental_attributes", {}).get("ambition", 50.0)) / 100.0

        jp_eng = context.get_service("job_posting_engine") if hasattr(context, "get_service") else None

        for dep in dependencies:
            commodity = dep.get("required_commodity")
            threshold = float(dep.get("threshold_stock", 10.0))
            current_stock = self.get_stock_level(commodity)

            if current_stock < threshold:
                urgency = self.calculate_supply_urgency(commodity, threshold)

                # Scaled compensation and time parameters
                base_reward = float(dep.get("base_reward_gold", 5.0))
                base_multiplier = 1.0
                scaled_multiplier = round(base_multiplier + (urgency * max_mult_boost), 2)
                scaled_reward = round(base_reward * (1.0 + urgency * pay_scale_factor), 1)

                scaled_duration = max(min_dur, int(std_dur * (1.0 - dur_red_ratio * urgency)))
                scaled_validity = int(std_validity - (std_validity - urg_validity) * urgency)
                scaled_priority = round(1.0 + (urgency * (max_pri - 1.0)), 2)

                upstream_recipe_id = dep.get("upstream_recipe")
                upstream_skill = dep.get("upstream_skill", "crafting")
                worker_skill = float(artisan.get_skill(upstream_skill)) if hasattr(artisan, "get_skill") else 20.0

                # Utility A: Self-Completion
                u_skill = (worker_skill / 100.0) * float(self_w.get("skill_weight", 30.0))
                u_stamina = (energy / 100.0) * float(self_w.get("stamina_weight", 25.0))
                u_frugality = ((100.0 - min(100.0, wealth)) / 100.0) * float(self_w.get("frugality_weight", 20.0))
                u_cons = cons * float(self_w.get("conscientiousness_weight", 15.0))
                u_urg_self = urgency * float(self_w.get("urgency_bonus", 10.0))
                u_self_total = u_skill + u_stamina + u_frugality + u_cons + u_urg_self

                # Check if upstream recipe itself has available inputs
                recipes = self.get_recipes_config()
                up_rec = recipes.get(upstream_recipe_id, {})
                for in_k, in_q in up_rec.get("inputs", {}).items():
                    if self.get_stock_level(in_k) < in_q:
                        u_self_total *= 0.20

                # Utility B: Subcontracting via Job Posting
                cost_ratio = min(1.0, wealth / max(1.0, scaled_reward * 2.0))
                u_afford = cost_ratio * float(sub_w.get("affordability_weight", 35.0))
                u_fatigue = ((100.0 - energy) / 100.0) * float(sub_w.get("fatigue_weight", 25.0))
                u_spec = ((100.0 - worker_skill) / 100.0) * float(sub_w.get("specialization_weight", 20.0))
                u_amb = amb * float(sub_w.get("ambition_weight", 15.0))
                u_urg_sub = urgency * float(sub_w.get("urgency_bonus", 15.0))
                u_sub_total = u_afford + u_fatigue + u_spec + u_amb + u_urg_sub

                # Cannot hire if broke
                if wealth < scaled_reward:
                    u_sub_total = -999.0

                # Prevent duplicate postings by same employer
                has_existing = False
                if jp_eng and hasattr(jp_eng, "active_postings"):
                    has_existing = any(
                        p.category.value == "SUPPLY_CHAIN_REQUISITION"
                        and getattr(p, "required_commodity", "") == commodity
                        and getattr(p, "employer_id", "") == artisan.id
                        and p.status.value in ("OPEN", "CLAIMED")
                        for p in jp_eng.active_postings.values()
                    )
                if has_existing:
                    u_sub_total = -999.0

                # Softmax logit probabilities
                max_u = max(u_self_total, u_sub_total)
                exp_self = math.exp((u_self_total - max_u) / max(1.0, temp))
                exp_sub = math.exp((u_sub_total - max_u) / max(1.0, temp)) if u_sub_total > -500.0 else 0.0
                tot_exp = exp_self + exp_sub
                prob_self = exp_self / tot_exp if tot_exp > 0 else 1.0
                prob_sub = exp_sub / tot_exp if tot_exp > 0 else 0.0

                preferred = "SELF_COMPLETE" if prob_self >= prob_sub else "POST_JOB"

                requirements.append({
                    "commodity": commodity,
                    "threshold_stock": threshold,
                    "current_stock": current_stock,
                    "urgency": urgency,
                    "upstream_recipe": upstream_recipe_id,
                    "upstream_skill": upstream_skill,
                    "title": dep.get("title", f"Supply Requisition: {commodity}"),
                    "description": dep.get("description", ""),
                    "scaled_reward_gold": scaled_reward,
                    "scaled_wage_multiplier": scaled_multiplier,
                    "scaled_duration_ticks": scaled_duration,
                    "scaled_validity_ticks": scaled_validity,
                    "scaled_priority_score": scaled_priority,
                    "utility_self_complete": round(u_self_total, 2),
                    "utility_subcontract": round(u_sub_total, 2),
                    "prob_self_complete": round(prob_self, 3),
                    "prob_subcontract": round(prob_sub, 3),
                    "recommended_choice": preferred,
                })

        return requirements

    def resolve_artisan_supply_choice(
        self,
        artisan: Any,
        requirement_eval: Dict[str, Any],
        context: Any,
        current_tick: int,
        force_choice: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Executes the chosen resolution:
        1. SELF_COMPLETE: Artisan executes upstream recipe, benefits from value/earning and output.
        2. POST_JOB: Places dynamic supply chain job posting with urgency-scaled pay, duration, and priority.
        """
        choice = force_choice
        if not choice:
            roll = context.random.random() if hasattr(context, "random") and hasattr(context.random, "random") else 0.5
            choice = "SELF_COMPLETE" if roll < requirement_eval.get("prob_self_complete", 0.5) else "POST_JOB"

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"

        if choice == "SELF_COMPLETE":
            recipe_id = requirement_eval["upstream_recipe"]
            res = self.execute_production_step(artisan, recipe_id, context, tick=current_tick)
            if res.get("success"):
                # Direct labor earnings awarded to the artisan for their personal supply work
                from src.entities.occupations import OccupationRegistry
                occ_reg = OccupationRegistry.get_instance()
                occ_spec = occ_reg.get_occupation_spec(getattr(artisan, "occupation", ""))
                base_wage = float(occ_spec.get("base_hourly_wage", 1.20))
                work_rate = float(artisan.physical_attributes.get("work_rate", 55.0)) if hasattr(artisan, "physical_attributes") else 50.0
                earned = round(base_wage * (work_rate / 50.0), 2)
                artisan.wealth = round(artisan.wealth + earned, 2)
                if hasattr(artisan, "record_stat"):
                    artisan.record_stat("career_earnings_gold", earned)
                    artisan.record_stat("trades_executed_count", 1)

                artisan.record_biographical_entry(
                    current_tick, time_iso, "SUPPLY_CHAIN_SELF_COMPLETION",
                    f"Personally completed upstream supply requirement '{recipe_id}' to produce {requirement_eval['commodity']}, benefiting directly from {earned:.1f}g labor value."
                )
                return {
                    "action": "SELF_COMPLETE",
                    "success": True,
                    "recipe_id": recipe_id,
                    "earned_gold": earned,
                    "produced": res.get("outputs_produced", {})
                }
            else:
                return {
                    "action": "SELF_COMPLETE",
                    "success": False,
                    "reason": res.get("reason", "Production step failed")
                }

        else:
            # POST_JOB (Subcontracting)
            jp_eng = context.get_service("job_posting_engine") if hasattr(context, "get_service") else None
            if not jp_eng:
                return {"action": "POST_JOB", "success": False, "reason": "Job posting engine not available"}

            from src.economy.job_postings import PostingChannel, JobPostingCategory
            public_plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"
            target_work = artisan.work_location_id or artisan.location_id or public_plaza

            urgency = requirement_eval["urgency"]
            title_prefix = "Urgent Priority: " if urgency >= 0.6 else ""
            full_title = f"{title_prefix}{requirement_eval['title']}"

            post = jp_eng.create_posting(
                title=full_title,
                description=requirement_eval["description"],
                channel=PostingChannel.OFFICIAL,
                category=JobPostingCategory.SUPPLY_CHAIN_REQUISITION,
                location_id=public_plaza,
                target_work_location_id=target_work,
                reward_gold=requirement_eval["scaled_reward_gold"],
                employer_id=artisan.id,
                employer_name=artisan.name,
                wage_multiplier=requirement_eval["scaled_wage_multiplier"],
                required_skill=requirement_eval["upstream_skill"],
                min_skill_level=10.0,
                duration_ticks=requirement_eval["scaled_duration_ticks"],
                current_tick=current_tick,
                validity_duration_ticks=requirement_eval["scaled_validity_ticks"],
                priority_score=requirement_eval["scaled_priority_score"],
                urgency_level=urgency,
                recipe_id=requirement_eval["upstream_recipe"],
                required_commodity=requirement_eval["commodity"],
                context=context
            )

            artisan.record_biographical_entry(
                current_tick, time_iso, "SUPPLY_CHAIN_JOB_POSTED",
                f"Placed subcontracting requisition '{full_title}' for {requirement_eval['commodity']} on civic notice board (Reward: {post.reward_gold:.1f}g x{post.wage_multiplier:.2f}, Priority: {post.priority_score:.2f}x)."
            )

            # Broadcast to civic notices via UnifiedInformationSubsystem if available
            info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
            if info_eng and hasattr(info_eng, "publish_item"):
                from src.society.information_networks import InformationChannelType
                info_eng.publish_item(
                    channel=InformationChannelType.CIVIC_NOTICES,
                    topic=f"REQUISITION_{requirement_eval['commodity'].upper()}",
                    headline=f"Commercial Requisition: {full_title}",
                    content=f"{artisan.name} requisitions labor for {requirement_eval['commodity']}. Pay: {post.reward_gold:.1f}g. Priority: {post.priority_score:.1f}x.",
                    source_npc_id=artisan.id,
                    target_location_id=public_plaza,
                    current_tick=current_tick,
                    custom_duration=requirement_eval["scaled_validity_ticks"]
                )

            return {
                "action": "POST_JOB",
                "success": True,
                "posting_id": post.posting_id,
                "title": post.title,
                "reward_gold": post.reward_gold,
                "wage_multiplier": post.wage_multiplier,
                "duration_ticks": post.duration_ticks,
                "priority_score": post.priority_score,
                "urgency": urgency
            }

    def process_export_caravans(self, context: Any, current_tick: int) -> Optional[Dict[str, Any]]:
        """
        External Regional Trade Caravan (The ONLY legitimate source of new external wealth):
        Visits the settlement periodically (every 7 days) when exportable surpluses exist (> 150% target reserve).
        Purchases surplus commodities using external merchant gold, paying a 10% tariff to the Treasury
        and injects earned wealth to local producers.
        """
        if current_tick <= 0 or (current_tick % 10080 != 0 and current_tick % 14400 != 0):
            return None

        cfg = self.get_chains_config()
        market_cfg = cfg.get("market_dynamics", {})
        baselines = market_cfg.get("target_reserve_baselines", {})

        caravan_budget = 160.0
        purchases: Dict[str, float] = {}
        total_spent = 0.0
        treasury = getattr(context, "municipal_treasury", None)

        for item_def_id, base_spec in baselines.items():
            target = float(base_spec.get("target_stock", 20.0))
            current = self.get_stock_level(item_def_id)
            if current > (target * 1.5) and caravan_budget > 10.0:
                surplus = current - target
                export_qty = round(min(surplus * 0.35, 25.0), 1)
                unit_price = self.calculate_market_price(item_def_id)
                cost = round(export_qty * unit_price, 2)

                if cost <= caravan_budget and export_qty >= 0.5:
                    self.consume_stock(item_def_id, export_qty)
                    caravan_budget -= cost
                    total_spent += cost
                    purchases[item_def_id] = export_qty

                    tariff = round(cost * 0.10, 2)
                    producer_pay = round(cost - tariff, 2)
                    if treasury and hasattr(treasury, "balance") and tariff > 0:
                        treasury.balance = round(treasury.balance + tariff, 2)

                    producer = None
                    if "bread" in item_def_id or "flour" in item_def_id:
                        producer = context.find_npc_by_role(["baker", "miller", "farmer"]) if hasattr(context, "find_npc_by_role") else None
                    elif "timber" in item_def_id or "furniture" in item_def_id or "firewood" in item_def_id:
                        producer = context.find_npc_by_role(["carpenter", "woodcutter", "laborer"]) if hasattr(context, "find_npc_by_role") else None
                    elif "iron" in item_def_id or "tools" in item_def_id:
                        producer = context.find_npc_by_role(["smith", "blacksmith"]) if hasattr(context, "find_npc_by_role") else None
                    elif "ale" in item_def_id or "mead" in item_def_id or "spirit" in item_def_id or "distilled" in item_def_id:
                        producer = context.find_npc_by_role(["brewer", "distiller", "innkeeper"]) if hasattr(context, "find_npc_by_role") else None
                    elif "herbal" in item_def_id or "salve" in item_def_id or "tonic" in item_def_id or "cure" in item_def_id:
                        producer = context.find_npc_by_role(["apothecary", "healer", "herbalist"]) if hasattr(context, "find_npc_by_role") else None
                    elif "candle" in item_def_id or "tallow" in item_def_id or "honey" in item_def_id or "wax" in item_def_id:
                        producer = context.find_npc_by_role(["chandler", "apiarist"]) if hasattr(context, "find_npc_by_role") else None

                    if producer and getattr(producer, "is_alive", True):
                        producer.wealth = round(producer.wealth + producer_pay, 2)
                        producer.record_stat("career_earnings_gold", producer_pay)
                        producer.record_stat("trades_executed_count", 1)

        if purchases:
            time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
            summary_str = ", ".join(f"{q:.1f}x {k}" for k, q in purchases.items())
            info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
            if info_eng and hasattr(info_eng, "publish_item"):
                public_plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"
                from src.society.information_networks import InformationChannelType
                info_eng.publish_item(
                    channel=InformationChannelType.CIVIC_NOTICES,
                    topic="EXPORT_TRADE_CARAVAN",
                    headline="Regional Export Caravan Purchases Settlement Surplus",
                    content=f"Regional merchant caravan purchased {summary_str} for {total_spent:.1f}g (tariff: {total_spent*0.1:.1f}g).",
                    target_location_id=public_plaza,
                    current_tick=current_tick,
                    custom_duration=10080
                )
            return {"success": True, "total_spent": total_spent, "purchases": purchases}

        # Emergency Grain Import Caravan: If food_bread or raw_wheat stocks drop below safety floor, import emergency grain
        bread_stock = self.get_stock_level("food_bread")
        wheat_stock = self.get_stock_level("raw_wheat")
        if bread_stock < 50.0 or wheat_stock < 30.0:
            grain_imported = 40.0
            bread_imported = 25.0
            self.add_stock("raw_wheat", grain_imported, room_id="room_bakery")
            self.add_stock("food_bread", bread_imported, room_id="room_bakery")

            info_eng = context.get_service("unified_information_engine") if hasattr(context, "get_service") else None
            if info_eng and hasattr(info_eng, "publish_item"):
                public_plaza = context.get_central_public_room() if hasattr(context, "get_central_public_room") else "room_village_square"
                from src.society.information_networks import InformationChannelType
                info_eng.publish_item(
                    channel=InformationChannelType.CIVIC_NOTICES,
                    topic="EMERGENCY_GRAIN_IMPORT",
                    headline="Emergency Grain Reserve Caravan Arrives in Settlement",
                    content=f"Regional trade convoy delivered {grain_imported:.1f}x raw wheat and {bread_imported:.1f}x bread to safeguard municipal food security.",
                    target_location_id=public_plaza,
                    current_tick=current_tick,
                    custom_duration=4320
                )
            return {"success": True, "emergency_import": True, "grain_added": grain_imported}

        return None

    def process_commodity_spoilage(self, context: Any, tick: int, delta_ticks: int = 1) -> float:
        """
        Continuous Perishable Commodity Spoilage & Physical Degradation:
        Decays perishable stocks continuously over time based on delta_ticks.
        """
        sc_cfg = self.get_chains_config()
        market_cfg = sc_cfg.get("market_dynamics", {})
        spoil_rates = market_cfg.get("perishable_spoilage_rates", {
            "food_bread": 0.015,
            "flour": 0.005,
            "raw_wheat": 0.002,
            "oakwood_ale": 0.001
        })

        total_spoiled = 0.0
        time_factor = delta_ticks / 1440.0

        for item_def_id, rate in spoil_rates.items():
            curr = self.get_stock_level(item_def_id)
            if curr > 10.0:
                spoil_qty = round(curr * float(rate) * time_factor, 2)
                if spoil_qty > 0.01:
                    self.consume_stock(item_def_id, spoil_qty)
                    total_spoiled += spoil_qty

        return round(total_spoiled, 2)

    def execute_dynamic_alternative_recipe(self, artisan: Any, primary_recipe_id: str, context: Any, tick: int = 0) -> Dict[str, Any]:
        """
        Dynamically evaluates alternative vocational recipes based on artisan skills,
        capabilities, output commodity market value, and input material availability.
        Replaces legacy hardened fallback sequences.
        """
        recipes = self.get_recipes_config()
        if not recipes:
            return {"success": False, "reason": "No recipes available in registry."}

        candidate_scores = []
        for r_id, r_spec in recipes.items():
            if r_id == primary_recipe_id:
                continue

            # 1. Input availability check
            inputs = r_spec.get("inputs", {})
            has_inputs = True
            for in_item, req_qty in inputs.items():
                if self.get_stock_level(in_item) < req_qty:
                    has_inputs = False
                    break
            if not has_inputs:
                continue

            # 2. Artisan Skill Match
            w_skill = r_spec.get("worker_skill", "crafting")
            artisan_skill_val = float(artisan.get_skill(w_skill))

            # 3. Market Value of Outputs
            outputs = r_spec.get("outputs", {})
            market_val = sum(self.calculate_market_price(out_item) * float(out_qty) for out_item, out_qty in outputs.items())

            # 4. Capability Match Bonus
            cap_bonus = 15.0 if artisan.has_capability(w_skill.upper()) else 0.0

            total_score = artisan_skill_val * 1.5 + market_val * 2.0 + cap_bonus
            candidate_scores.append((total_score, r_id))

        if not candidate_scores:
            return {"success": False, "reason": "No valid alternative recipe with available inputs."}

        # Sort candidate recipes by dynamic suitability score
        candidate_scores.sort(key=lambda x: x[0], reverse=True)

        for score, r_id in candidate_scores:
            res = self.execute_production_step(artisan, r_id, context, tick=tick)
            if res.get("success"):
                return res

        return {"success": False, "reason": "All alternative production steps full or failed."}

    def execute_secondary_fallback_recipe(self, artisan: Any, primary_recipe_id: str, context: Any, tick: int = 0) -> Dict[str, Any]:
        """Alias pointing to execute_dynamic_alternative_recipe for backward compatibility."""
        return self.execute_dynamic_alternative_recipe(artisan, primary_recipe_id, context, tick=tick)

    def process_vendor_inventory_procurement(self, context: Any, current_tick: int) -> int:
        """
        Executes wholesale commodity procurement for commercial vendors (innkeepers, bakers, millers, smiths)
        buying raw ingredients and trade stock directly from primary producers.
        """
        if not hasattr(context, "npcs") or not context.npcs:
            return 0

        procurement_events = 0
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"

        # Vendor procurement specifications: occupation_keyword -> list of (commodity_needed, restock_qty, target_stock, list_of_supplier_roles)
        sc_cfg_v = self.get_chains_config()
        vendor_specs = sc_cfg_v.get("supply_chain_categories", {}).get("vendor_specs", {})

        for npc in context.npcs.values():
            if not getattr(npc, "is_alive", True):
                continue
            occ = (getattr(npc, "occupation", "") or "").lower()
            wealth = float(getattr(npc, "wealth", 0.0))

            matching_items = []
            for v_key, items in vendor_specs.items():
                if v_key in occ:
                    matching_items.extend(items)

            for commodity, restock_qty, target_stock, supplier_roles in matching_items:
                curr_stock = self.get_stock_level(commodity)
                if curr_stock < target_stock:
                    unit_price = self.calculate_market_price(commodity)
                    total_cost = round(restock_qty * unit_price, 2)

                    if wealth >= total_cost and total_cost > 0.10:
                        supplier = None
                        if hasattr(context, "find_npc_by_role"):
                            supplier = context.find_npc_by_role(supplier_roles)

                        if supplier and supplier.id != npc.id and getattr(supplier, "is_alive", True):
                            # PROPRIETOR OPERATIONAL COSTS:
                            # Proprietor pays raw material cost to supplier & tool maintenance fee (10%) to local smith/carpenter!
                            maint_fee = round(total_cost * 0.10, 2)
                            net_supplier = round(total_cost - maint_fee, 2)

                            npc.wealth = round(npc.wealth - total_cost, 2)
                            supplier.wealth = round(supplier.wealth + net_supplier, 2)
                            supplier.record_stat("career_earnings_gold", net_supplier)
                            supplier.record_stat("trades_executed_count", 1)

                            # Tool maintenance fee flows to local artisan or municipal maintenance
                            artisan = context.find_npc_by_role(["WHOLESALE_PROCESSOR", "SMITHING", "smith", "carpenter"]) if hasattr(context, "find_npc_by_role") else None
                            if artisan and artisan.id != npc.id and getattr(artisan, "is_alive", True):
                                artisan.wealth = round(artisan.wealth + maint_fee, 2)

                            self.add_stock(commodity, restock_qty, room_id=npc.location_id)
                            self.record_vendor_acquisition_cost(npc.id, commodity, unit_price)
                            procurement_events += 1

                            npc.record_biographical_entry(
                                current_tick, time_iso, "COMMODITY_PROCUREMENT",
                                f"Procured {restock_qty:.1f}x {commodity} wholesale from {supplier.name} for {total_cost:.2f}g."
                            )
                            supplier.record_biographical_entry(
                                current_tick, time_iso, "COMMODITY_WHOLESALE_SALE",
                                f"Sold {restock_qty:.1f}x {commodity} wholesale to {npc.name} for {total_cost:.2f}g."
                            )
                        else:
                            treasury = getattr(context, "municipal_treasury", None)
                            npc.wealth = round(npc.wealth - total_cost, 2)
                            if treasury and hasattr(treasury, "balance"):
                                treasury.balance = round(treasury.balance + total_cost, 2)
                            self.add_stock(commodity, restock_qty, room_id=npc.location_id)
                            procurement_events += 1

        return procurement_events

    def process_production_cycle(self, context: Any, tick: int, delta_ticks: int = 1) -> int:
        """
        Dispatched at TickStage.ECONOMIC_PRODUCTION:
        Coordinates working artisans with matching trade recipes in their active workshops.
        """
        if not hasattr(context, "npcs") or not context.npcs:
            return 0

        self.process_commodity_spoilage(context, tick, delta_ticks=delta_ticks)

        # Map occupations to primary production recipes
        occ_recipe_map = {
            "farmer": "harvest_wheat",
            "miller": "mill_flour",
            "baker": "bake_bread",
            "carpenter": "craft_furniture",
            "smith": "forge_tools",
            "blacksmith": "forge_tools",
            "innkeeper": "brew_ale",
            "woodcutter": "fell_timber",
            "laborer": "split_firewood"
        }

        production_events = 0
        for npc in context.npcs.values():
            if not getattr(npc, "is_alive", True):
                continue
            curr_act = (getattr(npc, "current_action", "") or "").upper()
            if not ("LABOR" in curr_act or "JOB_" in curr_act or "CRAFT" in curr_act):
                continue

            occ = (getattr(npc, "occupation", "") or "").lower()
            matching_recipe = None

            recipes = self.get_recipes_config()
            # Continuous Marginal Utility Recipe Selection
            # Dynamically evaluates valid candidate recipes based on real-time market price elasticity,
            # input stock availability, and expected net profit margin
            sc_cfg = self.get_chains_config()
            market_cfg = sc_cfg.get("market_dynamics", {}) if sc_cfg else {}
            baselines = market_cfg.get("target_reserve_baselines", {})

            # Domain mappings for candidate recipe evaluation
            voc_domain_map = sc_cfg.get("supply_chain_categories", {}).get("vocational_recipe_domains", {})

            valid_r_ids = None
            for v_key, r_list in voc_domain_map.items():
                if v_key in occ:
                    valid_r_ids = r_list
                    break

            candidate_recipes = []
            for r_id, r_spec in recipes.items():
                if valid_r_ids and r_id not in valid_r_ids:
                    continue

                inputs = r_spec.get("inputs", {})
                outputs = r_spec.get("outputs", {})

                # Check seasonal constraints (e.g. frozen winter farming)
                if r_id == "harvest_wheat":
                    clim_eng = context.get_service("micro_climate_engine") if hasattr(context, "get_service") else None
                    w_state = clim_eng.current_weather if (clim_eng and hasattr(clim_eng, "current_weather")) else None
                    if w_state and (w_state.season == "WINTER" or w_state.ambient_temperature < 0.0):
                        continue

                # Check input availability
                has_inputs = True
                input_cost = 0.0
                for in_item, in_qty in inputs.items():
                    if self.get_stock_level(in_item) < in_qty:
                        has_inputs = False
                        break
                    input_cost += self.calculate_market_price(in_item) * float(in_qty)

                if not has_inputs:
                    continue

                output_val = 0.0
                scarcity_boost = 1.0
                glut_penalty = 1.0
                for out_item, out_qty in outputs.items():
                    output_val += self.calculate_market_price(out_item) * float(out_qty)
                    spec = baselines.get(out_item, {})
                    t_stock = float(spec.get("target_stock", 20.0))
                    c_stock = self.get_stock_level(out_item)
                    if c_stock < t_stock:
                        scarcity_boost += max(0.0, (t_stock - c_stock) / max(1.0, t_stock))
                    elif c_stock >= t_stock * 1.5:
                        glut_penalty *= max(0.1, (t_stock * 1.5) / max(1.0, c_stock))

                margin_utility = (output_val * scarcity_boost * glut_penalty) - input_cost

                # Affordance & occupational affinity weight
                occ_w = 1.0
                for occ_k, map_r in occ_recipe_map.items():
                    if occ_k in occ and map_r == r_id:
                        occ_w = 3.0
                        break

                candidate_recipes.append((margin_utility * occ_w, r_id))

            if candidate_recipes:
                candidate_recipes.sort(key=lambda x: x[0], reverse=True)
                matching_recipe = candidate_recipes[0][1]

            if matching_recipe:
                rec_def = self.get_recipes_config().get(matching_recipe, {})
                has_all_inputs = True
                for in_def, in_qty in rec_def.get("inputs", {}).items():
                    if self.get_stock_level(in_def) < in_qty:
                        has_all_inputs = False
                        break

                if has_all_inputs:
                    res = self.execute_production_step(npc, matching_recipe, context, tick)
                    if res.get("success"):
                        production_events += 1
                    elif "Warehouse Capacity Full" in res.get("reason", ""):
                        # Secondary vocational pivot when primary warehouse is at max capacity
                        fb_res = self.execute_secondary_fallback_recipe(npc, matching_recipe, context, tick)
                        if fb_res.get("success"):
                            production_events += 1
                else:
                    # Input deficit in supply chain! Evaluate self-completion vs subcontracting posting
                    reqs = self.evaluate_artisan_supply_requirements(npc, context, tick)
                    if reqs:
                        res = self.resolve_artisan_supply_choice(npc, reqs[0], context, tick)
                        if res.get("success"):
                            production_events += 1

        proc_events = self.process_vendor_inventory_procurement(context, tick)
        return production_events + proc_events