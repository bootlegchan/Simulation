"""
Hierarchical Asynchronous Event-Scheduled Time (HAEST) Kernel.
Manages continuous temporal priority queues, entity intent horizons,
and adaptive multi-rate time advances without artificial modulo gates.
"""
from dataclasses import dataclass, field
from enum import Enum
import heapq
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

@dataclass(order=True)
class TemporalEvent:
    """Deterministic, priority-ordered temporal event."""
    scheduled_tick: int
    priority: int = 50                          # Lower value = higher execution priority
    sequence_id: int = 0                        # Monotonic counter for deterministic tie-breaking
    event_type: str = field(compare=False, default="GENERIC_EVENT")
    target_id: Optional[str] = field(compare=False, default=None)
    payload: Dict[str, Any] = field(compare=False, default_factory=dict)
    callback_service: Optional[str] = field(compare=False, default=None)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scheduled_tick": self.scheduled_tick,
            "priority": self.priority,
            "sequence_id": self.sequence_id,
            "event_type": self.event_type,
            "target_id": self.target_id,
            "payload": self.payload,
            "callback_service": self.callback_service
        }

@dataclass
class IntentHorizon:
    """Represents an agent's continuous temporal action commitment."""
    action_name: str
    started_tick: int
    duration_ticks: int
    target_destination: Optional[str] = None
    can_interrupt: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def until_tick(self) -> int:
        return self.started_tick + self.duration_ticks

    def is_active(self, current_tick: int) -> bool:
        return current_tick < self.until_tick

    def remaining_ticks(self, current_tick: int) -> int:
        return max(0, self.until_tick - current_tick)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_name": self.action_name,
            "started_tick": self.started_tick,
            "duration_ticks": self.duration_ticks,
            "until_tick": self.until_tick,
            "target_destination": self.target_destination,
            "can_interrupt": self.can_interrupt,
            "metadata": self.metadata
        }



@dataclass
class ConditionGate:
    """Condition Gate regulating when a deferred task stage can surface into active execution."""
    min_energy: Optional[float] = None
    max_hunger: Optional[float] = None
    min_pleasure: Optional[float] = None
    min_passion: Optional[float] = None
    max_stress: Optional[float] = None
    required_location: Optional[str] = None
    required_partner_id: Optional[str] = None
    preferred_hour_start: Optional[float] = None
    preferred_hour_end: Optional[float] = None

    def is_satisfied(self, npc: Any, context: Any = None) -> bool:
        needs = getattr(npc, "needs", {}) or {}
        feelings = getattr(npc, "feelings", {}) or {}
        
        if self.min_energy is not None and float(needs.get("energy", 100.0)) < self.min_energy:
            return False
        if self.max_hunger is not None and float(needs.get("hunger", 0.0)) > self.max_hunger:
            return False
        if self.max_stress is not None and float(feelings.get("stress", 0.0)) > self.max_stress:
            return False
        if self.min_passion is not None and float(feelings.get("drive_p", 0.0)) < self.min_passion:
            return False
            
        if self.min_pleasure is not None and hasattr(npc, "affective_state") and npc.affective_state:
            if npc.affective_state.pleasure < self.min_pleasure:
                return False

        if self.required_location is not None:
            curr_loc = (getattr(npc, "location_id", "") or "").lower()
            if self.required_location.lower() not in curr_loc:
                return False

        if self.required_partner_id is not None and context and hasattr(context, "npcs"):
            partner = context.npcs.get(self.required_partner_id)
            if not partner or partner.location_id != npc.location_id:
                return False

        if self.preferred_hour_start is not None and self.preferred_hour_end is not None and context:
            vt = context.clock.current_virtual_time if hasattr(context, "clock") and context.clock else None
            hour = (vt.hour + vt.minute / 60.0) if vt else 12.0
            if self.preferred_hour_start <= self.preferred_hour_end:
                if not (self.preferred_hour_start <= hour <= self.preferred_hour_end):
                    return False
            else:
                if not (hour >= self.preferred_hour_start or hour <= self.preferred_hour_end):
                    return False

        return True


