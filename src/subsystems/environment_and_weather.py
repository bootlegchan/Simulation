
from typing import Any, Dict, Optional
from src.core.subsystem import ISimulationSubsystem, TickStage
from src.core.context import WorldContext
from src.world.climate import MicroClimateEngine, ContinuousWeatherState, WeatherType

class EnvironmentAndWeatherSubsystem(ISimulationSubsystem):
    subsystem_id = "subsystem_environment_and_weather"
    name = "Environment and Weather Subsystem"
    tick_stage = TickStage.PRE_TICK_ENVIRONMENT
    tick_frequency = 1
    execution_priority = 5
    is_enabled = True

    def __init__(self):
        self.climate_engine = MicroClimateEngine.get_instance()
        self._last_weather_type: Optional[WeatherType] = None

    def initialize(self, context: WorldContext) -> None:
        context.register_service("micro_climate_engine", self.climate_engine)
        context.register_service("weather_and_climate_engine", self.climate_engine)

        state = self.climate_engine.update_weather(0, context)
        self._last_weather_type = state.precipitation_type

    def on_tick(self, tick: int, context: WorldContext) -> None:

        state = self.climate_engine.update_weather(tick, context)

        if self._last_weather_type != state.precipitation_type:
            context.publish_event(
                event_type="WEATHER_STATE_CHANGED",
                source_id="subsystem_environment_and_weather",
                payload=state.to_dict()
            )
            self._last_weather_type = state.precipitation_type

        if hasattr(context, "npcs") and context.npcs:
            for npc in context.npcs.values():
                if not getattr(npc, "is_alive", True):
                    continue
                loc_id = npc.location_id or "room_village_square"
                r_temp = self.climate_engine.get_room_temperature(loc_id, context, tick)
                npc._current_room_temperature = r_temp

                attire_id = getattr(npc, "attire_style_id", "COARSE_PAUPER_RAGS")
                from src.configuration.settings import SettingsRegistry
                att_cfg = SettingsRegistry.get_instance().get("attire_styles").get("attire_styles", {})
                a_spec = att_cfg.get(attire_id, {})

                insul = float(getattr(npc, "equipped_thermal_insulation", a_spec.get("thermal_insulation", 10.0)))
                vent = float(getattr(npc, "equipped_thermal_ventilation", a_spec.get("thermal_ventilation", 10.0)))

                felt_temp = r_temp
                if r_temp < 10.0:

                    felt_temp += (insul / 100.0) * 12.0
                elif r_temp > 28.0:

                    felt_temp -= (vent / 100.0) * 8.0

                npc._felt_body_temperature = round(felt_temp, 2)

                if felt_temp < 0.0 and getattr(npc, "current_action", "") not in ("SLEEP_REST", "HEARTH_WARMTH"):
                    cold_deficit = abs(felt_temp)
                    npc.adjust_feeling("stress", round(min(0.10, 0.01 * cold_deficit), 3))
                    npc.adjust_feeling("somatic_comfort", -0.05)
                elif felt_temp > 32.0:
                    heat_excess = felt_temp - 32.0
                    npc.adjust_feeling("stress", round(min(0.10, 0.01 * heat_excess), 3))

    def on_tick_adaptive(self, tick: int, context: WorldContext, delta_ticks: int = 1) -> None:
        self.on_tick(tick, context)
        eco_eng = context.get_service("ecosystem_engine")
        if eco_eng and hasattr(eco_eng, "process_ecosystem_cycle"):
            eco_eng.process_ecosystem_cycle(context, tick, delta_ticks=delta_ticks)
