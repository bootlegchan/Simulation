"""
Dynamic Physical Construction and Infrastructure Assembly Engine.
Models commissioning of physical building projects (cottages, granaries, workshops),
freight delivery of timber/stone/iron tools to worksites, and step-by-step assembly by masons/carpenters.
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

@dataclass
class ConstructionProject:
    project_id: str
    name: str
    building_category: str = "RESIDENTIAL"
    target_settlement_id: str = "settlement_oakwood"
    location_room_id: str = "room_construction_site"
    commissioner_id: str = "npc_devon"
    construction_progress: float = 0.0
    required_timber: float = 50.0
    delivered_timber: float = 0.0
    required_tools: float = 10.0
    delivered_tools: float = 0.0
    total_labor_cost_gold: float = 80.0
    paid_labor_cost_gold: float = 0.0
    is_completed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "name": self.name,
            "building_category": self.building_category,
            "location_room_id": self.location_room_id,
            "commissioner_id": self.commissioner_id,
            "construction_progress": round(self.construction_progress, 1),
            "required_timber": self.required_timber,
            "delivered_timber": self.delivered_timber,
            "is_completed": self.is_completed
        }

class ConstructionEngine:
    _instance: Optional["ConstructionEngine"] = None

    @classmethod
    def get_instance(cls) -> "ConstructionEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.projects: Dict[str, ConstructionProject] = {}
        self.total_constructions_completed: int = 0

    def clear(self) -> None:
        self.projects.clear()
        self.total_constructions_completed = 0

    def commission_project(
        self,
        project_id: str,
        name: str,
        commissioner_id: str,
        building_category: str = "RESIDENTIAL",
        location_room_id: str = "room_construction_site",
        required_timber: float = 40.0,
        required_tools: float = 8.0,
        labor_cost_gold: float = 60.0
    ) -> ConstructionProject:
        proj = ConstructionProject(
            project_id=project_id,
            name=name,
            building_category=building_category,
            location_room_id=location_room_id,
            commissioner_id=commissioner_id,
            required_timber=required_timber,
            required_tools=required_tools,
            total_labor_cost_gold=labor_cost_gold
        )
        self.projects[project_id] = proj
        return proj

    def deliver_materials(self, project_id: str, timber_amount: float = 0.0, tools_amount: float = 0.0, context: Any = None) -> Dict[str, Any]:
        proj = self.projects.get(project_id)
        if not proj or proj.is_completed:
            return {"success": False, "reason": "Project not active."}

        sc = context.get_service("supply_chain_engine") if context and hasattr(context, "get_service") else None
        if sc and timber_amount > 0:
            if sc.get_stock_level("raw_timber") >= timber_amount:
                sc.consume_stock("raw_timber", timber_amount)
                proj.delivered_timber = min(proj.required_timber, proj.delivered_timber + timber_amount)
        if sc and tools_amount > 0:
            if sc.get_stock_level("iron_tools") >= tools_amount:
                sc.consume_stock("iron_tools", tools_amount)
                proj.delivered_tools = min(proj.required_tools, proj.delivered_tools + tools_amount)

        return {"success": True, "delivered_timber": proj.delivered_timber, "delivered_tools": proj.delivered_tools}

    def execute_construction_labor(self, builder: Any, project_id: str, context: Any, tick: int = 0) -> Dict[str, Any]:
        proj = self.projects.get(project_id)
        if not proj or proj.is_completed:
            return {"success": False, "reason": "Project not active or already completed."}

        # Check delivered materials
        if proj.delivered_timber < proj.required_timber * 0.5:
            return {"success": False, "reason": "Worksite stalled: Insufficient timber delivered."}

        crafting_skill = float(builder.get_skill("crafting")) if hasattr(builder, "get_skill") else 30.0
        progress_add = round(10.0 + (crafting_skill * 0.15), 1)
        proj.construction_progress = min(100.0, round(proj.construction_progress + progress_add, 1))

        # Labor wage payout from project fund / commissioner
        wage = 2.0
        commissioner = context.npcs.get(proj.commissioner_id) if (context and hasattr(context, "npcs")) else None
        if commissioner and commissioner.wealth >= wage:
            commissioner.wealth = round(commissioner.wealth - wage, 2)
            builder.wealth = round(builder.wealth + wage, 2)
            builder.record_stat("career_earnings_gold", wage)
        elif hasattr(context, "municipal_treasury") and context.municipal_treasury and context.municipal_treasury.balance >= wage:
            context.municipal_treasury.balance = round(context.municipal_treasury.balance - wage, 2)
            builder.wealth = round(builder.wealth + wage, 2)
            builder.record_stat("career_earnings_gold", wage)

        if proj.construction_progress >= 100.0:
            proj.is_completed = True
            self.total_constructions_completed += 1
            time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {tick}"
            builder.record_biographical_entry(
                tick, time_iso, "CONSTRUCTION_COMPLETED",
                f"Completed physical construction of project '{proj.name}' at {proj.location_room_id}."
            )

        return {"success": True, "progress": proj.construction_progress, "is_completed": proj.is_completed}