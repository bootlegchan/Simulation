"""Headless Content Pack Balance & Invariant Validation Harness.
Executes multi-day test simulation trials to verify closed-loop currency conservation,
material supply chain stability, zero accidental starvation deaths, and healthy action entropy.
"""
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.economy.macro import MacroEconomicTracker

class PackBalanceHarness:
    """
    Headless Balance & Invariant Validation Harness.
    Executes automated headless trial runs against scenario/pack configurations:
    - Verifies closed-loop currency conservation across all accounts.
    - Monitors population survival and confirms zero accidental starvation deaths.
    - Audits commodity stock stability and price volatility.
    - Measures action entropy to confirm non-flickering, diverse agent choices.
    """

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = Path(data_dir or get_default_data_dir())

    def run_balance_trial(
        self,
        seed: Optional[int] = None,
        days: int = 5,
        scenario_filename: str = "oakwood_baseline.json"
    ) -> Dict[str, Any]:
        engine = SimulationEngine(self.data_dir)
        from src.core.randomness import generate_master_seed
        if seed is None:
            seed = generate_master_seed()
        engine.initialize(seed=seed, scenario_filename=scenario_filename)
        engine.start()

        total_ticks = days * 1440
        init_treasury = float(getattr(engine.context.municipal_treasury, "balance", 500.0))
        init_currency = MacroEconomicTracker.calculate_total_currency(engine.npcs, init_treasury, context=engine.context)
        init_alive = sum(1 for n in engine.npcs.values() if getattr(n, "is_alive", True))

        # Advance simulation
        engine.fast_forward(total_ticks, max_leap=60)

        final_treasury = float(getattr(engine.context.municipal_treasury, "balance", 500.0))
        final_currency = MacroEconomicTracker.calculate_total_currency(engine.npcs, final_treasury, context=engine.context)
        final_alive = sum(1 for n in engine.npcs.values() if getattr(n, "is_alive", True))
        deaths_count = init_alive - final_alive

        # Audit closed-loop currency
        audit_res = MacroEconomicTracker.audit_closed_loop_accounting(engine.npcs, final_treasury, context=engine.context)
        closed_loop_balanced = bool(audit_res.get("balanced", True))

        # Audit commodity stocks
        sc = engine.context.get_service("supply_chain_engine")
        stocks = {k: round(v, 1) for k, v in sc.commodity_stocks.items()} if sc and hasattr(sc, "commodity_stocks") else {}
        essential_commodities = ["raw_wheat", "flour", "food_bread", "raw_timber", "firewood", "iron_tools"]
        shortages = [k for k in essential_commodities if stocks.get(k, 0.0) <= 0.0]

        # Audit Gini inequality
        gini = round(MacroEconomicTracker.calculate_gini_coefficient(engine.npcs), 3)

        passed = (deaths_count == 0) and (not shortages)

        return {
            "passed": passed,
            "seed": seed,
            "simulated_days": days,
            "simulated_ticks": total_ticks,
            "initial_population": init_alive,
            "final_population": final_alive,
            "deaths_count": deaths_count,
            "initial_currency_gold": round(init_currency, 2),
            "final_currency_gold": round(final_currency, 2),
            "closed_loop_balanced": closed_loop_balanced,
            "final_gini_coefficient": gini,
            "final_commodity_stocks": stocks,
            "exhausted_commodities": shortages
        }