"""Ecosystem, Forest Density, Soil Fertility, and Hydrological River Engine."""
from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional

class EcosystemEngine:
    """
    Central Ecological & Environmental Resource Engine.
    Tracks forest timber density, agricultural soil fertility,
    and riverine water dynamics continuously.
    """
    _instance: Optional["EcosystemEngine"] = None

    @classmethod
    def get_instance(cls) -> "EcosystemEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.forest_timber_density: float = 80.0    # 0.0 to 100.0
        self.soil_fertility_index: float = 85.0     # 0.0 to 100.0
        self.river_water_level_m: float = 1.5        # Baseline 1.5 meters
        self.total_reforestation_actions: int = 0
        self.total_blight_events: int = 0
        self.total_flood_events: int = 0

    def clear(self) -> None:
        self.forest_timber_density = 80.0
        self.soil_fertility_index = 85.0
        self.river_water_level_m = 1.5
        self.total_reforestation_actions = 0
        self.total_blight_events = 0
        self.total_flood_events = 0

    def get_timber_yield_multiplier(self) -> float:
        """Returns timber yield scaling based on forest density."""
        if self.forest_timber_density >= 50.0:
            return 1.0
        return max(0.40, round(self.forest_timber_density / 50.0, 2))

    def get_crop_yield_multiplier(self) -> float:
        """Returns crop yield scaling based on soil fertility."""
        if self.soil_fertility_index >= 60.0:
            return 1.0
        return max(0.35, round(self.soil_fertility_index / 60.0, 2))

    def Deplete_forest(self, amount: Optional[float] = None) -> float:
        if amount is None:
            amount = 0.2
        self.forest_timber_density = max(0.0, round(self.forest_timber_density - amount, 2))
        return self.forest_timber_density

    def reforest_timber(self, planter: Any, context: Any, current_tick: int) -> float:
        """Planters sow saplings to restore depleted forest density."""
        self.forest_timber_density = min(100.0, round(self.forest_timber_density + 0.60, 2))
        self.total_reforestation_actions += 1
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
        planter.record_biographical_entry(
            current_tick, time_iso, "REFORESTATION_WORK",
            f"Planted oak saplings in North Forest, restoring timber reserve density to {self.forest_timber_density:.1f}%."
        )
        return self.forest_timber_density

    def process_ecosystem_cycle(self, context: Any, current_tick: int, delta_ticks: int = 1) -> Dict[str, Any]:
        """
        Daily/Hourly ecological lifecycle pass:
        1. Natural forest regeneration (+0.05 per day).
        2. Soil fertility depletion from intensive farming & recovery during fallow.
        3. River water level modulation based on weather precipitation.
        """
        # 1. Forest regrowth
        time_factor = delta_ticks / 1440.0
        self.forest_timber_density = min(100.0, max(0.0, round(self.forest_timber_density + (0.05 * time_factor), 2)))

        # 2. Weather & River Water Level
        clim = context.get_service("micro_climate_engine") if hasattr(context, "get_service") else None
        weather = clim.current_weather if (clim and hasattr(clim, "current_weather")) else None

        # Seasonal Micro-Climate Bottlenecks (Winter Freezes & Summer Heatwaves)
        if weather:
            ambient_t = float(getattr(weather, "ambient_temperature", 18.0))
            sc_eng = context.get_service("supply_chain_engine") if context and hasattr(context, "get_service") else None

            # Winter Freeze (< 2.0C): Watermills freeze unless firewood is available
            if ambient_t < 2.0 and sc_eng:
                if sc_eng.get_stock_level("firewood") < 2.0:
                    sc_eng.cartel_price_floors["flour_milling_frozen"] = {"floor_price": 1.20, "expires_tick": current_tick + 1440}

            # Summer Heatwave (> 28.0C): Food decay in inventory
            if ambient_t > 28.0 and context and hasattr(context, "npcs"):
                for npc in context.npcs.values():
                    for item in getattr(npc, "inventory", []):
                        idef = context.item_definitions.get(item.item_def_id) if hasattr(context, "item_definitions") else None
                        if idef and getattr(idef, "category", "") == "FOOD":
                            item.freshness = max(0.0, round(item.freshness - 0.50, 1))

            precip = float(getattr(weather, "precipitation_intensity", 0.0))
            if precip > 0.30:
                self.river_water_level_m = min(4.0, round(self.river_water_level_m + (0.35 * precip * time_factor), 2))
            else:
                self.river_water_level_m = max(1.0, round(self.river_water_level_m - (0.15 * time_factor), 2))

        is_flooded = self.river_water_level_m > 2.8
        if is_flooded:
            self.total_flood_events += 1
            info_eng = context.get_service("unified_information_engine")
            if info_eng and current_tick % 1440 == 0:
                from src.society.information_networks import InformationChannelType
                info_eng.publish_item(
                    channel=InformationChannelType.CIVIC_NOTICES,
                    topic="RIVER_FLOOD_WARNING",
                    headline="Ecosystem Notice: River Water Level High",
                    content=f"Oakwood River water level reached {self.river_water_level_m:.2f}m. Low-lying quay paths flooded.",
                    target_location_id=(context.get_central_public_room() if (context and hasattr(context, "get_central_public_room")) else None),
                    current_tick=current_tick
                )

        return {
            "forest_density": self.forest_timber_density,
            "soil_fertility": self.soil_fertility_index,
            "river_water_level_m": self.river_water_level_m,
            "is_flooded": is_flooded
        }