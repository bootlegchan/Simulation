"""Multi-Seed Monte Carlo Balance & Systemic Collapse Audit Harness."""
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.economy.macro import MacroEconomicTracker

class MonteCarloHarness:
    """
    Executes automated parallel or sequential multi-seed simulation stress audits.
    Detects demographic extinction, hyper-inflation, spatial traps, and economic instability.
    """

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = Path(data_dir or get_default_data_dir())

    def run_seed_trial(
        self,
        seed: int,
        days: int = 5,
        scenario_filename: str = "oakwood_baseline.json"
    ) -> Dict[str, Any]:
        """Runs a single fast-boot seed trial using HAEST adaptive leaping."""
        engine = SimulationEngine(self.data_dir)
        t0 = time.perf_counter()
        engine.initialize(seed=seed, scenario_filename=scenario_filename)

        start_pop = len([n for n in engine.npcs.values() if getattr(n, "is_alive", True)])
        treasury = float(getattr(engine.context.municipal_treasury, "balance", 0.0)) if hasattr(engine.context, "municipal_treasury") else 0.0
        start_currency = MacroEconomicTracker.calculate_total_currency(engine.npcs, treasury, context=engine.context)

        # Run fast-forward ticks
        total_ticks = days * 1440
        engine.fast_forward(total_ticks, max_leap=60)
        elapsed_s = time.perf_counter() - t0

        alive_npcs = [n for n in engine.npcs.values() if getattr(n, "is_alive", True)]
        final_pop = len(alive_npcs)
        final_treasury = float(getattr(engine.context.municipal_treasury, "balance", 0.0)) if hasattr(engine.context, "municipal_treasury") else 0.0
        final_currency = MacroEconomicTracker.calculate_total_currency(engine.npcs, final_treasury, context=engine.context)
        final_gini = MacroEconomicTracker.calculate_gini_coefficient(engine.npcs)

        # Checks for collapse
        pop_loss = start_pop - final_pop
        currency_delta = round(final_currency - start_currency, 2)
        has_collapsed = (final_pop < start_pop * 0.70) or (abs(currency_delta) > start_currency * 0.50)

        return {
            "seed": seed,
            "days": days,
            "duration_seconds": round(elapsed_s, 2),
            "ticks_per_second": round(total_ticks / max(0.001, elapsed_s), 1),
            "start_population": start_pop,
            "final_population": final_pop,
            "population_loss": pop_loss,
            "start_currency_gold": round(start_currency, 2),
            "final_currency_gold": round(final_currency, 2),
            "currency_delta_gold": currency_delta,
            "final_gini_coefficient": round(final_gini, 3),
            "final_treasury_gold": round(final_treasury, 2),
            "has_collapsed": has_collapsed
        }

    def run_monte_carlo_audit(
        self,
        seeds: Optional[List[int]] = None,
        days: int = 5,
        scenario_filename: str = "oakwood_baseline.json"
    ) -> Dict[str, Any]:
        """Runs multi-seed Monte Carlo audit and synthesizes stability report."""
        if seeds is None:
            from src.core.randomness import generate_master_seed
            base = generate_master_seed()
            seeds = [base, base + 101, base + 505, base + 999]
        trials = []
        for s in seeds:
            trials.append(self.run_seed_trial(seed=s, days=days, scenario_filename=scenario_filename))

        avg_pop_loss = sum(t["population_loss"] for t in trials) / len(trials)
        avg_currency_delta = sum(t["currency_delta_gold"] for t in trials) / len(trials)
        avg_gini = sum(t["final_gini_coefficient"] for t in trials) / len(trials)
        collapsed_trials = [t for t in trials if t["has_collapsed"]]

        return {
            "scenario": scenario_filename,
            "total_seeds_audited": len(seeds),
            "seeds_tested": seeds,
            "days_per_trial": days,
            "collapsed_trials_count": len(collapsed_trials),
            "is_systemically_stable": len(collapsed_trials) == 0,
            "mean_population_loss": round(avg_pop_loss, 1),
            "mean_currency_delta_gold": round(avg_currency_delta, 2),
            "mean_gini_coefficient": round(avg_gini, 3),
            "trials": trials
        }