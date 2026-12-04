from concurrent.futures import ThreadPoolExecutor
"""Modular simulation subsystem pipeline kernel with adaptive multi-rate dispatching, middleware interceptors, and live profiling."""
from abc import ABC, abstractmethod
from enum import Enum
import time
from typing import Any, Callable, Dict, List, Optional
from src.core.context import WorldContext

class TickStage(Enum):
    PRE_TICK_ENVIRONMENT = "PRE_TICK_ENVIRONMENT"
    COGNITIVE_DECISION = "COGNITIVE_DECISION"
    ACTION_EXECUTION = "ACTION_EXECUTION"
    ECONOMIC_PRODUCTION = "ECONOMIC_PRODUCTION"
    SOCIAL_AND_RELATIONAL = "SOCIAL_AND_RELATIONAL"
    URBAN_METABOLISM = "URBAN_METABOLISM"
    POST_TICK_MAINTENANCE = "POST_TICK_MAINTENANCE"

class ISimulationSubsystem(ABC):
    """Abstract contract for modular simulation subsystems."""
    subsystem_id: str = "base_subsystem"
    name: str = "Base Subsystem"
    tick_stage: TickStage = TickStage.ACTION_EXECUTION
    tick_frequency: int = 1
    execution_priority: int = 50
    is_enabled: bool = True

    @abstractmethod
    def initialize(self, context: WorldContext) -> None:
        pass

    @abstractmethod
    def on_tick(self, tick: int, context: WorldContext) -> None:
        pass

    def on_tick_adaptive(self, tick: int, context: WorldContext, delta_ticks: int = 1) -> None:
        """Adaptive multi-rate tick dispatching. Defaults to calling standard on_tick."""
        self.on_tick(tick, context)

