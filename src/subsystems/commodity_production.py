
from src.core.subsystem import ISimulationSubsystem, TickStage
from src.core.context import WorldContext
from src.economy.supply_chain import CommoditySupplyChainEngine

class CommodityProductionSubsystem(ISimulationSubsystem):
    subsystem_id = "subsystem_commodity_production"
    name = "Commodity Production and Supply Chain Subsystem"
    tick_stage = TickStage.ECONOMIC_PRODUCTION
    tick_frequency = 60
    execution_priority = 18
    is_enabled = True

    def __init__(self):
        self.production_interval: int = 60

    def initialize(self, context: WorldContext) -> None:
        sc_engine = CommoditySupplyChainEngine()
        context.register_service("supply_chain_engine", sc_engine)

    def on_tick(self, tick: int, context: WorldContext) -> None:
        self.on_tick_adaptive(tick, context, delta_ticks=1)

    def on_tick_adaptive(self, tick: int, context: WorldContext, delta_ticks: int = 1) -> None:

        is_production_due = tick > 0 and (
            tick % self.production_interval == 0 or
            (delta_ticks > 1 and (tick // self.production_interval != (tick - delta_ticks) // self.production_interval))
        )
        if is_production_due:
            sc_eng = context.get_service("supply_chain_engine")
            if sc_eng:
                sc_eng.process_production_cycle(context, tick, delta_ticks=delta_ticks)

            if getattr(context, "enable_external_trade", False):
                if sc_eng:
                    sc_eng.process_export_caravans(context, tick)
                riv_eng = context.get_service("riverine_logistics_engine")
                if riv_eng and hasattr(riv_eng, "process_river_barge_trade"):
                    riv_eng.process_river_barge_trade(context, tick)
            rel_eng = context.get_service("religion_doctrine_engine")

            if rel_eng and hasattr(rel_eng, "evaluate_secret_cult_meeting") and (tick > 0 and tick % 10080 == 0):
                rel_eng.evaluate_secret_cult_meeting(context, tick)

