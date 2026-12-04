
import json
import os
import queue
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Generic, Iterator, List, Optional, TypeVar, Union

from src.core.path_utils import get_default_data_dir
from src.configuration.settings import SettingsRegistry

T = TypeVar("T")

class TieredHistoryBuffer(Generic[T]):

    def __init__(
        self,
        domain_name: str,
        serializer: Optional[Callable[[T], Dict[str, Any]]] = None,
        deserializer: Optional[Callable[[Dict[str, Any]], T]] = None,
        log_dir: Optional[Path] = None,
        hot_limit: Optional[int] = None,
        flush_batch_size: Optional[int] = None,
        filename: Optional[str] = None,
        async_spooling: bool = True
    ):
        self.domain_name = domain_name
        self.serializer = serializer or (lambda x: x.to_dict() if hasattr(x, "to_dict") else (x if isinstance(x, dict) else vars(x)))
        self.deserializer = deserializer
        self.async_spooling = async_spooling

        cfg = SettingsRegistry.get_instance().get("storage_and_logs").get("storage_and_logs", {})
        domains_cfg = cfg.get("domains", {}).get(domain_name, {})

        base_dir = Path(log_dir or (get_default_data_dir() / cfg.get("log_dir", "logs")))
        self.log_dir = base_dir
        self.log_dir.mkdir(parents=True, exist_ok=True)

        self.hot_limit = int(hot_limit or domains_cfg.get("hot_limit", cfg.get("default_hot_limit", 500)))
        self.flush_batch_size = int(flush_batch_size or domains_cfg.get("flush_batch", cfg.get("default_flush_batch", 100)))

        fn = filename or domains_cfg.get("filename", f"{domain_name}.jsonl")
        self._file_path = self.log_dir / fn

        self.hot_buffer: List[T] = []
        self._time_index: Dict[int, List[int]] = {}
        self.total_appended_count: int = 0
        self.total_flushed_to_disk: int = 0
        self._lock = threading.Lock()

        self._disk_queue: queue.Queue = queue.Queue()
        self._worker_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        if self.async_spooling:
            self._start_worker()

    @property
    def file_path(self) -> Path:

        self.drain()
        return self._file_path

    def _start_worker(self) -> None:
        self._stop_event.clear()
        self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True, name=f"TieredBuffer-{self.domain_name}")
        self._worker_thread.start()

    def _worker_loop(self) -> None:

        while not self._stop_event.is_set() or not self._disk_queue.empty():
            try:
                batch_lines = self._disk_queue.get(timeout=0.05)
            except queue.Empty:
                continue

            try:
                with open(self._file_path, "a", encoding="utf-8") as fp:
                    for line in batch_lines:
                        fp.write(line + "\n")
            except Exception as e:
                import logging
                logging.getLogger("TieredStorage").error(f"Async disk write failed for {self.domain_name}: {e}", exc_info=True)
            finally:
                self._disk_queue.task_done()

    def append(self, item: T) -> None:

        with self._lock:
            self.hot_buffer.append(item)
            idx = len(self.hot_buffer) - 1
            t_val = getattr(item, "tick", getattr(item, "created_tick", 0))
            if isinstance(item, dict):
                t_val = item.get("tick", item.get("created_tick", 0))
            self._time_index.setdefault(int(t_val), []).append(idx)
            self.total_appended_count += 1
            should_flush = len(self.hot_buffer) >= (self.hot_limit + self.flush_batch_size)

        if should_flush:
            self._flush_batch()

    def extend(self, items: List[T]) -> None:

        for it in items:
            self.append(it)

    def _flush_batch(self) -> None:

        with self._lock:
            if not self.hot_buffer:
                return
            batch_size = min(len(self.hot_buffer), self.flush_batch_size)
            batch = self.hot_buffer[:batch_size]
            self.hot_buffer = self.hot_buffer[batch_size:]
            self.total_flushed_to_disk += len(batch)

        serialized_lines = [json.dumps(self.serializer(rec)) for rec in batch]

        if self.async_spooling and self._worker_thread and self._worker_thread.is_alive():
            self._disk_queue.put(serialized_lines)
        else:
            try:
                with open(self._file_path, "a", encoding="utf-8") as fp:
                    for line in serialized_lines:
                        fp.write(line + "\n")
            except Exception:
                with self._lock:
                    self.hot_buffer = batch + self.hot_buffer
                    self.total_flushed_to_disk -= len(batch)

    def drain(self) -> None:

        if self._worker_thread and self._worker_thread.is_alive():
            self._disk_queue.join()

    def flush(self) -> None:

        with self._lock:
            if not self.hot_buffer:
                self.drain()
                return
            records_to_flush = list(self.hot_buffer)
            self.hot_buffer.clear()
            self._time_index.clear()
            self.total_flushed_to_disk += len(records_to_flush)

        serialized_lines = [json.dumps(self.serializer(rec)) for rec in records_to_flush]
        if self.async_spooling and self._worker_thread and self._worker_thread.is_alive():
            self._disk_queue.put(serialized_lines)
            self.drain()
        else:
            try:
                with open(self._file_path, "a", encoding="utf-8") as fp:
                    for line in serialized_lines:
                        fp.write(line + "\n")
            except Exception as e:
                import logging
                logging.getLogger("TieredStorage").error(f"Flush to disk log failed for {self.domain_name} at {self._file_path}: {e}")
                with self._lock:
                    self.hot_buffer = records_to_flush + self.hot_buffer
                    self.total_flushed_to_disk -= len(records_to_flush)

    def clear(self) -> None:

        self.drain()
        with self._lock:
            self.hot_buffer.clear()
            self._time_index.clear()
            self.total_appended_count = 0
            self.total_flushed_to_disk = 0

        if self._file_path.exists():
            try:
                self._file_path.unlink()
            except Exception:
                pass

    @property
    def hot_count(self) -> int:
        with self._lock:
            return len(self.hot_buffer)

    @property
    def total_count(self) -> int:
        return self.total_appended_count

    def get_recent(self, limit: int = 50) -> List[T]:

        with self._lock:
            return list(self.hot_buffer[-limit:])

    def to_list(self) -> List[T]:

        with self._lock:
            return list(self.hot_buffer)

    def __len__(self) -> int:

        with self._lock:
            return len(self.hot_buffer)

    def __getitem__(self, idx: Any) -> Any:
        with self._lock:
            return self.hot_buffer[idx]

    def __iter__(self) -> Iterator[T]:
        with self._lock:
            items_snapshot = list(self.hot_buffer)
        return iter(items_snapshot)

    def __bool__(self) -> bool:
        return self.hot_count > 0 or self.total_appended_count > 0

    def iter_all_dicts(self) -> Iterator[Dict[str, Any]]:

        self.drain()
        if self._file_path.exists():
            try:
                with open(self._file_path, "r", encoding="utf-8") as fp:
                    for line in fp:
                        line = line.strip()
                        if line:
                            yield json.loads(line)
            except Exception as e:
                import logging
                logging.getLogger("TieredStorage").warning(f"Error reading disk archive for {self.domain_name}: {e}", exc_info=True)

        with self._lock:
            hot_snapshot = list(self.hot_buffer)
        for item in hot_snapshot:
            yield self.serializer(item)

    def query(
        self,
        min_tick: int = 0,
        max_tick: Optional[int] = None,
        filter_fn: Optional[Callable[[Dict[str, Any]], bool]] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:

        self.drain()
        results: List[Dict[str, Any]] = []

        with self._lock:
            hot_snapshot = list(self.hot_buffer)

        for item in reversed(hot_snapshot):
            rec = self.serializer(item)
            t = rec.get("tick", rec.get("created_tick", 0))
            if min_tick > 0 and t < min_tick:
                continue
            if max_tick is not None and t > max_tick:
                continue
            if filter_fn and not filter_fn(rec):
                continue
            results.append(rec)
            if limit is not None and len(results) >= limit:
                results.reverse()
                return results

        if limit is None or len(results) < limit:
            if self._file_path.exists():
                disk_records = []
                try:
                    with open(self._file_path, "r", encoding="utf-8") as fp:
                        for line in fp:
                            line = line.strip()
                            if not line:
                                continue
                            rec = json.loads(line)
                            t = rec.get("tick", rec.get("created_tick", 0))
                            if min_tick > 0 and t < min_tick:
                                continue
                            if max_tick is not None and t > max_tick:
                                continue
                            if filter_fn and not filter_fn(rec):
                                continue
                            disk_records.append(rec)
                except Exception as e:
                    import logging
                    logging.getLogger("TieredStorage").warning(f"Error querying disk archive for {self.domain_name}: {e}", exc_info=True)

                needed = (limit - len(results)) if limit is not None else len(disk_records)
                disk_take = disk_records[-needed:] if needed < len(disk_records) else disk_records
                results.reverse()
                combined = disk_take + results
                return combined

        results.reverse()
        return results
