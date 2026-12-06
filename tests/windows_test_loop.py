"""Only for socket-free ASGI tests on Windows where CPython's wakeup socket is blocked."""
import asyncio
import _winapi
from asyncio.windows_utils import PipeHandle, pipe

class PipeWakeupLoop(asyncio.ProactorEventLoop):
    def _make_self_pipe(self):
        reader, writer = pipe(overlapped=(True, False))
        self._ssock = PipeHandle(reader)
        self._csock = PipeHandle(writer)
        self._internal_fds += 1

    def _write_to_self(self):
        if self._csock is not None:
            _winapi.WriteFile(self._csock.fileno(), b"\0")

