"""
Declarative Physical Metrics Profile Registry & Spec Definitions.
Includes Human-Readable Specs for NPCs, Items, Objects, Rooms, and Equipment.
"""

from dataclasses import dataclass, field
import math
from typing import Any, Dict, List, Optional


@dataclass
class PhysicalProfile:
    """Human-readable physical profile for NPCs & Citizens."""

    height_m: float = 1.75
    shoulder_width_m: float = 0.45
    weight_kg: float = 70.0
    physical_strength: float = 50.0  # 0.0 to 100.0
    eye_level_m: float = 1.62
    body_temp_celsius: float = 37.0
    grooming_level: float = 50.0

    @property
    def height_cm(self) -> float:
        return self.height_m * 100.0

    def calculate_power_index(self) -> float:
        """Physical Power Index = Height (m) * Mass (kg) * Strength Factor."""
        strength_factor = max(0.10, self.physical_strength / 50.0)
        return self.height_m * self.weight_kg * strength_factor

    def compute_power_ratio(self, opponent: "PhysicalProfile") -> float:
        """Calculates Physical Power Ratio (Phi_power = Self_Power / Opponent_Power)."""
        p_self = self.calculate_power_index()
        p_opp = max(1.0, opponent.calculate_power_index())
        return round(p_self / p_opp, 2)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "height_m": round(self.height_m, 2),
            "shoulder_width_m": round(self.shoulder_width_m, 2),
            "weight_kg": round(self.weight_kg, 1),
            "physical_strength": round(self.physical_strength, 1),
            "eye_level_m": round(self.eye_level_m, 2),
            "body_temp_celsius": round(self.body_temp_celsius, 1),
            "grooming_level": round(self.grooming_level, 1),
        }


@dataclass
class PhysicalItemSpec:
    """Human-readable physical spec for Commodities & Items."""

    length_cm: float = 20.0
    width_cm: float = 10.0
    height_cm: float = 5.0
    mass_kg: float = 0.5
    volume_cm3: float = 1000.0
    required_tool_strength: float = 10.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "length_cm": self.length_cm,
            "width_cm": self.width_cm,
            "height_cm": self.height_cm,
            "mass_kg": self.mass_kg,
            "volume_cm3": self.volume_cm3,
            "required_tool_strength": self.required_tool_strength,
        }


@dataclass
class PhysicalObjectSpec:
    """Human-readable physical spec for Interactive Objects & Fixtures."""

    length_m: float = 1.0
    width_m: float = 1.0
    height_m: float = 1.0
    mass_kg: float = 20.0
    max_surface_load_kg: float = 100.0
    heat_emission_celsius: float = 0.0
    heat_radius_m: float = 0.0

    @property
    def floor_area_sqm(self) -> float:
        return self.length_m * self.width_m

    def to_dict(self) -> Dict[str, Any]:
        return {
            "length_m": self.length_m,
            "width_m": self.width_m,
            "height_m": self.height_m,
            "mass_kg": self.mass_kg,
            "max_surface_load_kg": self.max_surface_load_kg,
            "heat_emission_celsius": self.heat_emission_celsius,
            "heat_radius_m": self.heat_radius_m,
            "floor_area_sqm": round(self.floor_area_sqm, 2),
        }


class PhysicalProfileRegistry:
    """Central registry of declarative physical metrics with defensive default fallbacks."""

    _instance: Optional["PhysicalProfileRegistry"] = None

    @classmethod
    def get_instance(cls) -> "PhysicalProfileRegistry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.npc_profiles: Dict[str, PhysicalProfile] = {}
        self.item_specs: Dict[str, PhysicalItemSpec] = {}
        self.object_specs: Dict[str, PhysicalObjectSpec] = {}

    def get_npc_profile(self, npc_id: str, npc_data: Optional[Dict[str, Any]] = None) -> PhysicalProfile:
        if npc_id not in self.npc_profiles:
            data = (npc_data or {}).get("physical_profile", {})
            self.npc_profiles[npc_id] = PhysicalProfile(
                height_m=float(data.get("height_m", data.get("height_cm", 175.0) / 100.0 if "height_cm" in data else 1.75)),
                shoulder_width_m=float(data.get("shoulder_width_m", 0.45)),
                weight_kg=float(data.get("weight_kg", data.get("mass_kg", 70.0))),
                physical_strength=float(data.get("physical_strength", data.get("strength", 50.0))),
                eye_level_m=float(data.get("eye_level_m", 1.62)),
                body_temp_celsius=float(data.get("body_temp_celsius", 37.0)),
                grooming_level=float(data.get("grooming_level", 50.0)),
            )
        return self.npc_profiles[npc_id]

    def get_item_spec(self, item_def_id: str, item_data: Optional[Dict[str, Any]] = None) -> PhysicalItemSpec:
        if item_def_id not in self.item_specs:
            data = (item_data or {}).get("physical_spec", {})
            # Particular item mass defaults
            default_mass = 3.5 if "sledgehammer" in item_def_id or "anvil" in item_def_id else (1.5 if "tool" in item_def_id else 0.5)
            self.item_specs[item_def_id] = PhysicalItemSpec(
                length_cm=float(data.get("length_cm", 20.0)),
                width_cm=float(data.get("width_cm", 10.0)),
                height_cm=float(data.get("height_cm", 5.0)),
                mass_kg=float(data.get("mass_kg", data.get("weight_kg", default_mass))),
                volume_cm3=float(data.get("volume_cm3", 1000.0)),
                required_tool_strength=float(data.get("required_tool_strength", 10.0 if default_mass < 2.0 else 45.0)),
            )
        return self.item_specs[item_def_id]

    def get_object_spec(self, object_id: str, object_data: Optional[Dict[str, Any]] = None) -> PhysicalObjectSpec:
        if object_id not in self.object_specs:
            data = (object_data or {}).get("physical_spec", {})
            is_hearth = "hearth" in object_id or "forge" in object_id or "stove" in object_id
            self.object_specs[object_id] = PhysicalObjectSpec(
                length_m=float(data.get("length_m", 1.5 if "table" in object_id else 1.0)),
                width_m=float(data.get("width_m", 1.0)),
                height_m=float(data.get("height_m", 0.8)),
                mass_kg=float(data.get("mass_kg", 65.0 if "table" in object_id else 25.0)),
                max_surface_load_kg=float(data.get("max_surface_load_kg", 150.0)),
                heat_emission_celsius=float(data.get("heat_emission_celsius", 180.0 if is_hearth else 0.0)),
                heat_radius_m=float(data.get("heat_radius_m", 3.5 if is_hearth else 0.0)),
            )
        return self.object_specs[object_id]