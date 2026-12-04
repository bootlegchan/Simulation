"""
Epidemiology, Pathogen Contagion, and Medical Apothecary Ecology Subsystem.
Models density-dependent room contagions, pathogen half-lives, quarantine,
and apothecary herbal remedies with closed-loop medical economy.
"""
from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional

from src.configuration.settings import SettingsRegistry

@dataclass
class InfectionRecord:
    npc_id: str
    pathogen_type: str = "SEASONAL_INFLUENZA"
    sickness_severity: float = 20.0
    contracted_tick: int = 0
    incubation_ticks: int = 720
    is_quarantined: bool = False
    immunity_until_tick: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "npc_id": self.npc_id,
            "pathogen_type": self.pathogen_type,
            "sickness_severity": round(self.sickness_severity, 2),
            "contracted_tick": self.contracted_tick,
            "is_quarantined": self.is_quarantined,
            "immunity_until_tick": self.immunity_until_tick
        }

class EpidemiologyEngine:
    _instance: Optional["EpidemiologyEngine"] = None

    @classmethod
    def get_instance(cls) -> "EpidemiologyEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.infections: Dict[str, InfectionRecord] = {}
        self.total_contagions_count: int = 0
        self.total_cures_administered_count: int = 0

    def clear(self) -> None:
        self.infections.clear()
        self.total_contagions_count = 0
        self.total_cures_administered_count = 0

    def is_infected(self, npc_id: str) -> bool:
        rec = self.infections.get(npc_id)
        return rec is not None and rec.sickness_severity > 5.0

    def get_sickness_severity(self, npc_id: str) -> float:
        rec = self.infections.get(npc_id)
        return rec.sickness_severity if rec else 0.0

    def infect_npc(self, npc_id: str, pathogen_type: str = "SEASONAL_INFLUENZA", initial_severity: float = 25.0, tick: int = 0) -> InfectionRecord:
        rec = InfectionRecord(
            npc_id=npc_id,
            pathogen_type=pathogen_type,
            sickness_severity=initial_severity,
            contracted_tick=tick,
            immunity_until_tick=tick + 14400 # 10 days immunity after recovery
        )
        self.infections[npc_id] = rec
        self.total_contagions_count += 1
        return rec

    def process_contagion_and_recovery(self, context: Any, current_tick: int, delta_ticks: int = 1) -> Dict[str, Any]:
        if not hasattr(context, "npcs") or not context.npcs or not self.infections:
            return {"new_infections": 0, "recovered": 0}

        new_infections_count = 0
        recovered_count = 0

        # 1. Room density-dependent airborne transmission (gated every 10 ticks for performance optimization)
        if current_tick % 10 == 0 or delta_ticks >= 10:
            rooms_occupancy: Dict[str, List[Any]] = {}
            for npc in context.npcs.values():
                if getattr(npc, "is_alive", True) and npc.location_id:
                    rooms_occupancy.setdefault(npc.location_id, []).append(npc)

            clim = context.get_service("micro_climate_engine") if hasattr(context, "get_service") else None
            temp_c = clim.current_weather.ambient_temperature if (clim and hasattr(clim, "current_weather") and clim.current_weather) else 18.0
            cold_transmission_mult = 1.6 if temp_c < 5.0 else 1.0

            for room_id, occupants in rooms_occupancy.items():
                if len(occupants) < 2:
                    continue

                infected_occupants = [n for n in occupants if self.is_infected(n.id)]
                healthy_occupants = [n for n in occupants if not self.is_infected(n.id)]

                if infected_occupants and healthy_occupants:
                    transmission_chance = min(0.35, (len(infected_occupants) / len(occupants)) * 0.15 * cold_transmission_mult)
                    rng = context.get_stream("epidemiology", room_id) if hasattr(context, "get_stream") else context.random
                    for healthy in healthy_occupants:
                        rec = self.infections.get(healthy.id)
                        if rec and current_tick < rec.immunity_until_tick:
                            continue # Immune
                        if rng.random() < transmission_chance:
                            self.infect_npc(healthy.id, pathogen_type="SEASONAL_INFLUENZA", initial_severity=20.0, tick=current_tick)
                            new_infections_count += 1

        # 2. Sickness progression & somatic energy drain
        time_factor = delta_ticks / 1440.0
        for npc_id, rec in list(self.infections.items()):
            npc = context.npcs.get(npc_id)
            if not npc or not getattr(npc, "is_alive", True):
                continue

            # Somatic energy & health impact
            drain = round(15.0 * (rec.sickness_severity / 100.0) * time_factor, 2)
            npc.needs["energy"] = max(0.0, round(npc.needs.get("energy", 100.0) - drain, 1))
            npc.adjust_feeling("stress", round(12.0 * time_factor, 1))
            npc.adjust_feeling("contentment", round(-10.0 * time_factor, 1))

            # Quarantine for severe illness
            rec.is_quarantined = (rec.sickness_severity >= 60.0)

            # Natural recovery curve
            recovery_rate = 8.0 * time_factor
            rec.sickness_severity = max(0.0, round(rec.sickness_severity - recovery_rate, 2))

            if rec.sickness_severity <= 0.0:
                recovered_count += 1
                rec.immunity_until_tick = current_tick + 14400 # 10 days
                del self.infections[npc_id]

        # Outbreak Panic & Trait-Driven Reaction Processing
        if new_infections_count > 0:
            from src.society.action_reaction_engine import ActionReactionEngine
            rx_eng = ActionReactionEngine.get_instance()
            for npc in context.npcs.values():
                if getattr(npc, "is_alive", True) and not self.is_infected(npc.id):
                    p_neuro = float(getattr(npc, "personality", {}).get("neuroticism", 0.5))
                    if p_neuro >= 0.65:
                        npc.adjust_feeling("stress", 8.0)
                        npc.adjust_feeling("anxiety", 10.0)

        return {"new_infections": new_infections_count, "recovered": recovered_count}

    def seek_apothecary_cure(self, patient: Any, apothecary: Any, context: Any, tick: int = 0) -> Dict[str, Any]:
        rec = self.infections.get(patient.id)
        if not rec:
            return {"success": False, "reason": "Patient is not suffering from active infection."}

        fee = 2.50
        if patient.wealth < fee:
            return {"success": False, "reason": "Insufficient funds for apothecary remedy."}

        patient.wealth = round(patient.wealth - fee, 2)
        if apothecary and getattr(apothecary, "is_alive", True):
            apothecary.wealth = round(apothecary.wealth + fee, 2)
            apothecary.record_stat("career_earnings_gold", fee)
        elif hasattr(context, "municipal_treasury") and context.municipal_treasury:
            context.municipal_treasury.balance = round(context.municipal_treasury.balance + fee, 2)

        rec.sickness_severity = max(0.0, round(rec.sickness_severity - 45.0, 2))
        patient.needs["energy"] = min(100.0, patient.needs.get("energy", 50.0) + 20.0)
        patient.adjust_feeling("stress", -15.0)
        patient.adjust_feeling("contentment", 15.0)

        self.total_cures_administered_count += 1
        if rec.sickness_severity <= 0.0 and patient.id in self.infections:
            del self.infections[patient.id]

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"
        patient.record_biographical_entry(
            tick, time_iso, "MEDICAL_TREATMENT",
            f"Received herbal apothecary remedy from {apothecary.name if apothecary else 'Healer'} for {fee:.2f}g, suppressing fever."
        )

        return {"success": True, "fee_paid": fee, "remaining_severity": rec.sickness_severity}