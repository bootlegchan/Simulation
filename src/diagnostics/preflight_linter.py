"""Pre-flight Content Integrity & Schema Linter.
Inspects JSON scenarios, content packs, item manifests, spatial graph topologies,
and vocational definitions for referential consistency and structural validity.
"""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from src.core.path_utils import get_default_data_dir

class PreflightLinter:
    """
    Comprehensive Pre-Flight Content Integrity & Schema Linter.
    Audits declarative scenario files and content packs prior to engine mounting:
    - Verifies JSON syntax and structural required keys.
    - Validates spatial room graph connectivity (no dangling room portals).
    - Checks NPC occupation, room location, and item reference consistency.
    - Audits physical crafting recipes against valid item definitions.
    """

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = Path(data_dir or get_default_data_dir())

    def lint_scenario(self, scenario_filename: str = "oakwood_baseline.json") -> Dict[str, Any]:
        scen_path = self.data_dir / "scenarios" / scenario_filename
        errors: List[str] = []
        warnings: List[str] = []

        if not scen_path.exists():
            return {
                "is_clean": False,
                "scenario_filename": scenario_filename,
                "errors": [f"Scenario file '{scen_path}' not found."],
                "warnings": [],
                "stats": {}
            }

        try:
            with open(scen_path, "r", encoding="utf-8") as f:
                scen_data = json.load(f)
        except Exception as e:
            return {
                "is_clean": False,
                "scenario_filename": scenario_filename,
                "errors": [f"Invalid JSON syntax in '{scenario_filename}': {e}"],
                "warnings": [],
                "stats": {}
            }

        # Collect references
        known_item_ids: Set[str] = set()
        known_room_ids: Set[str] = set()
        known_building_ids: Set[str] = set()
        known_occupations: Set[str] = set()

        # 1. Inspect Occupations Manifest
        occ_path = self.data_dir / "settings" / "occupations.json"
        if occ_path.exists():
            try:
                with open(occ_path, "r", encoding="utf-8") as f:
                    occ_data = json.load(f)
                    for k in occ_data.get("occupations", {}).keys():
                        known_occupations.add(k.lower())
            except Exception as e:
                warnings.append(f"Failed to parse occupations setting: {e}")

        # 2. Inspect Items Manifest
        items_path = self.data_dir / "items" / "items.json"
        if items_path.exists():
            try:
                with open(items_path, "r", encoding="utf-8") as f:
                    items_data = json.load(f)
                    if isinstance(items_data, dict):
                        known_item_ids.update(items_data.keys())
            except Exception as e:
                warnings.append(f"Failed to parse items manifest: {e}")

        # 3. Inspect Settlement Files
        settlement_files = scen_data.get("settlements", [])
        room_connections: Dict[str, List[str]] = {}

        for s_rel in settlement_files:
            s_path = self.data_dir / s_rel
            if not s_path.exists():
                errors.append(f"Settlement file '{s_rel}' declared in scenario does not exist.")
                continue

            try:
                with open(s_path, "r", encoding="utf-8") as f:
                    s_data = json.load(f)
                    for b_id, b_data in s_data.get("buildings", {}).items():
                        known_building_ids.add(b_id)
                        for r_id, r_data in b_data.get("rooms", {}).items():
                            known_room_ids.add(r_id)
                            room_connections[r_id] = list(r_data.get("connected_room_ids", []))
            except Exception as e:
                errors.append(f"Syntax/schema error in settlement file '{s_rel}': {e}")

        # Validate Spatial Topology (Portal Symmetry)
        for r_id, neighbors in room_connections.items():
            for n_id in neighbors:
                if n_id not in known_room_ids:
                    errors.append(f"Room '{r_id}' connects to non-existent target room '{n_id}'.")
                elif r_id not in room_connections.get(n_id, []):
                    warnings.append(f"Asymmetric room portal: '{r_id}' -> '{n_id}', but '{n_id}' does not connect back to '{r_id}'.")

        # 4. Inspect NPC Manifests
        npc_files = scen_data.get("npcs", [])
        npc_count = 0
        for n_rel in npc_files:
            n_path = self.data_dir / n_rel
            if not n_path.exists():
                errors.append(f"NPC file '{n_rel}' declared in scenario does not exist.")
                continue

            try:
                with open(n_path, "r", encoding="utf-8") as f:
                    n_data = json.load(f)
                    if isinstance(n_data, dict):
                        for npc_id, npc_spec in n_data.items():
                            npc_count += 1
                            home_loc = npc_spec.get("home_location_id")
                            work_loc = npc_spec.get("work_location_id")
                            occ = (npc_spec.get("occupation") or "").lower()

                            if home_loc and home_loc not in known_room_ids:
                                errors.append(f"NPC '{npc_id}' assigned to non-existent home_location_id '{home_loc}'.")
                            if work_loc and work_loc not in known_room_ids:
                                warnings.append(f"NPC '{npc_id}' assigned to non-existent work_location_id '{work_loc}'.")
                            if occ and known_occupations and not any(k in occ for k in known_occupations):
                                warnings.append(f"NPC '{npc_id}' assigned unlisted occupation '{occ}'.")
            except Exception as e:
                errors.append(f"Syntax/schema error in NPC file '{n_rel}': {e}")

        # 5. Inspect Recipe Manifests against Known Items
        recipes_path = self.data_dir / "settings" / "recipes.json"
        if recipes_path.exists():
            try:
                with open(recipes_path, "r", encoding="utf-8") as f:
                    rec_data = json.load(f)
                    recipes = rec_data.get("recipes", {})
                    for r_id, r_spec in recipes.items():
                        for in_item in r_spec.get("inputs", {}).keys():
                            if known_item_ids and in_item not in known_item_ids:
                                warnings.append(f"Recipe '{r_id}' requires undeclared input item '{in_item}'.")
                        for out_item in r_spec.get("outputs", {}).keys():
                            if known_item_ids and out_item not in known_item_ids:
                                warnings.append(f"Recipe '{r_id}' produces undeclared output item '{out_item}'.")
            except Exception as e:
                warnings.append(f"Failed to lint recipes manifest: {e}")

        is_clean = len(errors) == 0
        return {
            "is_clean": is_clean,
            "scenario_filename": scenario_filename,
            "errors": errors,
            "warnings": warnings,
            "stats": {
                "rooms_scanned": len(known_room_ids),
                "buildings_scanned": len(known_building_ids),
                "npcs_scanned": npc_count,
                "items_known": len(known_item_ids)
            }
        }