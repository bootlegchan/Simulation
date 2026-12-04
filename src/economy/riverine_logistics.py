
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

class RiverineLogisticsEngine:

    _instance: Optional["RiverineLogisticsEngine"] = None

    @classmethod
    def get_instance(cls) -> "RiverineLogisticsEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.total_fish_harvested_count: int = 0
        self.total_watermill_flour_ground: float = 0.0
        self.total_barge_tariff_gold: float = 0.0

    def clear(self) -> None:
        self.total_fish_harvested_count = 0
        self.total_watermill_flour_ground = 0.0
        self.total_barge_tariff_gold = 0.0

    def catch_river_fish(self, fisherman: Any, context: Any, current_tick: int) -> Dict[str, Any]:

        sc_eng = context.get_service("supply_chain_engine") if hasattr(context, "get_service") else None
        qty = 4.0
        if sc_eng and hasattr(sc_eng, "add_stock"):
            sc_eng.add_stock("fresh_river_fish", qty, room_id=fisherman.location_id)
            self.total_fish_harvested_count += int(qty)

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
        fisherman.record_biographical_entry(
            current_tick, time_iso, "RIVER_FISHING",
            f"Harvested {qty:.0f}x fresh river fish at {fisherman.location_id}."
        )

        return {"success": True, "action": "CATCH_RIVER_FISH", "quantity": qty}

    def execute_watermill_grind(self, miller: Any, context: Any, current_tick: int) -> Dict[str, Any]:

        sc_eng = context.get_service("supply_chain_engine") if hasattr(context, "get_service") else None
        if not sc_eng or sc_eng.get_stock_level("raw_wheat") < 1.0:
            return {"success": False, "reason": "Insufficient wheat sheaves"}

        sc_eng.consume_stock("raw_wheat", 1.0)
        flour_qty = 2.5
        sc_eng.add_stock("flour", flour_qty, room_id=miller.location_id)
        self.total_watermill_flour_ground += flour_qty

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
        miller.record_biographical_entry(
            current_tick, time_iso, "WATERMILL_MILLING",
            f"Ground wheat using river watermill into {flour_qty:.1f}x fine flour at {miller.location_id}."
        )
        return {"success": True, "action": "WATERMILL_GRIND", "flour_qty": flour_qty}

    def process_river_barge_trade(self, context: Any, current_tick: int) -> Optional[Dict[str, Any]]:

        if current_tick <= 0 or current_tick % 7200 != 0:
            return None

        sc_eng = context.get_service("supply_chain_engine") if hasattr(context, "get_service") else None
        if not sc_eng:
            return None

        fish_stock = sc_eng.get_stock_level("fresh_river_fish")
        flour_stock = sc_eng.get_stock_level("flour")

        purchased = {}
        total_paid = 0.0

        if fish_stock > 10.0:
            buy_fish = min(20.0, fish_stock - 5.0)
            sc_eng.consume_stock("fresh_river_fish", buy_fish)
            cost = buy_fish * 1.10
            total_paid += cost
            purchased["fresh_river_fish"] = buy_fish

        if flour_stock > 30.0:
            buy_flour = min(15.0, flour_stock - 15.0)
            sc_eng.consume_stock("flour", buy_flour)
            cost = buy_flour * 0.80
            total_paid += cost
            purchased["flour"] = buy_flour

        if purchased and total_paid > 0:
            tariff = round(total_paid * 0.10, 2)
            self.total_barge_tariff_gold += tariff
            treasury = getattr(context, "municipal_treasury", None)
            if treasury and hasattr(treasury, "balance") and tariff > 0:
                treasury.balance = round(treasury.balance + tariff, 2)

            info_eng = context.get_service("unified_information_engine")
            if info_eng:
                from src.society.information_networks import InformationChannelType
                info_eng.publish_item(
                    channel=InformationChannelType.CIVIC_NOTICES,
                    topic="RIVER_BARGE_TRADE",
                    headline="River Cargo Barge Docked at Quay",
                    content=f"River barge purchased surplus cargo ({', '.join(purchased.keys())}) paying {tariff:.1f}g tariff to Municipal Treasury.",
                    target_location_id=(context.get_central_public_room() if (context and hasattr(context, "get_central_public_room")) else None),
                    current_tick=current_tick
                )

            return {"success": True, "purchased": purchased, "total_paid": total_paid, "tariff": tariff}

        return None
