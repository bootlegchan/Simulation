
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.diagnostics.pack_balance_harness import PackBalanceHarness

def main():
    parser = argparse.ArgumentParser(description="Headless Pack Balance & Invariant Harness")
    parser.add_argument("--scenario", type=str, default="oakwood_baseline.json", help="Scenario filename to test")
    parser.add_argument("--days", type=int, default=5, help="Number of trial days")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    args = parser.parse_args()

    harness = PackBalanceHarness()
    res = harness.run_balance_trial(seed=args.seed, days=args.days, scenario_filename=args.scenario)

    print(f"=== HEADLESS PACK BALANCE TRIAL REPORT ===")
    print(f"Status           : {'PASSED' if res['passed'] else 'FAILED'}")
    print(f"Days Simulated   : {res['simulated_days']} ({res['simulated_ticks']} ticks)")
    print(f"Population       : {res['final_population']}/{res['initial_population']} alive (Deaths: {res['deaths_count']})")
    print(f"Currency Balance : Start={res['initial_currency_gold']}g | Final={res['final_currency_gold']}g (Closed-Loop: {res['closed_loop_balanced']})")
    print(f"Gini Coefficient : {res['final_gini_coefficient']}")
    if res['exhausted_commodities']:
        print(f"Exhausted Commodities: {res['exhausted_commodities']}")

    if not res['passed']:
        sys.exit(1)

if __name__ == "__main__":
    main()
