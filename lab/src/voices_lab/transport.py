from __future__ import annotations

import socket
import subprocess
import time
from collections.abc import Callable
from typing import Any


class TunnelError(RuntimeError):
    pass


def _unused_loopback_port() -> int:
    reservation = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        reservation.bind(("127.0.0.1", 0))
        return int(reservation.getsockname()[1])
    finally:
        reservation.close()


class ManagedSshTunnel:
    def __init__(
        self,
        host: str,
        *,
        remote_port: int = 11434,
        readiness_timeout: float = 10.0,
        port_allocator: Callable[[], int] = _unused_loopback_port,
        popen_factory: Callable[..., Any] = subprocess.Popen,
        connect: Callable[..., Any] = socket.create_connection,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not host:
            raise ValueError("SSH host must not be empty")
        if not 1 <= remote_port <= 65535:
            raise ValueError("remote port must be between 1 and 65535")
        if readiness_timeout < 0:
            raise ValueError("readiness timeout must be nonnegative")
        self.host = host
        self.remote_port = remote_port
        self.readiness_timeout = readiness_timeout
        self._port_allocator = port_allocator
        self._popen_factory = popen_factory
        self._connect = connect
        self._monotonic = monotonic
        self._sleep = sleep
        self._process: Any | None = None
        self._local_port: int | None = None

    @property
    def local_port(self) -> int:
        if self._local_port is None:
            raise TunnelError("SSH tunnel is not active")
        return self._local_port

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.local_port}"

    def start(self) -> ManagedSshTunnel:
        if self._process is not None:
            raise TunnelError("SSH tunnel is already active")
        try:
            local_port = int(self._port_allocator())
            if not 1 <= local_port <= 65535:
                raise ValueError("port allocator returned an invalid port")
            command = [
                "ssh",
                "-N",
                "-o",
                "BatchMode=yes",
                "-o",
                "ExitOnForwardFailure=yes",
                "-o",
                "ConnectTimeout=10",
                "-L",
                f"127.0.0.1:{local_port}:127.0.0.1:{self.remote_port}",
                self.host,
            ]
            process = self._popen_factory(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            self._local_port = local_port
            self._process = process
            self._await_ready()
            return self
        except TunnelError:
            self.close()
            raise
        except Exception:
            self.close()
            raise TunnelError("SSH tunnel could not start") from None

    def _await_ready(self) -> None:
        deadline = self._monotonic() + self.readiness_timeout
        while True:
            if self._process is None or self._process.poll() is not None:
                raise TunnelError("SSH tunnel exited before it became ready")
            try:
                connection = self._connect(("127.0.0.1", self.local_port), 0.2)
            except OSError:
                if self._monotonic() >= deadline:
                    raise TunnelError("SSH tunnel did not become ready before the timeout") from None
                self._sleep(0.05)
                continue
            connection.close()
            return

    def close(self) -> None:
        process = self._process
        self._process = None
        self._local_port = None
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=3)
        except (subprocess.TimeoutExpired, TimeoutError):
            process.kill()
            process.wait(timeout=3)

    def __enter__(self) -> ManagedSshTunnel:
        return self.start()

    def __exit__(self, _exception_type, _exception, _traceback) -> None:
        self.close()