class SubsystemPipelineManager:
    """Manages ordered dispatching of subsystems per tick stage with middleware interceptors and live profiling."""

    def __init__(self):
        self.subsystems: List[ISimulationSubsystem] = []
        self.subsystem_timings_ms: Dict[str, float] = {}
        self.subsystem_call_counts: Dict[str, int] = {}
        self.subsystem_errors: Dict[str, int] = {}
        self.total_pipeline_time_ms: float = 0.0
        self.recent_tick_durations_ms: List[float] = []
        self.parallel_dispatch_enabled: bool = True
        self.pre_interceptors: Dict[TickStage, List[Callable[..., None]]] = {s: [] for s in TickStage}
        self.post_interceptors: Dict[TickStage, List[Callable[..., None]]] = {s: [] for s in TickStage}

    def register_middleware_interceptor(self, stage: TickStage, callback: Callable[..., None], is_post: bool = False) -> None:
        """Registers a non-destructive pre-stage or post-stage middleware interceptor callback."""
        target_dict = self.post_interceptors if is_post else self.pre_interceptors
        target_dict.setdefault(stage, []).append(callback)

    def register_subsystem(self, subsystem: ISimulationSubsystem) -> None:
        self.subsystems.append(subsystem)
        self.subsystems.sort(key=lambda s: s.execution_priority)
        if subsystem.subsystem_id not in self.subsystem_timings_ms:
            self.subsystem_timings_ms[subsystem.subsystem_id] = 0.0
            self.subsystem_call_counts[subsystem.subsystem_id] = 0
            self.subsystem_errors[subsystem.subsystem_id] = 0

    def load_from_manifest(self, manifest: Dict[str, Any], context: WorldContext) -> None:
        """
        Configures subsystems dynamically from a declarative manifest:
        Adjusts enabled status, execution priorities, and tick frequencies.
        """
        if not manifest:
            return
        sub_configs = manifest.get("subsystems", {})
        if isinstance(sub_configs, list):
            sub_configs = {item.get("id"): item for item in sub_configs if isinstance(item, dict) and "id" in item}

        for sub in self.subsystems:
            if sub.subsystem_id in sub_configs:
                cfg = sub_configs[sub.subsystem_id]
                if "is_enabled" in cfg:
                    sub.is_enabled = bool(cfg["is_enabled"])
                if "execution_priority" in cfg:
                    sub.execution_priority = int(cfg["execution_priority"])
                if "tick_frequency" in cfg:
                    sub.tick_frequency = max(1, int(cfg["tick_frequency"]))

        self.subsystems.sort(key=lambda s: s.execution_priority)

    def load_pipeline_from_settings(self, context: WorldContext) -> bool:
        """
        Inversion-of-Control (IoC) dynamic subsystem loader:
        Loads, instantiates, and mounts subsystems declared in pipeline.json manifest.
        """
        try:
            from src.configuration.settings import SettingsRegistry
            import importlib
            p_cfg = SettingsRegistry.get_instance().get("pipeline")
            manifest = p_cfg.get("pipeline", p_cfg)
            sub_list = manifest.get("subsystems", [])

            if not sub_list:
                return False

            existing_ids = {s.subsystem_id for s in self.subsystems}

            for spec in sub_list:
                if not isinstance(spec, dict):
                    continue
                s_id = spec.get("id")
                if s_id in existing_ids:
                    continue
                mod_path = spec.get("module")
                cls_name = spec.get("class")
                if mod_path and cls_name:
                    try:
                        mod = importlib.import_module(mod_path)
                        cls = getattr(mod, cls_name)
                        instance: ISimulationSubsystem = cls()
                        if "execution_priority" in spec:
                            instance.execution_priority = int(spec["execution_priority"])
                        if "tick_frequency" in spec:
                            instance.tick_frequency = int(spec["tick_frequency"])
                        if "is_enabled" in spec:
                            instance.is_enabled = bool(spec["is_enabled"])
                        self.register_subsystem(instance)
                        instance.initialize(context)
                    except Exception as e:
                        import logging
                        logging.getLogger(__name__).warning(f"Error instantiating subsystem {s_id}: {e}")
            return len(self.subsystems) > 0
        except Exception:
            return False

    def dispatch_stage(self, stage: TickStage, tick: int, context: WorldContext, delta_ticks: int = 1) -> None:
        # 1. Pre-Stage Middleware Interceptors
        for interceptor in self.pre_interceptors.get(stage, []):
            try:
                interceptor(tick, context, delta_ticks=delta_ticks)
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"Error in pre-stage interceptor for {stage}: {e}")

        # 2. Stage Subsystems Execution
        for sub in self.subsystems:
            if sub.is_enabled and sub.tick_stage == stage:
                freq = max(1, sub.tick_frequency)
                # True if due on this tick or boundary was crossed during delta_ticks
                is_due = (
                    freq <= 1
                    or tick % freq == 0
                    or (delta_ticks > 1 and (tick // freq != (tick - delta_ticks) // freq))
                )
                if is_due:
                    t0 = time.perf_counter()
                    try:
                        if hasattr(sub, "on_tick_adaptive"):
                            sub.on_tick_adaptive(tick, context, delta_ticks=delta_ticks)
                        else:
                            sub.on_tick(tick, context)
                    except Exception as e:
                        self.subsystem_errors[sub.subsystem_id] = self.subsystem_errors.get(sub.subsystem_id, 0) + 1
                        raise e
                    finally:
                        dur_ms = (time.perf_counter() - t0) * 1000.0
                        self.subsystem_timings_ms[sub.subsystem_id] = self.subsystem_timings_ms.get(sub.subsystem_id, 0.0) + dur_ms
                        self.subsystem_call_counts[sub.subsystem_id] = self.subsystem_call_counts.get(sub.subsystem_id, 0) + 1

        # 3. Post-Stage Middleware Interceptors
        for interceptor in self.post_interceptors.get(stage, []):
            try:
                interceptor(tick, context, delta_ticks=delta_ticks)
            except Exception as e:
                import logging
                logging.getLogger(__name__).warning(f"Error in post-stage interceptor for {stage}: {e}")

    def dispatch_tick(self, tick: int, context: WorldContext, delta_ticks: int = 1) -> None:
        t0 = time.perf_counter()

        # Pop due temporal events and dynamically dispatch bridged domain events
        scheduler = context.get_service("temporal_scheduler") if context else None
        if scheduler and hasattr(scheduler, "pop_due_events"):
            scheduler.pop_due_events(tick, event_bus=context.event_bus)

        for stage in TickStage:
            self.dispatch_stage(stage, tick, context, delta_ticks=delta_ticks)

        tick_dur_ms = (time.perf_counter() - t0) * 1000.0
        self.total_pipeline_time_ms += tick_dur_ms
        self.recent_tick_durations_ms.append(tick_dur_ms)
        if len(self.recent_tick_durations_ms) > 100:
            self.recent_tick_durations_ms = self.recent_tick_durations_ms[-100:]

    def get_performance_profile(self) -> Dict[str, Any]:
        """Returns detailed live timing profile across all simulation subsystems."""
        avg_tick = sum(self.recent_tick_durations_ms) / max(1, len(self.recent_tick_durations_ms)) if self.recent_tick_durations_ms else 0.0
        return {
            "subsystem_timings_ms": {k: round(v, 2) for k, v in self.subsystem_timings_ms.items()},
            "subsystem_call_counts": dict(self.subsystem_call_counts),
            "subsystem_errors": dict(self.subsystem_errors),
            "avg_tick_duration_ms": round(avg_tick, 3),
            "total_pipeline_time_ms": round(self.total_pipeline_time_ms, 2),
            "active_subsystems_count": sum(1 for s in self.subsystems if s.is_enabled),
            "total_registered_subsystems": len(self.subsystems)
        }

    def reset_profiling(self) -> None:
        """Resets timing statistics."""
        for k in self.subsystem_timings_ms:
            self.subsystem_timings_ms[k] = 0.0
            self.subsystem_call_counts[k] = 0
            self.subsystem_errors[k] = 0
        self.total_pipeline_time_ms = 0.0
        self.recent_tick_durations_ms.clear()


class AdaptiveTickDispatcher:
    """
    Event-driven adaptive tick rate tuner:
    Calculates optimal leap sizes based on world entropy, night cycles, and event boundaries.
    """
    @staticmethod
    def calculate_optimal_leap(context: WorldContext, max_cap: int = 120) -> int:
        scheduler = context.get_service("temporal_scheduler") if context else None
        next_event = scheduler.peek_next_tick() if (scheduler and hasattr(scheduler, "peek_next_tick")) else None

        active_count = 0
        if hasattr(context, "npcs") and context.npcs:
            active_count = sum(1 for n in context.npcs.values() if getattr(n, "is_alive", True) and "SLEEP" not in getattr(n, "current_action", ""))

        if active_count <= 2:
            optimal_leap = min(max_cap, 60)
        elif active_count <= 10:
            optimal_leap = min(max_cap, 15)
        else:
            optimal_leap = 1

        cur_tick = context.clock.current_tick if (context and hasattr(context, "clock") and context.clock) else 0
        if next_event and next_event > cur_tick:
            return max(1, min(optimal_leap, next_event - cur_tick))
        return max(1, optimal_leap)
