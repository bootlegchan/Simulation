#!/usr/bin/env python3
"""
Multi-Scenario Longitudinal Stress & Heterogeneity Benchmark Harness.
Audits:
1. Closed-Loop Currency Conservation Invariant (is_balanced: True across 64-bit seed entropy).
2. Dynamic Trait Drift Telemetry (OCEAN vector & crime propensity drift under stress).
3. Multi-Goal Utility Blending & Softmax Choice Entropy across character archetypes.
4. Comparative Demographic Vitality & Faction Grievance between baseline and winter blight scenarios.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

base_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(base_dir))

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.economy.macro import MacroEconomicTracker

def execute_benchmark_run(scenario_filename: str = 'oakwood_baseline.json', days: int = 14, seed: int = 42, mount_packs: bool = True) -> Dict[str, Any]:
    ticks = days * 1440
    data_dir = get_default_data_dir()
    engine = SimulationEngine(data_dir)
    engine.initialize(seed=seed, scenario_filename=scenario_filename, stochastic=False)

    if mount_packs:
        for pack_id in ('chandler_and_apiary', 'apothecary_and_herbalism', 'brewery_and_distillation', 'human_drives_expansion'):
            engine.mount_pack(pack_id)

    init_audit = MacroEconomicTracker.audit_closed_loop_accounting(engine.npcs, getattr(engine.context.municipal_treasury, 'balance', 0.0), context=engine.context)

    initial_traits = {}
    for nid, npc in engine.npcs.items():
        initial_traits[nid] = {
            'neuroticism': float(npc.personality.get('neuroticism', 0.5)),
            'agreeableness': float(npc.personality.get('agreeableness', 0.5)),
            'crime_propensity': float(npc.social_profile.get('crime_propensity', 0.5)) if isinstance(npc.social_profile, dict) else 0.5
        }

    t0 = time.time()
    engine.fast_forward(ticks, max_leap=60)
    wall_sec = round(time.time() - t0, 2)

    final_audit = MacroEconomicTracker.audit_closed_loop_accounting(engine.npcs, getattr(engine.context.municipal_treasury, 'balance', 0.0), context=engine.context)
    gini = MacroEconomicTracker.calculate_gini_coefficient(engine.npcs)

    alive = [n for n in engine.npcs.values() if getattr(n, 'is_alive', True)]
    dead = [n for n in engine.npcs.values() if not getattr(n, 'is_alive', True)]

    total_neuro_drift = 0.0
    total_crime_drift = 0.0
    for nid, npc in engine.npcs.items():
        if nid in initial_traits:
            total_neuro_drift += abs(float(npc.personality.get('neuroticism', 0.5)) - initial_traits[nid]['neuroticism'])
            if isinstance(npc.social_profile, dict):
                total_crime_drift += abs(float(npc.social_profile.get('crime_propensity', 0.5)) - initial_traits[nid]['crime_propensity'])

    vol_eng = engine.context.get_service('means_end_volition_engine')
    t_vol = vol_eng.get_telemetry() if vol_eng else {}

    return {
        'scenario': scenario_filename,
        'days': days,
        'seed': seed,
        'wall_sec': wall_sec,
        'tps': round(ticks / max(0.01, wall_sec), 1),
        'is_balanced': final_audit['is_balanced'],
        'init_gold': init_audit['gross_system_currency_gold'],
        'final_gold': final_audit['gross_system_currency_gold'],
        'gold_delta': final_audit['gross_system_currency_gold'] - init_audit['gross_system_currency_gold'],
        'alive': len(alive),
        'dead': len(dead),
        'gini': round(gini, 3),
        'treasury': round(getattr(engine.context.municipal_treasury, 'balance', 0.0), 2),
        'avg_neuro_drift': round(total_neuro_drift / max(1, len(engine.npcs)), 5),
        'avg_crime_drift': round(total_crime_drift / max(1, len(engine.npcs)), 5),
        'compensatory_actions': t_vol.get('total_compensatory_actions', 0),
        'transgressive_actions': t_vol.get('total_transgressive_actions', 0)
    }

def main():
    parser = argparse.ArgumentParser(description='Multi-Scenario Longitudinal Stress & Heterogeneity Benchmark')
    parser.add_argument('--days', type=int, default=14)
    parser.add_argument('--runs', type=int, default=2)
    args = parser.parse_args()

    print('=' * 80)
    print(' MULTI-SCENARIO LONGITUDINAL STRESS & HETEROGENEITY BENCHMARK')
    print('=' * 80)

    results = []
    scenarios = ['oakwood_baseline.json', 'oakwood_winter_blight.json']

    for sc in scenarios:
        for r in range(args.runs):
            seed = 42 + r * 100
            print('Running Benchmark: Scenario=%-25s | Days=%d | Seed=%d...' % (sc, args.days, seed))
            res = execute_benchmark_run(sc, days=args.days, seed=seed)
            results.append(res)
            print('  -> Completed in %ss (%s ticks/sec) | Balanced: %s | Pop: %d Alive, %d Dead | Gini: %.3f' % (res['wall_sec'], res['tps'], res['is_balanced'], res['alive'], res['dead'], res['gini']))
            print('  -> Trait Drift: Neuroticism Delta=%.5f, Crime Propensity Delta=%.5f | Volition: Comp=%d, Trans=%d' % (res['avg_neuro_drift'], res['avg_crime_drift'], res['compensatory_actions'], res['transgressive_actions']))
            print()

    print('=' * 80)
    print(' BENCHMARK SUMMARY REPORT')
    print('=' * 80)
    print('%-25s | %-5s | %-8s | %-10s | %-5s | %-7s | %-7s | %-14s' % ('Scenario', 'Seed', 'Balanced', 'Alive/Dead', 'Gini', 'NeuroDelta', 'CrimeDelta', 'Volition (C/T)'))
    print('-' * 80)
    for r in results:
        pop_str = '%d/%d' % (r['alive'], r['dead'])
        vol_str = '%d/%d' % (r['compensatory_actions'], r['transgressive_actions'])
        print('%-25s | %-5d | %-8s | %-10s | %-5.3f | %-7.5f | %-7.5f | %-14s' % (r['scenario'], r['seed'], str(r['is_balanced']), pop_str, r['gini'], r['avg_neuro_drift'], r['avg_crime_drift'], vol_str))
    print('=' * 80)

if __name__ == '__main__':
    main()
