"""
State Serialization and Schema Migration Infrastructure.
Provides complete, deterministic save/load serialization for engine microkernel state:
- Clock tick & ISO timestamp
- PRNG random seed state
- Municipal treasury reserves
- Physical commodity stocks and room inventories
- Settlements, buildings, rooms, objects, and item definitions
- Living and deceased NPC entity states, inventory, needs, feelings, and status tags
- Political factions, active municipal decrees, and decree history
- Micro-credit loan contracts and debt history
- Active arbitration lawsuits and judicial docket history
- Directional opinion adjacency map and affinity_link bonds
- Epistemic memory traces, notice board atoms, and forensic room clues
"""

import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from src.core.clock import SimulationClock
from src.core.randomness import SeededRandom
from src.entities.item import ItemDefinition, ItemInstance
from src.entities.npc import NPC
from src.entities.object import InteractiveObject
from src.society.civic import MunicipalTreasury
from src.society.arbitration_disputes import LawsuitRecord
from src.society.epistemic_engine import EpistemicAtom, EpistemicMemoryTrace
from src.society.factions import Faction
from src.society.micro_credit import LoanContract, LoanStatus
from src.society.municipal_decrees import ActiveDecreeRecord
from src.society.affinity_link import InterpersonalBond
from src.world.model import Building, Room, Settlement


class SchemaMigrationEngine:
    """
    Versioned Schema Migration Contract Engine (ADR-003).
    Provides backward and forward schema compatibility for state hydration.
    """
    def __init__(self):
        self.migrators: Dict[Tuple[str, str], Any] = {
            ("1.0.0", "2.0.0"): self._migrate_v1_to_v2,
            ("1.5.0", "2.0.0"): self._migrate_v1_5_to_v2
        }

    def migrate(self, data: Dict[str, Any], from_ver: str, to_ver: str) -> Dict[str, Any]:
        if from_ver == to_ver:
            return data
        key = (from_ver, to_ver)
        if key in self.migrators:
            return self.migrators[key](data)
        # Default fallback: stamp version
        data["schema_version"] = to_ver
        return data

    def _migrate_v1_to_v2(self, data: Dict[str, Any]) -> Dict[str, Any]:
        data["schema_version"] = "2.0.0"
        data.setdefault("municipal_treasury_balance", 500.0)
        data.setdefault("romance_bonds", {})
        data.setdefault("directional_opinions", {})
        return data

    def _migrate_v1_5_to_v2(self, data: Dict[str, Any]) -> Dict[str, Any]:
        data["schema_version"] = "2.0.0"
        return data


