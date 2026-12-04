import sys
import json
from pathlib import Path

base_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(base_dir))

from src.core.path_utils import get_default_data_dir
from src.simulation.engine import SimulationEngine
from src.diagnostics.deep_simulation_reporter import DeepSimulationReporter

def run_remediated_run():
    data_dir = get_default_data_dir()
    engine = SimulationEngine(data_dir)

    engine.initialize(seed=None, scenario_filename="oakwood_baseline.json")

    seed_used = engine.context.random.seed
    clim_eng = engine.context.get_service("micro_climate_engine")
    start_offset = getattr(clim_eng, "start_day_offset", 0)
    season = clim_eng.determine_season(0) if hasattr(clim_eng, "determine_season") else "UNKNOWN"

    print(f"NEW REMEDIATED RUN INITIALIZED WITH SEED: {seed_used}")
    print(f"Starting Day Offset: {start_offset} | Initial Season: {season}")

    reporter = DeepSimulationReporter()
    reporter.capture_initial_baseline(engine.context, start_tick=0)

    engine.start()
    engine.fast_forward(21600, max_leap=60)

    report = reporter.generate_report_data(engine.context)
    print("=== DOSSIER OUTPUT ===")
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    run_remediated_run()
