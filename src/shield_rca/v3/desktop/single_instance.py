"""Single-instance lock guard using Win32 named mutex + fallback exclusive lockfile."""

from __future__ import annotations

import ctypes
import json
import os
import time
from pathlib import Path

ERROR_ALREADY_EXISTS = 183


class SingleInstanceGuard:
    """Guarantees only one TRINETRA desktop instance runs per user session."""

    def __init__(self, app_id: str = "Local\\TRINETRA_Desktop_v3", lock_file: Path | None = None) -> None:
        self.app_id = app_id
        self.lock_file = lock_file
        self._mutex_handle: int | None = None
        self._lock_fd: int | None = None
        self.acquired: bool = False

    def acquire(self) -> bool:
        if self.acquired:
            return True

        # Optional lockfile path (used directly in isolated tests so mutex names never collide)
        if self.lock_file is not None:
            self.lock_file.parent.mkdir(parents=True, exist_ok=True)
            for _attempt in range(2):
                try:
                    fd = os.open(str(self.lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                    payload = json.dumps({"pid": os.getpid(), "app_id": self.app_id, "ts": time.time()})
                    os.write(fd, payload.encode("utf-8"))
                    self._lock_fd = fd
                    self.acquired = True
                    return True
                except FileExistsError:
                    # Recover automatically ONLY if stored PID is demonstrably dead (stale lockfile)
                    try:
                        info = json.loads(self.lock_file.read_text(encoding="utf-8"))
                        old_pid = int(info.get("pid", 0))
                        if old_pid > 0 and old_pid != os.getpid() and not self._pid_alive(old_pid):
                            self.lock_file.unlink(missing_ok=True)
                            continue
                    except Exception:
                        pass
                    return False
            return False

        if os.name == "nt":
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.CreateMutexW(None, False, self.app_id)
            if not handle:
                return False
            last_err = kernel32.GetLastError()
            if last_err == ERROR_ALREADY_EXISTS:
                kernel32.CloseHandle(handle)
                return False
            self._mutex_handle = handle
            self.acquired = True
            return True

        return True

    def release(self) -> None:
        if self._lock_fd is not None:
            try:
                os.close(self._lock_fd)
            except OSError:
                pass
            self._lock_fd = None
        if self.lock_file is not None and self.acquired:
            try:
                self.lock_file.unlink(missing_ok=True)
            except OSError:
                pass
        if self._mutex_handle is not None and os.name == "nt":
            try:
                ctypes.windll.kernel32.CloseHandle(self._mutex_handle)
            except Exception:
                pass
            self._mutex_handle = None
        self.acquired = False

    @staticmethod
    def _pid_alive(pid: int) -> bool:
        try:
            import psutil
            return bool(psutil.pid_exists(pid))
        except Exception:
            try:
                os.kill(pid, 0)
                return True
            except OSError:
                return False

    def __enter__(self) -> "SingleInstanceGuard":
        if not self.acquire():
            raise RuntimeError("Another TRINETRA desktop instance is already running.")
        return self

    def __exit__(self, *args) -> None:
        self.release()
