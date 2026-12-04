from src.core.tiered_storage import TieredHistoryBuffer
"""In-memory domain event bus, pub/sub distribution, dynamic predicate filters, pattern matching, and event streaming."""
from dataclasses import dataclass, field
import fnmatch
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import uuid
import time

@dataclass(frozen=True)
class DomainEvent:
    event_type: str
    tick: int
    source_id: str
    payload: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0
    timestamp: float = field(default_factory=time.time)

    def sort_key(self) -> Tuple[int, int, str, str]:
        """HAEST Same-Tick Deterministic Tie-Breaking Sort Key (ADR-001)."""
        return (self.tick, -self.priority, self.source_id, self.event_type)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type,
            "tick": self.tick,
            "source_id": self.source_id,
            "payload": dict(self.payload),
            "timestamp": round(self.timestamp, 4)
        }


@dataclass
class DynamicSubscription:
    subscription_id: str
    subscription_type: str               # EXACT, PATTERN, PREDICATE
    target_event_type: Optional[str] = None
    pattern: Optional[str] = None
    predicate_fn: Optional[Callable[[DomainEvent], bool]] = None
    callback: Optional[Callable[[DomainEvent], None]] = None


class EventBus:
    """Publish-subscribe domain event dispatcher with dynamic custom event registration, predicate filtering, pattern wildcards, and live event streaming."""

    def __init__(self, log_manager: Optional[Any] = None):
        # event_type -> List[Callable[[DomainEvent], None]]
        self._subscribers: Dict[str, List[Callable[[DomainEvent], None]]] = {}
        # subscription_id -> DynamicSubscription
        self._dynamic_subscriptions: Dict[str, DynamicSubscription] = {}
        # event_type -> {required_keys: List[str], validator: Callable}
        self._custom_event_schemas: Dict[str, Dict[str, Any]] = {}

        self.history: TieredHistoryBuffer[DomainEvent] = TieredHistoryBuffer(
            domain_name="domain_events",
            serializer=lambda e: e.to_dict()
        )
        self.log_manager = log_manager

    def register_custom_event_type(
        self,
        event_type: str,
        required_payload_keys: Optional[List[str]] = None,
        schema_validator: Optional[Callable[[Dict[str, Any]], bool]] = None
    ) -> None:
        """Dynamically registers a custom event type with optional payload validation rules."""
        self._custom_event_schemas[event_type] = {
            "required_keys": required_payload_keys or [],
            "validator": schema_validator
        }

    def subscribe(self, event_type: str, callback: Callable[[DomainEvent], None]) -> str:
        """Subscribes callback to exact event type and returns a subscription ID."""
        sub_id = f"sub_exact_{uuid.uuid4().hex[:8]}"
        self._subscribers.setdefault(event_type, []).append(callback)
        self._dynamic_subscriptions[sub_id] = DynamicSubscription(
            subscription_id=sub_id,
            subscription_type="EXACT",
            target_event_type=event_type,
            callback=callback
        )
        return sub_id

    def subscribe_pattern(self, pattern: str, callback: Callable[[DomainEvent], None]) -> str:
        """Dynamically subscribes callback using fnmatch wildcard pattern (e.g. 'CRIME_*', 'ECONOMIC_*')."""
        sub_id = f"sub_pat_{uuid.uuid4().hex[:8]}"
        ds = DynamicSubscription(
            subscription_id=sub_id,
            subscription_type="PATTERN",
            pattern=pattern,
            callback=callback
        )
        self._dynamic_subscriptions[sub_id] = ds
        return sub_id

    def subscribe_predicate(self, predicate_fn: Callable[[DomainEvent], bool], callback: Callable[[DomainEvent], None]) -> str:
        """Dynamically subscribes callback with custom boolean predicate filter."""
        sub_id = f"sub_pred_{uuid.uuid4().hex[:8]}"
        ds = DynamicSubscription(
            subscription_id=sub_id,
            subscription_type="PREDICATE",
            predicate_fn=predicate_fn,
            callback=callback
        )
        self._dynamic_subscriptions[sub_id] = ds
        return sub_id

    def unsubscribe_by_id(self, subscription_id: str) -> bool:
        """Dynamically unsubscribes a handler using its subscription ID."""
        if subscription_id not in self._dynamic_subscriptions:
            return False

        ds = self._dynamic_subscriptions.pop(subscription_id)
        if ds.subscription_type == "EXACT" and ds.target_event_type and ds.callback:
            if ds.target_event_type in self._subscribers and ds.callback in self._subscribers[ds.target_event_type]:
                self._subscribers[ds.target_event_type].remove(ds.callback)
        return True

    def unsubscribe(self, event_type: str, callback: Callable[[DomainEvent], None]) -> None:
        if event_type in self._subscribers and callback in self._subscribers[event_type]:
            self._subscribers[event_type].remove(callback)

    def validate_event_payload(self, event: DomainEvent) -> bool:
        """Validates payload against registered dynamic custom schemas."""
        schema = self._custom_event_schemas.get(event.event_type)
        if not schema:
            return True

        req = schema.get("required_keys", [])
        for k in req:
            if k not in event.payload:
                return False

        val_fn = schema.get("validator")
        if val_fn and not val_fn(event.payload):
            return False

        return True

    def emit_dynamic_event(
        self,
        event_type: str,
        tick: int,
        source_id: str,
        payload: Optional[Dict[str, Any]] = None,
        priority: int = 0
    ) -> DomainEvent:
        """Dynamically constructs, validates, and dispatches a custom domain event."""
        evt = DomainEvent(
            event_type=event_type,
            tick=tick,
            source_id=source_id,
            payload=payload or {},
            priority=priority
        )
        self.publish(evt)
        return evt

    def publish(self, event: DomainEvent) -> None:
        """Dispatches event across exact subscribers, pattern wildcards, and predicate filters."""
        # Dynamic schema check
        if not self.validate_event_payload(event):
            import logging
            logging.getLogger("EventBus").warning(f"Event payload validation failed for custom event {event.event_type}")

        self.history.append(event)

        # 1. Exact subscribers
        for cb in list(self._subscribers.get(event.event_type, [])):
            try:
                cb(event)
            except Exception as e:
                import logging
                logging.getLogger("EventBus").error(f"Subscriber failure on event {event.event_type}: {e}", exc_info=True)

        # 2. Wildcard subscribers
        for cb in list(self._subscribers.get("*", [])):
            try:
                cb(event)
            except Exception as e:
                import logging
                logging.getLogger("EventBus").error(f"Subscriber failure on event {event.event_type}: {e}", exc_info=True)

        # 3. Dynamic Pattern & Predicate Subscriptions
        for sub_id, ds in list(self._dynamic_subscriptions.items()):
            if ds.subscription_type == "EXACT":
                continue
            
            should_invoke = False
            if ds.subscription_type == "PATTERN" and ds.pattern and fnmatch.fnmatch(event.event_type, ds.pattern):
                should_invoke = True
            elif ds.subscription_type == "PREDICATE" and ds.predicate_fn and ds.predicate_fn(event):
                should_invoke = True

            if should_invoke and ds.callback:
                try:
                    ds.callback(event)
                except Exception as e:
                    import logging
                    logging.getLogger("EventBus").error(f"Dynamic subscription {sub_id} failure on event {event.event_type}: {e}", exc_info=True)

    def get_stream(self, since_timestamp: float = 0.0, limit: int = 100) -> List[Dict[str, Any]]:
        """Returns new chronological events emitted strictly after since_timestamp for live UI polling/SSE."""
        matching = [
            e.to_dict() for e in self.history.hot_buffer
            if e.timestamp > since_timestamp
        ]
        return matching[:limit]

    def query_events(
        self,
        event_type: Optional[str] = None,
        source_id: Optional[str] = None,
        entity_id: Optional[str] = None,
        min_tick: int = 0,
        max_tick: Optional[int] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Filter historical domain events by event type, source service, involved entity, and tick range across RAM and disk logs."""
        def match_filter(rec: Dict[str, Any]) -> bool:
            if event_type and rec.get("event_type") != event_type:
                return False
            if source_id and rec.get("source_id") != source_id:
                return False
            if entity_id:
                s_id = rec.get("source_id")
                payload = rec.get("payload", {})
                matches = (s_id == entity_id or any(v == entity_id for v in payload.values() if isinstance(v, str)))
                if not matches:
                    return False
            return True

        return self.history.query(
            min_tick=min_tick,
            max_tick=max_tick,
            filter_fn=match_filter,
            limit=limit
        )

    def get_entity_timeline(self, entity_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns the chronological domain event audit trail for an individual citizen or building."""
        return self.query_events(entity_id=entity_id, limit=limit)

    def clear_subscribers(self) -> None:
        """Removes all registered event callbacks to prevent cross-run object retention."""
        self._subscribers.clear()
        self._dynamic_subscriptions.clear()
        self._custom_event_schemas.clear()

    def clear(self, clear_subscribers: bool = False) -> None:
        """Clears event history and optionally all registered subscribers."""
        self.history.clear()
        if clear_subscribers:
            self.clear_subscribers()