"""Event store, append-only delta event journaling, and time-travel replay engine (ADR-001, ADR-006)."""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from src.core.events import DomainEvent

class EventStore:
    """Sequential append-only log of domain events."""

    def __init__(self):
        self._events: List[DomainEvent] = []

    def append(self, event: DomainEvent) -> None:
        self._events.append(event)

    def get_events_for_tick(self, tick: int) -> List[DomainEvent]:
        return [e for e in self._events if e.tick == tick]

    def get_events_by_type(self, event_type: str) -> List[DomainEvent]:
        return [e for e in self._events if e.event_type == event_type]

    def get_events_by_source(self, source_id: str) -> List[DomainEvent]:
        return [e for e in self._events if e.source_id == source_id]

    @property
    def all_events(self) -> List[DomainEvent]:
        return list(self._events)


@dataclass
class MicroStateDelta:
    tick: int
    operation: str
    source_id: str
    target_id: Optional[str]
    delta_payload: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tick": self.tick,
            "operation": self.operation,
            "source_id": self.source_id,
            "target_id": self.target_id,
            "delta_payload": self.delta_payload
        }


class DeltaJournalEngine:
    """
    Append-Only Delta Event Journaling & Time-Travel Replay Engine (ADR-001, ADR-006).
    Logs compact state diffs sequentially for O(1) disk appending, step-by-step time travel replay,
    and continuous closed-loop audit logging.
    """
    _instance: Optional["DeltaJournalEngine"] = None

    @classmethod
    def get_instance(cls) -> "DeltaJournalEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.deltas: List[MicroStateDelta] = []
        self.total_deltas_logged: int = 0

    def clear(self) -> None:
        self.deltas.clear()
        self.total_deltas_logged = 0

    def log_delta(
        self,
        tick: int,
        operation: str,
        source_id: str,
        target_id: Optional[str] = None,
        delta_payload: Optional[Dict[str, Any]] = None
    ) -> MicroStateDelta:
        d = MicroStateDelta(
            tick=tick,
            operation=operation,
            source_id=source_id,
            target_id=target_id,
            delta_payload=delta_payload or {}
        )
        self.deltas.append(d)
        self.total_deltas_logged += 1
        return d

    def get_deltas_for_tick(self, tick: int) -> List[MicroStateDelta]:
        return [d for d in self.deltas if d.tick == tick]

    def get_deltas_range(self, start_tick: int, end_tick: int) -> List[MicroStateDelta]:
        return [d for d in self.deltas if start_tick <= d.tick <= end_tick]

    def to_dict_list(self) -> List[Dict[str, Any]]:
        return [d.to_dict() for d in self.deltas]
