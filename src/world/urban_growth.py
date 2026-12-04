"""Urban Growth and Infrastructure Maintenance with Municipal Reserve Brake."""
from typing import Any, Dict, Optional

class UrbanGrowthEngine:
    """
    Coordinates settlement infrastructure upkeep, civic public works spending,
    and indigent laborer relief under the Municipal Treasury Reserve Brake.
    """
    _instance: Optional["UrbanGrowthEngine"] = None

    @classmethod
    def get_instance(cls) -> "UrbanGrowthEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.total_maintenance_cycles: int = 0
        self.total_relief_disbursed_gold: float = 0.0

    def process_daily_lifecycle(
        self,
        settlement: Any,
        npcs: Dict[str, Any],
        municipal_treasury: Any,
        current_tick: int,
        economic_multiplier: float = 1.0,
        context: Any = None
    ) -> Dict[str, Any]:
        from src.configuration.settings import SettingsRegistry
        gov_cfg = SettingsRegistry.get_instance().get("civic_governance")
        treasury_cfg = gov_cfg.get("treasury", {})
        reserve_brake = float(treasury_cfg.get("reserve_brake_gold", 25.0))
        daily_cap = float(treasury_cfg.get("daily_maintenance_cap_gold", 15.0))
        poverty_ceiling = float(treasury_cfg.get("indigent_relief_wealth_ceiling_gold", 20.0))
        max_recipients = int(treasury_cfg.get("max_relief_recipients", 3))

        actual_spent = 0.0
        if municipal_treasury and hasattr(municipal_treasury, "balance") and municipal_treasury.balance > reserve_brake:
            # Continuous Need-Proportional Relief Allocation Matrix
            weighted_candidates = []
            for n in npcs.values():
                if not getattr(n, "is_alive", True):
                    continue
                w = float(getattr(n, "wealth", 0.0))
                if w < 15.0:
                    h_val = float(n.needs.get("hunger", 0.0))
                    s_val = float(n.feelings.get("stress", 0.0))
                    # Continuous relief weight integrates wealth deficit and somatic strain
                    rel_weight = max(0.0, 15.0 - w) * (1.0 + (h_val + s_val) / 100.0)
                    if rel_weight > 0.5:
                        weighted_candidates.append((n, rel_weight))

            if weighted_candidates:
                weighted_candidates.sort(key=lambda x: x[1], reverse=True)
                base_per_capita = float(treasury_cfg.get("per_capita_indigent_relief_target_gold", 1.25))

                sc_eng = context.get_service("supply_chain_engine") if context and hasattr(context, "get_service") else None
                cpi_mult = 1.0
                if sc_eng and hasattr(sc_eng, "calculate_market_price"):
                    p_bread = sc_eng.calculate_market_price("food_bread")
                    p_firewood = sc_eng.calculate_market_price("firewood")
                    base_basket = 1.50
                    curr_basket = p_bread + p_firewood
                    cpi_mult = max(1.0, min(3.0, curr_basket / base_basket))

                per_capita_target = round(base_per_capita * cpi_mult, 2)
                recipients = weighted_candidates[:3]
                total_weight_sum = sum(w for _, w in recipients)

                available_funds = round(municipal_treasury.balance - reserve_brake, 2)
                surplus_spend_cap = max(daily_cap * cpi_mult, available_funds * 0.15)
                desired_spend = min(surplus_spend_cap, len(recipients) * per_capita_target)
                spend_pool = min(available_funds, desired_spend)

                if spend_pool > 0.01 and total_weight_sum > 0:
                    disbursed_sum = 0.0
                    for cand_npc, w_val in recipients:
                        payout = round(spend_pool * (w_val / total_weight_sum), 2)
                        if payout > 0.0:
                            cand_npc.wealth = round(cand_npc.wealth + payout, 2)
                            cand_npc.record_stat("career_earnings_gold", payout)
                            disbursed_sum += payout
                    municipal_treasury.balance = round(municipal_treasury.balance - disbursed_sum, 2)
                    actual_spent = round(disbursed_sum, 2)
                    self.total_relief_disbursed_gold += actual_spent

        # Infrastructure Thermodynamics: Physical Traffic Wear on Public Works
        if context and hasattr(context, "objects"):
            for obj in context.objects.values():
                loc = (obj.location_id or "").lower()
                if any(k in loc for k in ("square", "plaza", "quay", "street", "road", "bridge", "mill")):
                    obj.durability = max(0.0, round(obj.durability - 0.25, 1))

        self.total_maintenance_cycles += 1
        return {
            "maintained": True,
            "tick": current_tick,
            "relief_spent_gold": actual_spent,
            "total_cycles": self.total_maintenance_cycles
        }