@dataclass
class TaskStage:
    stage_index: int
    stage_name: str
    action_name: str
    condition_gate: Optional[ConditionGate] = None
    payload: Dict[str, Any] = field(default_factory=dict)
    completed: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stage_index": self.stage_index,
            "stage_name": self.stage_name,
            "action_name": self.action_name,
            "completed": self.completed,
            "payload": self.payload
        }


@dataclass
class MultiPartTaskChain:
    chain_id: str
    chain_name: str
    unique_key: str
    stages: List[TaskStage] = field(default_factory=list)
    current_stage_index: int = 0
    status: str = "IN_PROGRESS"  # IN_PROGRESS, DEFERRED_WAIT, COMPLETED

    def get_current_stage(self) -> Optional[TaskStage]:
        if 0 <= self.current_stage_index < len(self.stages):
            return self.stages[self.current_stage_index]
        return None

    def advance_stage(self) -> bool:
        curr = self.get_current_stage()
        if curr:
            curr.completed = True
        self.current_stage_index += 1
        if self.current_stage_index >= len(self.stages):
            self.status = "COMPLETED"
            return True
        self.status = "DEFERRED_WAIT"
        return False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chain_id": self.chain_id,
            "chain_name": self.chain_name,
            "unique_key": self.unique_key,
            "current_stage_index": self.current_stage_index,
            "total_stages": len(self.stages),
            "status": self.status,
            "current_stage": self.get_current_stage().to_dict() if self.get_current_stage() else None
        }


@dataclass
class AgentIntentItem:
    intent_id: str
    action_name: str
    priority: int = 50                          # Lower value = higher priority (0-100)
    is_unique: bool = False                     # If True, deduplicated by unique_key
    unique_key: Optional[str] = None
    can_interrupt: bool = True                  # Can be suspended by a higher priority intent
    target_id: Optional[str] = None
    target_location_id: Optional[str] = None
    payload: Dict[str, Any] = field(default_factory=dict)
    status: str = "PENDING"                     # PENDING, ACTIVE, SUSPENDED, COMPLETED

    def to_dict(self) -> Dict[str, Any]:
        return {
            "intent_id": self.intent_id,
            "action_name": self.action_name,
            "priority": self.priority,
            "is_unique": self.is_unique,
            "unique_key": self.unique_key,
            "can_interrupt": self.can_interrupt,
            "target_id": self.target_id,
            "target_location_id": self.target_location_id,
            "status": self.status,
            "payload": self.payload
        }


