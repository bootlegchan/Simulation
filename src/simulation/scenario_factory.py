"""
Dynamic Pack-Aware Scenario Factory.
Eliminates antiquated static scenario JSON files by automatically discovering
all mounted content packs, settlements, NPCs, items, objects, and recipes.
Dynamically balances starting wealth baselines and initial equipment endowments
based on declarative occupation specifications.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)

class ScenarioFactory:
    """
    Dynamic Pack-Aware Scenario Factory.
    Scans data directory and active content packs to build a complete, balanced
    scenario specification on the fly without requiring hardcoded scenario files.
    """

    @staticmethod
    def discover_and_build_scenario(
        data_dir: Path,
        scenario_id: str = "dynamic_oakwood_auto",
        scenario_name: str = "Dynamic Auto-Discovered Oakwood Settlement",
        pack_filter: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Dynamically aggregates all content from data_dir/settlements, data_dir/npcs,
        data_dir/items, data_dir/objects, and data_dir/packs.
        Applies occupation-based starting wealth compression and starter tool endowments.
        """
        data_dir = Path(data_dir)
        scenario_spec = {
            "id": scenario_id,
            "name": scenario_name,
            "is_dynamically_generated": True,
            "settlements": {},
            "npcs": {},
            "items": {},
            "objects": {},
            "settings": {},
            "packs_mounted": []
        }

        # 1. Discover Settlements
        settlements_dir = data_dir / "settlements"
        if settlements_dir.exists():
            for sf in settlements_dir.glob("*.json"):
                try:
                    with open(sf, "r", encoding="utf-8") as f:
                        s_data = json.load(f)
                        s_id = s_data.get("id", sf.stem)
                        scenario_spec["settlements"][s_id] = s_data
                except Exception as e:
                    logger.warning(f"ScenarioFactory: Could not load settlement file '{sf}': {e}")

        # 2. Discover Items & Recipes & Objects
        for cat in ("items", "objects"):
            cdir = data_dir / cat
            if cdir.exists():
                for f in cdir.glob("*.json"):
                    try:
                        with open(f, "r", encoding="utf-8") as file_obj:
                            data_dict = json.load(file_obj)
                            if isinstance(data_dict, dict):
                                for k, v in data_dict.items():
                                    if isinstance(v, dict):
                                        v.setdefault("id", k)
                                        scenario_spec[cat][k] = v
                    except Exception as e:
                        logger.warning(f"ScenarioFactory: Error reading {cat} file '{f}': {e}")

        # 3. Discover Settings
        settings_dir = data_dir / "settings"
        if settings_dir.exists():
            for sf in settings_dir.glob("*.json"):
                try:
                    with open(sf, "r", encoding="utf-8") as f:
                        scenario_spec["settings"][sf.stem] = json.load(f)
                except Exception as e:
                    logger.warning(f"ScenarioFactory: Error reading settings file '{sf}': {e}")

        # 4. Discover NPCs and apply dynamic economic balancing
        occ_settings = scenario_spec["settings"].get("occupations", {}).get("occupations", {})
        npcs_dir = data_dir / "npcs"
        if npcs_dir.exists():
            for nf in npcs_dir.glob("*.json"):
                try:
                    with open(nf, "r", encoding="utf-8") as f:
                        n_dict = json.load(f)
                        if isinstance(n_dict, dict):
                            for k, v in n_dict.items():
                                if isinstance(v, dict):
                                    v.setdefault("id", k)
                                    ScenarioFactory._balance_npc_profile(v, occ_settings)
                                    scenario_spec["npcs"][k] = v
                except Exception as e:
                    logger.warning(f"ScenarioFactory: Error reading NPC file '{nf}': {e}")

        # 5. Discover Packs
        packs_dir = data_dir / "packs"
        if packs_dir.exists():
            for pd in packs_dir.iterdir():
                if pd.is_dir() and (pd / "pack.json").exists():
                    p_id = pd.name
                    if pack_filter is None or p_id in pack_filter:
                        scenario_spec["packs_mounted"].append(p_id)

        logger.info(f"ScenarioFactory: Dynamically constructed scenario '{scenario_id}' with {len(scenario_spec['settlements'])} settlements, {len(scenario_spec['npcs'])} NPCs, and {len(scenario_spec['packs_mounted'])} packs.")
        return scenario_spec

    @staticmethod
    def _balance_npc_profile(npc_dict: Dict[str, Any], occ_settings: Dict[str, Any]) -> None:
        """
        Schema-Driven Dynamic Wealth & Tool Endowment Balancer:
        Looks up declarative occupation specifications from occupations settings.
        Rebalances starter wealth tiers and endows starter tools without hardcoded string checks.
        """
        occ_title = (npc_dict.get("occupation", "") or "").lower()
        curr_wealth = float(npc_dict.get("wealth", 25.0))

        # Look up occupation spec from declarative settings
        spec = {}
        if isinstance(occ_settings, dict):
            for k, v in occ_settings.items():
                if isinstance(v, dict) and (k in occ_title or v.get("title", "").lower() == occ_title):
                    spec = v
                    break

        skill_tier = spec.get("skill_tier", "UNSKILLED_ENTRY")
        econ_role = spec.get("economic_role", "UNSKILLED_LABOR")
        primary_skill = spec.get("primary_skill", "crafting")

        # Rebalance starting wealth tiers
        if econ_role == "CIVIC_SERVICE" or (skill_tier == "MASTER_SPECIALIST" and econ_role == "RETAIL_VENDOR"):
            # Civic Leaders & Merchant/Civic Elite: $60.00g - $75.00g
            npc_dict["wealth"] = round(min(75.00, max(60.00, curr_wealth * 0.15)), 2)
        elif skill_tier == "MASTER_SPECIALIST" or econ_role in ("WHOLESALE_PROCESSOR", "RETAIL_VENDOR"):
            # Master Artisans & Tradespeople: $40.00g - $55.00g
            npc_dict["wealth"] = round(min(55.00, max(40.00, curr_wealth * 0.25)), 2)
        else:
            # Commoners, Laborers, Apprentices, Scavengers: $25.00g - $35.00g
            npc_dict["wealth"] = round(min(35.00, max(25.00, curr_wealth * 0.50)), 2)

        # Starter Tool Endowments for Primary Harvesters and Artisans
        inv = npc_dict.setdefault("inventory", [])
        existing_item_def_ids = set()
        for item in inv:
            if isinstance(item, dict):
                existing_item_def_ids.add(item.get("item_def_id"))
            elif hasattr(item, "item_def_id"):
                existing_item_def_ids.add(getattr(item, "item_def_id"))

        def add_tool_if_missing(def_id: str):
            if def_id not in existing_item_def_ids:
                inv.append({
                    "instance_id": f"starter_{def_id}_{npc_dict.get('id', 'npc')}",
                    "item_def_id": def_id,
                    "durability": 100.0,
                    "quality": 85.0
                })
                existing_item_def_ids.add(def_id)

        if primary_skill == "farming":
            add_tool_if_missing("iron_scythe")
        elif primary_skill == "smithing":
            add_tool_if_missing("blacksmith_hammer")
        elif primary_skill == "crafting" and econ_role == "PRIMARY_PRODUCER":
            add_tool_if_missing("iron_felling_axe")
        elif primary_skill == "crafting" and econ_role == "WHOLESALE_PROCESSOR":
            add_tool_if_missing("carpenter_chisel")

        # Assign Declarative Character Origin, Ethical Framework, and Leisure Quirk
        if not npc_dict.get("origin_id"):
            if primary_skill == "farming":
                npc_dict["origin_id"] = "AGRARIAN_CROFTER"
            elif econ_role == "CIVIC_SERVICE":
                npc_dict["origin_id"] = "DISINHERITED_NOBLE"
            elif primary_skill in ("baking", "smithing", "crafting", "milling"):
                npc_dict["origin_id"] = "ORPHANED_APPRENTICE"
            elif primary_skill == "theology" or "priest" in occ_title:
                npc_dict["origin_id"] = "PILGRIM_DEVOTEE"
            elif "scavenger" in occ_title or "smuggler" in occ_title:
                npc_dict["origin_id"] = "BORDERLAND_SMUGGLER"
            else:
                npc_dict["origin_id"] = "GREAT_FAMINE_SURVIVOR"

        if not npc_dict.get("ethical_framework"):
            o_id = npc_dict.get("origin_id")
            if o_id in ("DISINHERITED_NOBLE", "AGRARIAN_CROFTER"):
                npc_dict["ethical_framework"] = "DEVOTED_FAMILY_LOYALIST"
            elif o_id == "ORPHANED_APPRENTICE" or econ_role == "CIVIC_SERVICE":
                npc_dict["ethical_framework"] = "STRICT_LEGALIST"
            elif o_id == "PILGRIM_DEVOTEE":
                npc_dict["ethical_framework"] = "TRANSCENDENT_PIOUS"
            else:
                npc_dict["ethical_framework"] = "UTILITARIAN_PRAGMATIST"

        if not npc_dict.get("leisure_quirk"):
            p = npc_dict.get("personality", {}) or {}
            op = float(p.get("openness", 0.5))
            ext = float(p.get("extraversion", 0.5))
            neur = float(p.get("neuroticism", 0.5))
            cons = float(p.get("conscientiousness", 0.5))
            if op >= 0.65:
                npc_dict["leisure_quirk"] = "QUIRK_SOLITARY_JOURNALIST"
            elif ext >= 0.65:
                npc_dict["leisure_quirk"] = "QUIRK_HEARTH_STORYTELLER"
            elif neur >= 0.65:
                npc_dict["leisure_quirk"] = "QUIRK_NIGHT_ALLEY_SUPERSTITIOUS"
            elif cons >= 0.65:
                npc_dict["leisure_quirk"] = "QUIRK_TAVERN_CHESS_PLAYER"
            else:
                npc_dict["leisure_quirk"] = "QUIRK_BOCCE_LAWN_BOWLER"

        # Auto-Assign Phenotype, Attire Style, Work Stains, and Scents
        ancillary_drives = npc_dict.get("ancillary_drives", {}) or {}
        crime_p = float(ancillary_drives.get("crime_propensity", 0.0))
        
        if not npc_dict.get("phenotype_id"):
            if "scavenger" in occ_title or "outlaw" in occ_title or crime_p >= 40.0:
                npc_dict["phenotype_id"] = "GAUNT_WITHDRAWN" if crime_p < 50.0 else "GAUDY_SCANDALOUS"
            elif econ_role == "CIVIC_SERVICE" or curr_wealth >= 60.0:
                npc_dict["phenotype_id"] = "REFINED_PATRICIAN"
            elif primary_skill in ("smithing", "masonry"):
                npc_dict["phenotype_id"] = "STOCKY_BRAWNY"
            elif primary_skill in ("crafting", "woodcutting", "brawling"):
                npc_dict["phenotype_id"] = "TOWERING_RUGGED"
            else:
                npc_dict["phenotype_id"] = "SLENDER_WIRY"

        if not npc_dict.get("attire_style_id"):
            if econ_role == "CIVIC_SERVICE" or curr_wealth >= 60.0:
                npc_dict["attire_style_id"] = "PATRICIAN_VELVET_ROBES"
                npc_dict["attire_cleanliness"] = 95.0
            elif "scavenger" in occ_title or "smuggler" in occ_title or crime_p >= 40.0:
                npc_dict["attire_style_id"] = "SMUGGLER_HOODED_CLOAK" if crime_p >= 30.0 else "COARSE_PAUPER_RAGS"
                npc_dict["attire_cleanliness"] = 35.0
            elif econ_role in ("WHOLESALE_PROCESSOR", "PRIMARY_PRODUCER"):
                npc_dict["attire_style_id"] = "WORKSHOP_APRON_SUIT"
                npc_dict["attire_cleanliness"] = 65.0
            else:
                npc_dict["attire_style_id"] = "COARSE_PAUPER_RAGS"
                npc_dict["attire_cleanliness"] = 50.0

        if not npc_dict.get("work_stains"):
            if primary_skill == "smithing":
                npc_dict["work_stains"] = ["CHARCOAL_SOOT"]
            elif primary_skill in ("baking", "milling"):
                npc_dict["work_stains"] = ["FLOUR_DUST"]
            elif primary_skill == "farming":
                npc_dict["work_stains"] = ["MUD_SPLASH"]
            else:
                npc_dict["work_stains"] = []

        if not npc_dict.get("olfactory_scent_id"):
            if primary_skill == "smithing":
                npc_dict["olfactory_scent_id"] = "scent_soot_charcoal"
            elif primary_skill in ("baking", "milling"):
                npc_dict["olfactory_scent_id"] = "scent_fresh_bread"
            elif "innkeeper" in occ_title or "brewer" in occ_title:
                npc_dict["olfactory_scent_id"] = "scent_stale_ale_vomit"
            elif crime_p >= 35.0:
                npc_dict["olfactory_scent_id"] = "scent_cheap_perfume"
            else:
                npc_dict["olfactory_scent_id"] = "scent_damp_soil" 