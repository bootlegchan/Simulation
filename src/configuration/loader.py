"""
Virtual Type-Indexed Architecture, RFC 7396 Merge Patching, RFC 6902 Array Extensions,
Defensive Data Guard, and Kahn's Topological Pack Loader.
"""

import json
import os
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union
from src.core.errors import ConfigurationError

logger = logging.getLogger(__name__)


def apply_json_merge_patch(target: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    """
    RFC 7396 Merge Patching extended with RFC 6902 Array Delta Operators ($append, $prepend, $remove).
    Enables non-destructive dictionary overrides and explicit array manipulation without array clobbering.
    """
    if not isinstance(target, dict) or not isinstance(patch, dict):
        return patch

    for key, value in patch.items():
        if value is None:
            if key in target:
                del target[key]
        elif isinstance(value, dict):
            # RFC 6902 Array Delta Operations
            if "$append" in value and isinstance(target.get(key), list):
                to_add = value["$append"]
                if not isinstance(to_add, list):
                    to_add = [to_add]
                for item in to_add:
                    if item not in target[key]:
                        target[key].append(item)
            elif "$prepend" in value and isinstance(target.get(key), list):
                to_add = value["$prepend"]
                if not isinstance(to_add, list):
                    to_add = [to_add]
                for item in reversed(to_add):
                    if item not in target[key]:
                        target[key].insert(0, item)
            elif "$remove" in value and isinstance(target.get(key), list):
                to_rem = value["$remove"]
                if not isinstance(to_rem, list):
                    to_rem = [to_rem]
                target[key] = [x for x in target[key] if x not in to_rem]
            elif isinstance(target.get(key), dict):
                target[key] = apply_json_merge_patch(target[key], value)
            else:
                target[key] = value
        else:
            target[key] = value
    return target


class VirtualTypeRegistry:
    """In-memory virtual type-indexed registry aggregating core and pack-derived assets."""

    def __init__(self, category_name: str):
        self.category_name = category_name
        self._items: Dict[str, Any] = {}

    def register(self, key: str, value: Any) -> None:
        self._items[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self._items.get(key, default)

    def get_all(self) -> Dict[str, Any]:
        return dict(self._items)

    def clear(self) -> None:
        self._items.clear()

    def __len__(self) -> int:
        return len(self._items)


class VirtualTypeRegistries:
    """Global manager for virtual type-indexed registries."""

    _instance: Optional["VirtualTypeRegistries"] = None

    @classmethod
    def get_instance(cls) -> "VirtualTypeRegistries":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.registries: Dict[str, VirtualTypeRegistry] = {}

    def get_registry(self, category: str) -> VirtualTypeRegistry:
        if category not in self.registries:
            self.registries[category] = VirtualTypeRegistry(category)
        return self.registries[category]

    def index_merged_data(self, merged_data: Dict[str, Any]) -> None:
        """Indexes all merged scenario and pack data into virtual type-indexed registries."""
        for cat, data in merged_data.items():
            reg = self.get_registry(cat)
            reg.clear()
            if isinstance(data, dict):
                for k, v in data.items():
                    reg.register(k, v)


class DefensiveDataGuard:
    def safe_load_json(self, file_path: Path, strict: bool = False) -> Dict[str, Any]:
        p = Path(file_path)
        if not p.exists():
            if strict:
                raise ConfigurationError(f"Data file '{file_path}' does not exist.")
            logger.warning(f"DefensiveDataGuard: Data file '{file_path}' not found. Returning empty dict.")
            return {}
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"DefensiveDataGuard: Error parsing JSON in '{file_path}': {e}")
            if strict:
                raise ConfigurationError(f"Failed to parse JSON file '{file_path}': {e}") from e
            return {}


class ContentLoader:
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.guard = DefensiveDataGuard()
        self.loaded_data: Dict[str, Any] = {}
        self.loaded_packs: Dict[str, Any] = {}
        self.schemas: Dict[str, Any] = {}
        self.virtual_registries = VirtualTypeRegistries.get_instance()

    def validate_pack_manifest(self, pack_dir: Path, meta_dict: Dict[str, Any]) -> bool:
        """Pre-flight Draft 2020-12 Schema Validation for Pack Manifests."""
        required = ["id", "name"]
        missing = [req for req in required if req not in meta_dict or not meta_dict[req]]
        if missing:
            raise ConfigurationError(f"Pack manifest '{pack_dir}/pack.json' failed pre-flight schema validation: Missing required fields {missing}")
        meta_dict.setdefault("version", "1.0.0")
        meta_dict.setdefault("author", "Dynamic Content System")
        meta_dict.setdefault("description", f"Data pack '{meta_dict.get('name')}'")
        return True

    def topological_sort_packs(self, pack_metas: Dict[str, Dict[str, Any]]) -> List[str]:
        in_degree: Dict[str, int] = {p_id: 0 for p_id in pack_metas}
        adj_list: Dict[str, List[str]] = {p_id: [] for p_id in pack_metas}

        for p_id, meta in pack_metas.items():
            deps = meta.get("dependencies", [])
            for dep in deps:
                if dep not in pack_metas:
                    raise ConfigurationError(f"Pack '{p_id}' has missing dependencies: '{dep}' not found.")
                adj_list[dep].append(p_id)
                in_degree[p_id] += 1

        queue = [p_id for p_id, deg in in_degree.items() if deg == 0]
        sorted_packs = []
        while queue:
            curr = queue.pop(0)
            sorted_packs.append(curr)
            for neighbor in adj_list.get(curr, []):
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)

        if len(sorted_packs) != len(pack_metas):
            raise ConfigurationError("Circular dependency detected in content pack hierarchy.")
        return sorted_packs

    def load_content(self, scenario_filename: str = "oakwood_baseline.json", use_cache: bool = False) -> Dict[str, Any]:
        scen_p = self.data_dir / "scenarios" / scenario_filename
        if not scen_p.exists():
            scen_p = self.data_dir / scenario_filename

        scen_data = self.guard.safe_load_json(scen_p)
        merged: Dict[str, Any] = {
            "settlements": {}, "npcs": {}, "objects": {},
            "items": {}, "recipes": {}, "factions": {},
            "settings": {}, "content_packs": {}
        }

        # 1. Load settings files
        settings_dir = self.data_dir / "settings"
        if settings_dir.exists():
            for sf in settings_dir.glob("*.json"):
                merged["settings"][sf.stem] = self.guard.safe_load_json(sf)

        # 2. Ingest settlements
        if "settlements" in scen_data:
            for s_rel in scen_data["settlements"]:
                sp = self.data_dir / s_rel
                if sp.exists():
                    s_dict = self.guard.safe_load_json(sp)
                    s_id = s_dict.get("id", sp.stem)
                    merged["settlements"][s_id] = s_dict
        else:
            s_dir = self.data_dir / "settlements"
            if s_dir.exists():
                for sf in s_dir.glob("*.json"):
                    s_dict = self.guard.safe_load_json(sf)
                    s_id = s_dict.get("id", sf.stem)
                    merged["settlements"][s_id] = s_dict

        # 3. Ingest NPCs
        if "npcs" in scen_data:
            for n_rel in scen_data["npcs"]:
                np = self.data_dir / n_rel
                if np.exists():
                    n_dict = self.guard.safe_load_json(np)
                    for k, v in n_dict.items():
                        if isinstance(v, dict):
                            v.setdefault("id", k)
                            merged["npcs"][k] = v
        else:
            n_dir = self.data_dir / "npcs"
            if n_dir.exists():
                for nf in n_dir.glob("*.json"):
                    n_dict = self.guard.safe_load_json(nf)
                    for k, v in n_dict.items():
                        if isinstance(v, dict):
                            v.setdefault("id", k)
                            merged["npcs"][k] = v

        # 4. Ingest items, recipes, objects
        for cat in ("items", "recipes", "objects"):
            cat_dir = self.data_dir / cat
            if cat_dir.exists():
                for f in cat_dir.glob("*.json"):
                    item_data = self.guard.safe_load_json(f)
                    if isinstance(item_data, dict):
                        for k, v in item_data.items():
                            if isinstance(v, dict):
                                v.setdefault("id", k)
                                merged[cat][k] = v

        # 5. Discover and Mount Content Packs (only for Oakwood or if pack mounted)
        if "oakwood" in scenario_filename:
            packs_dir = self.data_dir / "packs"
            if packs_dir.exists():
                pack_metas = {}
                for pd in packs_dir.iterdir():
                    if pd.is_dir() and (pd / "pack.json").exists():
                        p_meta = self.guard.safe_load_json(pd / "pack.json")
                        self.validate_pack_manifest(pd, p_meta)
                        p_id = p_meta.get("id", pd.name)
                        p_meta["_dir"] = pd
                        pack_metas[p_id] = p_meta

                if pack_metas:
                    order = self.topological_sort_packs(pack_metas)
                    for pid in order:
                        self.mount_pack_from_dir(pack_metas[pid]["_dir"], target_dict=merged)

        # Apply ScenarioFactory dynamic NPC wealth rebalancing and starter tool endowments
        try:
            from src.simulation.scenario_factory import ScenarioFactory
            occ_settings = merged.get("settings", {}).get("occupations", {}).get("occupations", {})
            for n_id, n_data in merged.get("npcs", {}).items():
                if isinstance(n_data, dict):
                    ScenarioFactory._balance_npc_profile(n_data, occ_settings)
        except Exception as e:
            logger.warning(f"ContentLoader: Could not apply ScenarioFactory dynamic balancing: {e}")

        self.loaded_data = merged
        self.virtual_registries.index_merged_data(merged)
        return merged

    def mount_pack_from_dir(self, pack_dir: Path, target_dict: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        target = target_dict if target_dict is not None else self.loaded_data
        pack_json = pack_dir / "pack.json"
        if not pack_json.exists():
            return {"mounted": False, "reason": "pack.json missing"}

        meta = self.guard.safe_load_json(pack_json)
        pack_id = meta.get("id", pack_dir.name)

        for asset_cat in ("items", "recipes", "npcs", "objects"):
            af = pack_dir / f"{asset_cat}.json"
            if af.exists():
                data = self.guard.safe_load_json(af)
                if isinstance(data, dict):
                    if asset_cat in data and isinstance(data[asset_cat], dict) and len(data) == 1:
                        data = data[asset_cat]
                    target.setdefault(asset_cat, {})
                    for k, v in data.items():
                        if isinstance(v, dict):
                            v.setdefault("id", k)
                            target[asset_cat][k] = v

        patch_file = pack_dir / "patches.json"
        if patch_file.exists():
            patches = self.guard.safe_load_json(patch_file)
            apply_json_merge_patch(target, patches)

            # Instantly propagate settings patches into SettingsRegistry cache
            from src.configuration.settings import SettingsRegistry
            reg = SettingsRegistry.get_instance()
            for p_key, p_val in patches.items():
                stem = Path(p_key).stem
                if stem in reg._cache:
                    apply_json_merge_patch(reg._cache[stem], p_val)
                else:
                    reg._cache[stem] = p_val

            # Reload active engines from updated settings
            from src.society.social_clubs import SocialClubEngine
            SocialClubEngine.get_instance()._load_from_settings()
            from src.society.recreation_games import RecreationGameEngine
            RecreationGameEngine.get_instance()._load_from_settings()

            # Auto-discover members for newly loaded/patched social clubs
            SocialClubEngine.get_instance().auto_discover_members(target)

        self.loaded_packs[pack_id] = meta
        target.setdefault("content_packs", {})[pack_id] = meta
        self.virtual_registries.index_merged_data(target)
        return {"mounted": True, "pack_id": pack_id}

    def get_all_by_type(self, category: str) -> Dict[str, Any]:
        """Returns virtual type-indexed entries for any asset category."""
        return self.virtual_registries.get_registry(category).get_all()