class AgentIntentQueue:
    """Per-agent prioritized intent queue supporting unique item deduplication, interruptibility, and MultiPartTaskChains."""
    def __init__(self, agent_id: str):
        self.agent_id = agent_id
        self.queue: List[AgentIntentItem] = []
        self.active_intent: Optional[AgentIntentItem] = None
        self.completed_unique_keys: Set[str] = set()
        self.task_chains: Dict[str, MultiPartTaskChain] = {}

    def register_task_chain(self, chain: MultiPartTaskChain) -> bool:
        if chain.unique_key in self.task_chains:
            existing = self.task_chains[chain.unique_key]
            if existing.status != "COMPLETED":
                return False
        self.task_chains[chain.unique_key] = chain
        return True

    def evaluate_deferred_task_chains(self, npc: Any, context: Any) -> List[TaskStage]:
        """Evaluates deferred task chains and surfaces ready stages whose condition gates are satisfied."""
        ready_stages: List[TaskStage] = []
        for chain in list(self.task_chains.values()):
            if chain.status == "COMPLETED":
                continue
            stage = chain.get_current_stage()
            if not stage:
                chain.status = "COMPLETED"
                continue
            
            gate = stage.condition_gate
            if not gate or gate.is_satisfied(npc, context):
                ready_stages.append(stage)
        return ready_stages

    def enqueue_intent(
        self,
        action_name: str,
        priority: int = 50,
        is_unique: bool = False,
        unique_key: Optional[str] = None,
        can_interrupt: bool = True,
        target_id: Optional[str] = None,
        target_location_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None
    ) -> Optional[AgentIntentItem]:
        ukey = unique_key or f"{action_name}__{target_id or ''}"
        
        # Deduplication check for unique intents
        if is_unique:
            if ukey in self.completed_unique_keys:
                return None
            if self.active_intent and self.active_intent.is_unique and self.active_intent.unique_key == ukey:
                return None
            for item in self.queue:
                if item.is_unique and item.unique_key == ukey:
                    return None

        import uuid
        item = AgentIntentItem(
            intent_id=f"intent_{uuid.uuid4().hex[:8]}",
            action_name=action_name,
            priority=priority,
            is_unique=is_unique,
            unique_key=ukey,
            can_interrupt=can_interrupt,
            target_id=target_id,
            target_location_id=target_location_id,
            payload=payload or {}
        )

        if self.active_intent and self.active_intent.can_interrupt and item.priority < self.active_intent.priority:
            self.active_intent.status = "SUSPENDED"
            self.queue.append(self.active_intent)
            self.active_intent = item
            item.status = "ACTIVE"
        elif not self.active_intent:
            self.active_intent = item
            item.status = "ACTIVE"
        else:
            self.queue.append(item)

        self.queue.sort(key=lambda x: x.priority)
        return item

    def pop_next_intent(self) -> Optional[AgentIntentItem]:
        if self.queue:
            self.queue.sort(key=lambda x: x.priority)
            self.active_intent = self.queue.pop(0)
            self.active_intent.status = "ACTIVE"
            return self.active_intent
        self.active_intent = None
        return None

    def complete_active_intent(self) -> None:
        if self.active_intent:
            self.active_intent.status = "COMPLETED"
            if self.active_intent.is_unique and self.active_intent.unique_key:
                self.completed_unique_keys.add(self.active_intent.unique_key)
            self.active_intent = None
        self.pop_next_intent()


