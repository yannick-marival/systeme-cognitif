"""Small, shared storage primitives for local eBay marketplace data.

The eBay exporter and the account-deletion webhook both mutate files below
``opportunity_imports``.  These helpers make those mutations serialisable
across local processes and replace JSON files atomically.  They do not read
credentials or business data at import time.
"""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
from pathlib import Path
from time import monotonic, sleep
from typing import Any, Iterator
from uuid import uuid4


LOCK_FILE_NAME = ".marketplace-write.lock"
LOCK_TIMEOUT_SECONDS = 2.0
LOCK_POLL_SECONDS = 0.05


class MarketplaceStorageBusy(RuntimeError):
    """A concurrent marketplace mutation did not release its lock in time."""


def _lock_once(handle) -> None:
    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        return

    import fcntl

    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(handle) -> None:
    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        return

    import fcntl

    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


@contextmanager
def marketplace_write_lock(imports_root: str | Path, *, timeout_seconds: float = LOCK_TIMEOUT_SECONDS) -> Iterator[None]:
    """Acquire the local, cross-process lock for a marketplace mutation.

    The lock file has no personal data.  A bounded wait lets a webhook return
    a retryable error rather than acknowledging a deletion it could not make
    durable.
    """
    root = Path(imports_root)
    lock_path = root / LOCK_FILE_NAME
    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
        with lock_path.open("a+b") as handle:
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
                os.fsync(handle.fileno())

            deadline = monotonic() + timeout_seconds
            while True:
                try:
                    _lock_once(handle)
                    break
                except OSError as exc:
                    if monotonic() >= deadline:
                        raise MarketplaceStorageBusy("marketplace storage is busy") from exc
                    sleep(LOCK_POLL_SECONDS)

            try:
                yield
            finally:
                _unlock(handle)
    except MarketplaceStorageBusy:
        raise
    except OSError as exc:
        raise MarketplaceStorageBusy("marketplace storage is unavailable") from exc


def write_json_atomically(path: str | Path, payload: Any) -> None:
    """Persist a JSON value with a same-directory atomic replacement."""
    destination = Path(path)
    temporary = destination.with_name("." + destination.name + "." + uuid4().hex + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
    finally:
        if temporary.exists():
            temporary.unlink()
