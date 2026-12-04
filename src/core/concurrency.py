
import copy
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

class CommandType(str, Enum):
    PAUSE = "PAUSE"
    RESUME = "RESUME"
    STEP = "STEP"
    FAST_FORWARD = "FAST_FORWARD"
    MOUNT_PACK = "MOUNT_PACK"
    INJECT_EVENT = "INJECT_EVENT"
    SAVE_STATE = "SAVE_STATE"
    LOAD_STATE = "LOAD_STATE"

@dataclass
class SimulationCommand:
    command_type: Union[CommandType, str]
    payload: Dict[str, Any] = field(default_factory=dict)
    result_event: Optional[threading.Event] = None
    result_container: Dict[str, Any] = field(default_factory=dict)

class SnapshotStore:

    def __init__(self):
        self._snapshot: Optional[Dict[str, Any]] = None
        self._lock = threading.Lock()
        self._publish_count: int = 0

    def publish(self, snapshot: Dict[str, Any]) -> None:
        with self._lock:
            self._snapshot = snapshot
            self._publish_count += 1

    def get_latest(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._snapshot

    @property
    def publish_count(self) -> int:
        with self._lock:
            return self._publish_count

    def clear(self) -> None:
        with self._lock:
            self._snapshot = None
            self._publish_count = 0

class DedicatedSimulationRunner(threading.Thread):

    def __init__(self, engine: Any, snapshot_store: Optional[SnapshotStore] = None):
        super().__init__(name="SimulationCoreThread", daemon=True)
        self.engine = engine
        self.snapshot_store = snapshot_store or SnapshotStore()
        self.command_queue: queue.Queue[SimulationCommand] = queue.Queue()
        self.io_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="SimIO")

        self.is_running: bool = False
        self.is_paused: bool = True
        self.target_tps: float = 0.0
        self.snapshot_interval_ticks: int = 1
        self._ticks_since_snapshot: int = 0
        self._stop_event = threading.Event()

    def enqueue_command(
        self,
        command_type: Union[CommandType, str],
        payload: Optional[Dict[str, Any]] = None,
        wait: bool = False,
        timeout: Optional[float] = None
    ) -> Dict[str, Any]:

        cmd_type_str = command_type.value if hasattr(command_type, "value") else str(command_type)
        done_evt = threading.Event() if wait else None
        cmd = SimulationCommand(
            command_type=cmd_type_str,
            payload=payload or {},
            result_event=done_evt,
            result_container={}
        )
        self.command_queue.put(cmd)

        if wait and done_evt:
            success = done_evt.wait(timeout=timeout)
            if not success:
                return {"success": False, "error": f"Command '{cmd_type_str}' timed out after {timeout}s"}
            return cmd.result_container

        return {"success": True, "queued": True, "command_type": cmd_type_str}

    def start_runner(self) -> None:

        if not self.is_alive():
            self._stop_event.clear()
            self.start()

    def stop_runner(self, timeout: Optional[float] = None) -> None:
        if timeout is None:
            timeout = 5.0
        """Gracefully stops the dedicated runner thread."""
        self.is_running = False
        self._stop_event.set()
        if self.is_alive() and threading.current_thread() != self:
            self.join(timeout=timeout)
        self.io_executor.shutdown(wait=False)

    def run(self) -> None:

        self.is_running = True

        self._publish_snapshot()

        while self.is_running and not self._stop_event.is_set():
            loop_start = time.perf_counter()

            self._process_command_queue()

            if not self.is_paused and self.is_running:
                try:
                    self.engine.tick(1)
                    self._ticks_since_snapshot += 1

                    if self._ticks_since_snapshot >= self.snapshot_interval_ticks:
                        self._publish_snapshot()
                        self._ticks_since_snapshot = 0
                except Exception as e:
                    import logging
                    logging.getLogger(__name__).error(f"Error in simulation runner tick: {e}")
                    self.is_paused = True

            if self.target_tps > 0.0:
                target_period = 1.0 / self.target_tps
                elapsed = time.perf_counter() - loop_start
                sleep_time = target_period - elapsed
                if sleep_time > 0:
                    time.sleep(sleep_time)
            elif self.is_paused:
                time.sleep(0.01)

    def _process_command_queue(self) -> None:

        while not self.command_queue.empty() and self.is_running:
            try:
                cmd = self.command_queue.get_nowait()
            except queue.Empty:
                break

            try:
                res = self._execute_single_command(cmd)
                cmd.result_container.update(res)
            except Exception as e:
                cmd.result_container.update({"success": False, "error": str(e)})
            finally:
                if cmd.result_event:
                    cmd.result_event.set()

    def _execute_single_command(self, cmd: SimulationCommand) -> Dict[str, Any]:
        c_type = cmd.command_type.upper()
        p = cmd.payload

        if c_type == "PAUSE":
            self.is_paused = True
            if hasattr(self.engine, "pause"):
                self.engine.pause()
            return {"success": True, "state": "PAUSED"}

        elif c_type == "RESUME":
            self.is_paused = False
            if hasattr(self.engine, "start"):
                self.engine.start()
            return {"success": True, "state": "RUNNING"}

        elif c_type == "STEP":
            ticks = max(1, int(p.get("ticks", 1)))
            self.engine.tick(ticks)
            self._publish_snapshot()
            return {"success": True, "ticks_stepped": ticks, "current_tick": self.engine.clock.current_tick}

        elif c_type == "FAST_FORWARD":
            ticks = max(1, int(p.get("ticks", 60)))
            max_leap = max(1, int(p.get("max_leap", 60)))
            curr_t = self.engine.fast_forward(ticks, max_leap=max_leap)
            self._publish_snapshot()
            return {"success": True, "current_tick": curr_t}

        elif c_type == "MOUNT_PACK":
            pack_id = p.get("pack_id")
            if not pack_id:
                return {"success": False, "error": "Missing pack_id"}
            res = self.engine.mount_pack(pack_id)
            self._publish_snapshot()
            return {"success": True, "mount_result": res}

        elif c_type == "SAVE_STATE":
            filepath = p.get("filepath")
            from src.core.state_serialization import StateSerializationEngine
            ser = StateSerializationEngine(self.engine)
            state_data = ser.serialize_state()

            if filepath:
                future = self.io_executor.submit(ser.save_to_file, filepath)
                return {"success": True, "async_disk_write": True, "filepath": str(filepath), "schema_version": state_data.get("schema_version")}
            return {"success": True, "state_data": state_data}

        elif c_type == "LOAD_STATE":
            source = p.get("source")
            from src.core.state_serialization import StateSerializationEngine
            ser = StateSerializationEngine(self.engine)
            res = ser.load_state(source)
            self._publish_snapshot()
            return res

        return {"success": False, "error": f"Unknown command type '{c_type}'"}

    def _publish_snapshot(self) -> None:

        if hasattr(self.engine, "get_visual_api"):
            v_api = self.engine.get_visual_api()
            if hasattr(v_api, "export_read_only_snapshot"):
                snap = v_api.export_read_only_snapshot()
                self.snapshot_store.publish(snap)
