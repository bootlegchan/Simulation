"""
Group Command Trees, Formations, and Synchronized Multi-Agent Coordination Subsystem.
Operates 100% on declarative configurations from data/settings/group_directives.json.
Models leader-subordinate command trees, squad formations, synchronized movement, and joint task execution.
"""

from dataclasses import dataclass, field
from enum import Enum
import math
from typing import Any, Dict, List, Optional, Set, Tuple

from src.configuration.settings import SettingsRegistry


class GroupDirectiveType(str, Enum):
    DIRECTIVE_WORK_GANG = "DIRECTIVE_WORK_GANG"
    DIRECTIVE_PATROL_FORMATION = "DIRECTIVE_PATROL_FORMATION"
    DIRECTIVE_TRANSIT_TOGETHER = "DIRECTIVE_TRANSIT_TOGETHER"
    DIRECTIVE_ASSEMBLY = "DIRECTIVE_ASSEMBLY"

    @classmethod
    def _missing_(cls, value: object) -> Any:
        if isinstance(value, str):
            normalized = value.upper()
            pseudo = str.__new__(cls, normalized)
            pseudo._value_ = normalized
            pseudo._name_ = normalized
            return pseudo
        return None


@dataclass
class CommandSquad:
    squad_id: str
    leader_id: str
    directive_id: str
    target_location_id: str
    subordinate_ids: List[str] = field(default_factory=list)
    formation_type: str = "COLUMN" # COLUMN, LINE, WEDGE, CLUSTER
    created_tick: int = 0
    is_active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "squad_id": self.squad_id,
            "leader_id": self.leader_id,
            "directive_id": self.directive_id,
            "target_location_id": self.target_location_id,
            "subordinate_ids": list(self.subordinate_ids),
            "formation_type": self.formation_type,
            "created_tick": self.created_tick,
            "is_active": self.is_active
        }


class GroupCoordinationEngine:
    """
    Central Group Command Trees & Synchronized Squad Execution Engine.
    Manages leader-subordinate squad structures, formation transit, and joint task execution.
    """
    _instance: Optional["GroupCoordinationEngine"] = None

    @classmethod
    def get_instance(cls) -> "GroupCoordinationEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.squads: Dict[str, CommandSquad] = {} # squad_id -> CommandSquad
        self.agent_squad_map: Dict[str, str] = {} # agent_id -> squad_id

    def clear(self) -> None:
        self.squads.clear()
        self.agent_squad_map.clear()

    def get_directives_config(self) -> Dict[str, Any]:
        return SettingsRegistry.get_instance().get("group_directives").get("group_directives", {})

    def form_squad(
        self,
        leader: Any,
        directive_id: str,
        target_room_id: str,
        subordinates: List[Any],
        formation_type: str = "COLUMN",
        context: Optional[Any] = None
    ) -> CommandSquad:
        """
        Forms a hierarchical command squad under a leader entity.
        Subordinates follow squad directives and transit in formation.
        """
        import uuid
        s_id = f"squad_{uuid.uuid4().hex[:8]}"
        sub_ids = [getattr(s, "id", str(s)) for s in subordinates if getattr(s, "id", str(s)) != leader.id]

        squad = CommandSquad(
            squad_id=s_id,
            leader_id=leader.id,
            directive_id=directive_id,
            target_location_id=target_room_id,
            subordinate_ids=sub_ids,
            formation_type=formation_type,
            created_tick=context.clock.current_tick if (context and hasattr(context, "clock")) else 0,
            is_active=True
        )

        self.squads[s_id] = squad
        self.agent_squad_map[leader.id] = s_id
        for sub_id in sub_ids:
            self.agent_squad_map[sub_id] = s_id

        time_iso = context.clock.current_virtual_time_iso if (context and hasattr(context, "clock")) else ""
        tick = context.clock.current_tick if (context and hasattr(context, "clock")) else 0

        leader.record_biographical_entry(
            tick, time_iso, "SQUAD_FORMED_LEADER",
            f"Formed command squad '{s_id}' under directive '{directive_id}' with {len(sub_ids)} subordinate(s) towards {target_room_id}."
        )

        if context and hasattr(context, "npcs"):
            for sub_id in sub_ids:
                sub_npc = context.npcs.get(sub_id)
                if sub_npc:
                    sub_npc.record_biographical_entry(
                        tick, time_iso, "SQUAD_JOINED_SUBORDINATE",
                        f"Joined command squad '{s_id}' under Leader {leader.name} for directive '{directive_id}' heading to {target_room_id}."
                    )

        return squad

    def disband_squad(self, squad_id: str, context: Optional[Any] = None) -> bool:
        squad = self.squads.get(squad_id)
        if not squad:
            return False

        squad.is_active = False
        self.agent_squad_map.pop(squad.leader_id, None)
        for sub_id in squad.subordinate_ids:
            self.agent_squad_map.pop(sub_id, None)

        return True

    def process_squad_movement(self, squad_id: str, context: Optional[Any] = None) -> Dict[str, Any]:
        """
        Synchronized Squad Transit: Moves all subordinates in formation toward the leader's target location.
        """
        squad = self.squads.get(squad_id)
        if not squad or not squad.is_active or not context or not hasattr(context, "npcs"):
            return {"success": False, "reason": "Squad not active or context missing."}

        leader = context.npcs.get(squad.leader_id)
        if not leader or not getattr(leader, "is_alive", True):
            # Leader deceased or missing: disband squad
            self.disband_squad(squad_id, context)
            return {"success": False, "reason": "Leader no longer active; squad disbanded."}

        leader_loc = leader.location_id
        moved_count = 0

        # Subordinates follow leader location node or transit toward target_location_id
        for sub_id in squad.subordinate_ids:
            sub = context.npcs.get(sub_id)
            if sub and getattr(sub, "is_alive", True):
                if sub.location_id != leader_loc:
                    sub.location_id = leader_loc
                    moved_count += 1

        return {
            "success": True,
            "squad_id": squad_id,
            "leader_location": leader_loc,
            "subordinates_moved": moved_count
        }

    def get_squad_synchronization_bonus(self, agent_id: str) -> float:
        """Returns squad synchronization bonus multiplier (e.g. 1.25x) if agent is in an active squad."""
        squad_id = self.agent_squad_map.get(agent_id)
        if not squad_id:
            return 1.0

        squad = self.squads.get(squad_id)
        if not squad or not squad.is_active:
            return 1.0

        cfg = self.get_directives_config().get("directives", {})
        d_spec = cfg.get(squad.directive_id, {})
        return float(d_spec.get("synchronized_execution_bonus", 1.20))