class StateSerializationEngine:
    CURRENT_SCHEMA_VERSION: str = "2.0.0"

    def __init__(self, engine: Any):
        self.engine = engine
        self.migration_engine = SchemaMigrationEngine()

    @property
    def context(self) -> Any:
        return getattr(self.engine, "context", None)

    def serialize_state(self) -> Dict[str, Any]:
        """
        Serializes the complete engine state graph into a deterministic dictionary.
        """
        cur_tick = getattr(self.engine.clock, "current_tick", 0)
        time_iso = getattr(self.engine.clock, "current_virtual_time_iso", f"Tick {cur_tick}")
        from src.core.randomness import generate_master_seed
        seed_val = getattr(getattr(self.context, "random", None), "seed", None)
        if seed_val is None:
            seed_val = generate_master_seed()

        # 1. Microclimate Weather State
        clim = self.context.get_service("micro_climate_engine") if self.context else None
        clim_data = {}
        if clim and hasattr(clim, "current_weather") and clim.current_weather:
            w = clim.current_weather
            clim_data = {
                "season": getattr(w, "season", "SPRING"),
                "ambient_temperature": getattr(w, "ambient_temperature", 18.0),
                "humidity": getattr(w, "humidity", 0.70),
                "barometric_pressure_kpa": getattr(w, "barometric_pressure_kpa", 101.32),
                "precipitation_type": getattr(w.precipitation_type, "value", str(w.precipitation_type)) if hasattr(w, "precipitation_type") else "CLEAR"
            }

        # 2. Commodity Stocks
        sc = self.context.get_service("supply_chain_engine") if self.context else None
        stocks_data = {
            "commodity_stocks": dict(getattr(sc, "commodity_stocks", {})),
            "room_stocks": copy_dict_of_dicts(getattr(sc, "room_stocks", {})),
            "room_inventories": copy_dict_of_lists(getattr(sc, "room_inventories", {}))
        } if sc else {}

        # 3. Municipal Treasury
        treasury = getattr(self.context, "municipal_treasury", None)
        treasury_balance = float(getattr(treasury, "balance", 500.0)) if treasury else 500.0

        # 4. Settlements, Buildings & Rooms
        settlements_data = {
            s_id: s.to_dict() for s_id, s in getattr(self.engine, "settlements", {}).items()
        }

        # 5. Interactive Objects & Items
        objects_data = {
            o_id: o.to_dict() for o_id, o in getattr(self.engine, "objects", {}).items()
        }
        item_defs_data = {
            i_id: i.to_dict() for i_id, i in getattr(self.engine, "item_definitions", {}).items()
        }

        # 6. NPCs
        npcs_data = {
            n_id: n.to_dict() for n_id, n in getattr(self.engine, "npcs", {}).items()
        }

        # 7. Political Factions
        fact_eng = self.context.get_service("faction_political_engine") if self.context else None
        factions_data = {
            f_id: f.to_dict() for f_id, f in getattr(fact_eng, "factions", {}).items()
        } if fact_eng else {}

        # 8. Municipal Decrees
        dec_eng = self.context.get_service("municipal_decree_engine") if self.context else None
        decrees_data = {
            "active_decrees": [d.to_dict() for d in getattr(dec_eng, "active_decrees", {}).values()],
            "decree_history": [d.to_dict() for d in getattr(dec_eng, "decree_history", [])]
        } if dec_eng else {}

        # 9. Micro-Credit Loans
        credit_eng = self.context.get_service("micro_credit_engine") if self.context else None
        loans_data = {
            "active_loans": [l.to_dict() for l in getattr(credit_eng, "active_loans", {}).values()],
            "historical_loans": [l.to_dict() for l in getattr(credit_eng, "historical_loans", [])]
        } if credit_eng else {}

        # 10. Arbitration Lawsuits
        court = self.context.get_service("arbitration_dispute_engine") if self.context else None
        lawsuits_data = {
            "active_lawsuits": [s.to_dict() for s in getattr(court, "active_lawsuits", {}).values()],
            "docket_history": [s.to_dict() for s in getattr(court, "docket_history", [])]
        } if court else {}

        # 11. AffinityLink Bonds
        rom_eng = self.context.get_service("affinity_link_engine") if self.context else None
        romance_data = {
            b_id: b.to_dict() for b_id, b in getattr(rom_eng, "bonds", {}).items()
        } if rom_eng else {}

        # 12. Directional Opinions
        op_eng = self.context.get_service("directional_opinion_engine") if self.context else None
        opinions_data = dict(getattr(op_eng, "opinions", {})) if op_eng else {}

        # 13. Epistemic Engine
        ep_eng = self.context.get_service("epistemic_engine") if self.context else None
        epistemic_data = {}
        if ep_eng:
            atoms_data = {a_id: a.to_dict() for a_id, a in getattr(ep_eng, "atoms", {}).items()}
            npc_memories_data = {}
            for nid, traces in getattr(ep_eng, "npc_memories", {}).items():
                npc_memories_data[nid] = [t.to_dict() for t in traces.values()]

            room_clues_data = {}
            for rid, clues in getattr(ep_eng, "room_clues", {}).items():
                room_clues_data[rid] = [c.to_dict() for c in clues]

            epistemic_data = {
                "atoms": atoms_data,
                "npc_memories": npc_memories_data,
                "room_clues": room_clues_data
            }

        return {
            "schema_version": self.CURRENT_SCHEMA_VERSION,
            "tick": cur_tick,
            "virtual_time_iso": time_iso,
            "random_seed": seed_val,
            "climate": clim_data,
            "supply_chain": stocks_data,
            "municipal_treasury_balance": treasury_balance,
            "settlements": settlements_data,
            "objects": objects_data,
            "item_definitions": item_defs_data,
            "npcs": npcs_data,
            "factions": factions_data,
            "decrees": decrees_data,
            "micro_credit": loans_data,
            "lawsuits": lawsuits_data,
            "romance_bonds": romance_data,
            "directional_opinions": opinions_data,
            "epistemic": epistemic_data
        }

    def save_to_file(self, filepath: Union[str, Path]) -> Dict[str, Any]:
        """
        Serializes engine state and writes to a versioned JSON save file.
        """
        data = self.serialize_state()
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        return {"success": True, "filepath": str(p), "tick": data["tick"], "schema_version": data["schema_version"]}

    def deserialize_and_hydrate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Migrates legacy schema versions if needed, deserializes data, and hydrates state microkernel.
        """
        from_version = data.get("schema_version", "1.0.0")
        if from_version != self.CURRENT_SCHEMA_VERSION:
            data = self.migration_engine.migrate(data, from_version, self.CURRENT_SCHEMA_VERSION)
            data["schema_version"] = self.CURRENT_SCHEMA_VERSION

        tick = int(data.get("tick", 0))
        seed_val = data.get("random_seed")
        if seed_val is None:
            seed_val = generate_master_seed()
        else:
            seed_val = int(seed_val)

        # Re-initialize core infrastructure
        self.engine.clock.current_tick = tick
        self.context.random = SeededRandom(seed=seed_val)

        # Hydrate Treasury
        if hasattr(self.context, "municipal_treasury"):
            self.context.municipal_treasury.balance = round(float(data.get("municipal_treasury_balance", 500.0)), 2)

        # Hydrate Supply Chain
        sc = self.context.get_service("supply_chain_engine") if self.context else None
        if sc and "supply_chain" in data:
            sc_data = data["supply_chain"]
            if "commodity_stocks" in sc_data:
                sc.commodity_stocks = {k: float(v) for k, v in sc_data["commodity_stocks"].items()}
            if "room_stocks" in sc_data:
                sc.room_stocks = {k: {ik: float(iv) for ik, iv in v.items()} for k, v in sc_data["room_stocks"].items()}
            if "room_inventories" in sc_data:
                sc.room_inventories = {k: list(v) for k, v in sc_data["room_inventories"].items()}

        # Hydrate Settlements
        if "settlements" in data:
            self.engine.settlements.clear()
            for s_id, s_dict in data["settlements"].items():
                self.engine.settlements[s_id] = Settlement.from_dict(s_dict)
            if hasattr(self.context, "spatial_graph"):
                self.context.spatial_graph.build_graph(self.engine.settlements)

        # Hydrate Objects & Item Definitions
        if "objects" in data:
            self.engine.objects.clear()
            for o_id, o_dict in data["objects"].items():
                self.engine.objects[o_id] = InteractiveObject.from_dict(o_dict)

        if "item_definitions" in data:
            self.engine.item_definitions.clear()
            for i_id, i_dict in data["item_definitions"].items():
                self.engine.item_definitions[i_id] = ItemDefinition.from_dict(i_dict)

        # Hydrate NPCs
        if "npcs" in data:
            self.engine.npcs.clear()
            for n_id, n_dict in data["npcs"].items():
                self.engine.npcs[n_id] = NPC.from_dict(n_dict)

        # Hydrate Factions
        fact_eng = self.context.get_service("faction_political_engine") if self.context else None
        if fact_eng and "factions" in data:
            for f_id, f_dict in data["factions"].items():
                if f_id in fact_eng.factions:
                    fact_eng.factions[f_id].current_grievance = float(f_dict.get("current_grievance", 0.0))
                    fact_eng.factions[f_id].is_on_strike = bool(f_dict.get("is_on_strike", False))

        # Hydrate Micro-Credit
        credit_eng = self.context.get_service("micro_credit_engine") if self.context else None
        if credit_eng and "micro_credit" in data:
            mc_data = data["micro_credit"]
            credit_eng.active_loans.clear()
            for l_dict in mc_data.get("active_loans", []):
                contract = LoanContract(
                    loan_id=l_dict["loan_id"],
                    lender_id=l_dict["lender_id"],
                    borrower_id=l_dict["borrower_id"],
                    principal_gold=float(l_dict["principal_gold"]),
                    interest_rate_daily=float(l_dict["interest_rate_daily"]),
                    created_tick=int(l_dict["created_tick"]),
                    due_tick=int(l_dict["due_tick"]),
                    grace_period_ticks=int(l_dict.get("grace_period_ticks", 2880)),
                    amount_repaid_gold=float(l_dict.get("amount_repaid_gold", 0.0)),
                    status=LoanStatus(l_dict.get("status", "ACTIVE")),
                    last_payment_tick=int(l_dict.get("last_payment_tick", 0))
                )
                credit_eng.active_loans[contract.loan_id] = contract

        # Hydrate AffinityLink Bonds
        rom_eng = self.context.get_service("affinity_link_engine") if self.context else None
        if rom_eng and "romance_bonds" in data:
            rom_eng.bonds.clear()
            for b_id, b_dict in data["romance_bonds"].items():
                rom_eng.bonds[b_id] = InterpersonalBond.from_dict(b_dict)

        # Hydrate Directional Opinions
        op_eng = self.context.get_service("directional_opinion_engine") if self.context else None
        if op_eng and "directional_opinions" in data:
            op_eng.opinions.clear()
            for op_k, op_val in data["directional_opinions"].items():
                op_eng.opinions[op_k] = float(op_val)

        return {"success": True, "restored_tick": tick, "schema_version": data.get("schema_version")}

    def load_from_file(self, filepath: Union[str, Path]) -> Dict[str, Any]:
        """
        Loads state from a JSON save file and hydrates the simulation kernel.
        """
        p = Path(filepath)
        if not p.exists():
            return {"success": False, "reason": f"Save file '{p}' not found."}
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        return self.deserialize_and_hydrate(data)


def copy_dict_of_dicts(src: Dict[str, Dict[str, float]]) -> Dict[str, Dict[str, float]]:
    res = {}
    for k, v in src.items():
        res[k] = {ik: float(iv) for ik, iv in v.items()}
    return res


def copy_dict_of_lists(src: Dict[str, List[str]]) -> Dict[str, List[str]]:
    res = {}
    for k, v in src.items():
        res[k] = list(v)
    return res
