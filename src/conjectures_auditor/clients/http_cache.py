"""Lightweight SQLite response cache and per-host rate limiter for scientific APIs."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any


class HostRateLimiter:
    """Thread-safe minimum-interval rate limiter keyed by host/service name."""

    def __init__(self, rates_per_second: dict[str, float] | None = None) -> None:
        self._rates = rates_per_second or {}
        self._last_call: dict[str, float] = {}
        self._lock = threading.Lock()

    def wait(self, host: str, default_rate: float = 4.0) -> None:
        rate = self._rates.get(host, default_rate)
        if rate <= 0:
            return
        min_interval = 1.0 / rate
        with self._lock:
            now = time.monotonic()
            last = self._last_call.get(host, 0.0)
            sleep_for = min_interval - (now - last)
            if sleep_for > 0:
                time.sleep(sleep_for)
                now = time.monotonic()
            self._last_call[host] = now


class DiskApiCache:
    """Persistent SQLite key-value JSON cache with configurable TTL."""

    def __init__(self, db_path: Path | str, ttl_seconds: int = 604_800, enabled: bool = True) -> None:
        self.db_path = Path(db_path)
        self.ttl_seconds = ttl_seconds
        self.enabled = enabled
        self._lock = threading.Lock()
        if self.enabled:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, timeout=30.0)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS api_cache (
                    cache_key TEXT PRIMARY KEY,
                    namespace TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    cached_at REAL NOT NULL
                )
                """
            )

    @staticmethod
    def make_key(namespace: str, params: dict[str, Any]) -> str:
        raw = json.dumps({"ns": namespace, "p": params}, sort_keys=True, ensure_ascii=True)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, namespace: str, params: dict[str, Any]) -> Any | None:
        if not self.enabled or self.ttl_seconds == 0:
            return None
        key = self.make_key(namespace, params)
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json, cached_at FROM api_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
        if row is None:
            return None
        payload_json, cached_at = row
        if (time.time() - float(cached_at)) > self.ttl_seconds:
            return None
        return json.loads(payload_json)

    def set(self, namespace: str, params: dict[str, Any], value: Any) -> None:
        if not self.enabled or self.ttl_seconds == 0:
            return
        key = self.make_key(namespace, params)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO api_cache (cache_key, namespace, payload_json, cached_at)
                VALUES (?, ?, ?, ?)
                """,
                (key, namespace, json.dumps(value), time.time()),
            )
