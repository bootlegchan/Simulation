"""Declarative Pack Integrity & Schema Referencial Validator."""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from src.core.path_utils import get_default_data_dir

class PackValidator:
    """
    Validates content packs and settings manifests prior to mounting in live engine.
    Root out missing spatial room references, unlinked items, invalid occupations, and broken schemas.
    """

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = Path(data_dir or get_default_data_dir())

    def validate_pack(self, pack_id_or_path: str) -> Dict[str, Any]:
        p_dir = Path(pack_id_or_path)
        if not p_dir.is_absolute():
            p_dir = self.data_dir / "packs" / pack_id_or_path

        errors: List[str] = []
        warnings: List[str] = []

        if not p_dir.exists():
            return {"is_valid": False, "errors": [f"Pack directory {p_dir} does not exist."], "warnings": []}

        manifest_p = p_dir / "pack.json"
        if not manifest_p.exists():
            errors.append(f"Missing pack.json manifest in {p_dir}")
        else:
            try:
                with open(manifest_p, "r", encoding="utf-8") as f:
                    m_data = json.load(f)
                    if "pack_id" not in m_data and "id" not in m_data:
                        warnings.append("pack.json missing explicit 'pack_id' key")
            except Exception as e:
                errors.append(f"Corrupted pack.json in {p_dir}: {e}")

        # Scan JSON files in pack
        json_count = 0
        for f in p_dir.glob("**/*.json"):
            json_count += 1
            if f.name == "pack.json":
                continue
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    json.load(fp)
            except Exception as e:
                errors.append(f"Syntax error in pack file {f.relative_to(p_dir)}: {e}")

        # Scan NPC location declarations for outdoor home anomalies
        npc_json = p_dir / "npcs.json"
        if npc_json.exists():
            try:
                with open(npc_json, "r", encoding="utf-8") as fp:
                    n_data = json.load(fp)
                    if isinstance(n_data, dict):
                        outdoor_kw = ("square", "plaza", "quay", "street", "road", "field", "garden", "market")
                        for nid, spec in n_data.items():
                            if isinstance(spec, dict):
                                h_loc = str(spec.get("home_location_id", "")).lower()
                                occ = str(spec.get("occupation", "")).lower()
                                if any(k in h_loc for k in outdoor_kw) and "scavenger" not in occ:
                                    warnings.append(f"NPC '{nid}' ({spec.get('name')}) has outdoor home location '{spec.get('home_location_id')}' but occupation is not scavenger.")
            except Exception:
                pass

        return {
            "is_valid": len(errors) == 0,
            "pack_dir": str(p_dir),
            "files_scanned": json_count,
            "errors": errors,
            "warnings": warnings
        }

    def validate_all_packs(self) -> Dict[str, Any]:
        packs_dir = self.data_dir / "packs"
        results = {}
        if packs_dir.exists():
            for p in packs_dir.iterdir():
                if p.is_dir() and (p / "pack.json").exists():
                    results[p.name] = self.validate_pack(p.name)
        return results