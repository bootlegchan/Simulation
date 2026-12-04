"""
Substance Dependency, Narcotic Tolerance, and AncillaryDrive RestrictedAsset Economy.
Models physical dependency, withdrawal stress spikes, illicit restricted_asset trade,
and ancillary_drive-driven transgressive utility steering.
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

@dataclass
class AddictionRecord:
    npc_id: str
    substance_type: str = "OAKWOOD_ALE"
    addiction_level: float = 10.0
    tolerance: float = 5.0
    last_consumed_tick: int = 0
    withdrawal_severity: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "npc_id": self.npc_id,
            "substance_type": self.substance_type,
            "addiction_level": round(self.addiction_level, 2),
            "tolerance": round(self.tolerance, 2),
            "last_consumed_tick": self.last_consumed_tick,
            "withdrawal_severity": round(self.withdrawal_severity, 2)
        }

class AncillaryDriveEngine:
    _instance: Optional["AncillaryDriveEngine"] = None

    @classmethod
    def get_instance(cls) -> "AncillaryDriveEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.addictions: Dict[str, AddictionRecord] = {}
        self.total_contraband_trades_count: int = 0

    def clear(self) -> None:
        self.addictions.clear()
        self.total_contraband_trades_count = 0

    def get_addiction_record(self, npc_id: str) -> Optional[AddictionRecord]:
        return self.addictions.get(npc_id)

    def record_substance_consumption(self, npc: Any, substance_type: str = "OAKWOOD_ALE", tick: int = 0) -> AddictionRecord:
        rec = self.addictions.get(npc.id)
        if not rec:
            rec = AddictionRecord(npc_id=npc.id, substance_type=substance_type, last_consumed_tick=tick)
            self.addictions[npc.id] = rec

        rec.last_consumed_tick = tick
        rec.addiction_level = min(100.0, round(rec.addiction_level + 8.0, 2))
        rec.tolerance = min(100.0, round(rec.tolerance + 4.0, 2))
        rec.withdrawal_severity = 0.0

        # Stress relief diminished by tolerance
        eff_relief = max(5.0, 25.0 - (rec.tolerance * 0.15))
        npc.adjust_feeling("stress", -eff_relief)
        npc.adjust_feeling("contentment", 12.0)
        return rec

    def process_daily_withdrawal_and_decay(self, context: Any, current_tick: int) -> List[Dict[str, Any]]:
        if not hasattr(context, "npcs") or not context.npcs:
            return []

        events = []
        for npc_id, rec in list(self.addictions.items()):
            npc = context.npcs.get(npc_id)
            if not npc or not getattr(npc, "is_alive", True):
                continue

            elapsed_ticks = current_tick - rec.last_consumed_tick
            if elapsed_ticks > 1440: # 24 hours without substance
                # Physiological bell-curve withdrawal (peaks at 3-4 days, detoxes after 7 days)
                days_clean = (elapsed_ticks - 1440) / 1440.0
                if days_clean <= 4.0:
                    rec.withdrawal_severity = min(100.0, round(days_clean * 25.0, 2))
                else:
                    # Detox phase: withdrawal severity decays exponentially as body recovers
                    import math
                    rec.withdrawal_severity = max(0.0, round(100.0 * math.exp(-0.5 * (days_clean - 4.0)), 2))
                    rec.addiction_level = max(0.0, round(rec.addiction_level - 3.0, 2))

                if rec.withdrawal_severity > 1.0:
                    npc.adjust_feeling("stress", round(10.0 * (rec.withdrawal_severity / 100.0), 1))
                    npc.adjust_feeling("contentment", -5.0)

                events.append({
                    "npc_id": npc.id,
                    "substance_type": rec.substance_type,
                    "withdrawal_severity": rec.withdrawal_severity
                })
            else:
                # Gradual tolerance decay when active
                rec.tolerance = max(0.0, round(rec.tolerance - 2.0, 2))
                rec.addiction_level = max(0.0, round(rec.addiction_level - 1.5, 2))

        return events

    def buy_contraband_substance(self, buyer: Any, seller: Any, context: Any, tick: int = 0) -> Dict[str, Any]:
        price = 3.50
        if buyer.wealth < price:
            return {"success": False, "reason": "Insufficient funds for restricted_asset substance."}

        buyer.wealth = round(buyer.wealth - price, 2)
        if seller and getattr(seller, "is_alive", True):
            seller.wealth = round(seller.wealth + price, 2)
            seller.record_stat("career_earnings_gold", price)

        # Check if seller offers aphrodisiac elixir or exotic ancillary_drive item from loaded items
        loaded_items = getattr(context, "item_definitions", {}) if context else {}
        has_aphrodisiac = "item_exotic_aphrodisiac_elixir" in loaded_items

        if has_aphrodisiac and buyer.feelings.get("drive_p", 0.0) >= 40.0:
            substance = "EXOTIC_APHRODISIAC_ELIXIR"
            buyer.adjust_feeling("drive_p", 40.0)
            buyer.adjust_feeling("stress", -25.0)
            item_desc = "exotic floral aphrodisiac elixir"
        else:
            substance = "LAUDANUM_TINCTURE"
            item_desc = "illicit laudanum tincture"

        rec = self.record_substance_consumption(buyer, substance_type=substance, tick=tick)
        self.total_contraband_trades_count += 1

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"
        buyer.record_biographical_entry(
            tick, time_iso, "CONTRABAND_PURCHASE",
            f"Purchased {item_desc} from {seller.name if seller else 'Smuggler'} for {price:.2f}g."
        )

        return {"success": True, "price_paid": price, "substance": substance, "addiction_record": rec.to_dict()}