class HierarchicalTemporalScheduler:
    """
    Min-heap priority event scheduler coordinating asynchronous deliberation,
    intent horizon expirations, and adaptive time fast-forwarding.
    """
    _instance: Optional["HierarchicalTemporalScheduler"] = None

    @classmethod
    def get_instance(cls) -> "HierarchicalTemporalScheduler":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._event_queue: List[TemporalEvent] = []
        self._sequence_counter: int = 0
        self.cancelled_event_ids: Set[int] = set()
        self.total_events_dispatched: int = 0
        self._agent_intent_queues: Dict[str, AgentIntentQueue] = {}

    def clear(self) -> None:
        self._event_queue.clear()
        self._sequence_counter = 0
        self.cancelled_event_ids.clear()
        self.total_events_dispatched = 0
        self.cancelled_event_ids.clear()
        self.total_events_dispatched = 0

    def schedule_event(
        self,
        scheduled_tick: int,
        event_type: str,
        target_id: Optional[str] = None,
        priority: int = 50,
        payload: Optional[Dict[str, Any]] = None,
        callback_service: Optional[str] = None
    ) -> TemporalEvent:
        """Schedules a temporal event deterministically into the min-heap."""
        self._sequence_counter += 1
        event = TemporalEvent(
            scheduled_tick=scheduled_tick,
            priority=priority,
            sequence_id=self._sequence_counter,
            event_type=event_type,
            target_id=target_id,
            payload=payload or {},
            callback_service=callback_service
        )
        heapq.heappush(self._event_queue, event)
        return event

    def peek_next_tick(self) -> Optional[int]:
        """Returns the tick timestamp of the earliest due event, or None if empty."""
        while self._event_queue and self._event_queue[0].sequence_id in self.cancelled_event_ids:
            heapq.heappop(self._event_queue)
        return self._event_queue[0].scheduled_tick if self._event_queue else None

    def pop_due_events(self, current_tick: int, event_bus: Optional[Any] = None) -> List[TemporalEvent]:
        """Pops and returns all events scheduled at or before current_tick, dispatching bridged dynamic domain events."""
        due: List[TemporalEvent] = []
        while self._event_queue:
            top = self._event_queue[0]
            if top.sequence_id in self.cancelled_event_ids:
                heapq.heappop(self._event_queue)
                continue
            if top.scheduled_tick <= current_tick:
                event = heapq.heappop(self._event_queue)
                due.append(event)
                self.total_events_dispatched += 1

                # Handle bridged dynamic domain event dispatch
                if event.payload and event.payload.get("_bridge_to_event_bus") and event_bus:
                    src_id = event.target_id or "temporal_scheduler"
                    p_copy = dict(event.payload)
                    p_copy.pop("_bridge_to_event_bus", None)
                    is_recurring = p_copy.pop("_is_recurring", False)
                    interval = p_copy.pop("_recurring_interval_ticks", 0)

                    event_bus.emit_dynamic_event(
                        event_type=event.event_type,
                        tick=current_tick,
                        source_id=src_id,
                        payload=p_copy,
                        priority=event.priority
                    )

                    # Auto-reschedule recurring events
                    if is_recurring and interval > 0:
                        self.schedule_recurring_domain_event(
                            event_bus=event_bus,
                            interval_ticks=interval,
                            event_type=event.event_type,
                            source_id=src_id,
                            payload=p_copy,
                            current_tick=current_tick,
                            priority=event.priority
                        )
            else:
                break
        return due

    def schedule_delayed_domain_event(
        self,
        event_bus: Any,
        delay_ticks: int,
        event_type: str,
        source_id: str,
        payload: Optional[Dict[str, Any]] = None,
        current_tick: int = 0,
        priority: int = 50
    ) -> TemporalEvent:
        """Dynamically schedules a delayed domain event to be published at current_tick + delay_ticks."""
        p = dict(payload or {})
        p["_bridge_to_event_bus"] = True
        return self.schedule_event(
            scheduled_tick=current_tick + max(1, delay_ticks),
            event_type=event_type,
            target_id=source_id,
            priority=priority,
            payload=p
        )

    def schedule_recurring_domain_event(
        self,
        event_bus: Any,
        interval_ticks: int,
        event_type: str,
        source_id: str,
        payload: Optional[Dict[str, Any]] = None,
        current_tick: int = 0,
        priority: int = 50
    ) -> TemporalEvent:
        """Dynamically schedules a recurring domain event dispatched every interval_ticks."""
        p = dict(payload or {})
        p["_bridge_to_event_bus"] = True
        p["_is_recurring"] = True
        p["_recurring_interval_ticks"] = max(1, interval_ticks)
        return self.schedule_event(
            scheduled_tick=current_tick + max(1, interval_ticks),
            event_type=event_type,
            target_id=source_id,
            priority=priority,
            payload=p
        )

    def cancel_events_for_target(self, target_id: str, event_type: Optional[str] = None) -> int:
        """Cancels pending scheduled events for a specific target entity."""
        cancelled = 0
        for event in self._event_queue:
            if event.target_id == target_id:
                if event_type is None or event.event_type == event_type:
                    if event.sequence_id not in self.cancelled_event_ids:
                        self.cancelled_event_ids.add(event.sequence_id)
                        cancelled += 1
        return cancelled

    @property
    def pending_count(self) -> int:
        return len([e for e in self._event_queue if e.sequence_id not in self.cancelled_event_ids])

    def get_or_create_intent_queue(self, agent_id: str) -> AgentIntentQueue:
        if not hasattr(self, "_agent_intent_queues"):
            self._agent_intent_queues = {}
        if agent_id not in self._agent_intent_queues:
            self._agent_intent_queues[agent_id] = AgentIntentQueue(agent_id)
        return self._agent_intent_queues[agent_id]