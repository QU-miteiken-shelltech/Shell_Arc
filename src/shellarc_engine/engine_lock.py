"""One lock for the whole engine: while someone is using it, everyone else waits.

Every call that reaches the engine over RPyC (GUI, CLI, MCP) takes ENGINE_LOCK for the length
of the call, and a workflow holds it for its whole run. MSK keeps process-global state, so two
users must not touch it at the same time.
"""
import threading
from concurrent.futures import Future

from rpyc.core import consts
from rpyc.core.service import ClassicService

ENGINE_LOCK = threading.RLock()
ENGINE_LOCK_TIMEOUT_SEC = 5.0


class EngineBusyError(RuntimeError):
    """The engine is being used by someone else and did not become free in time."""


class EngineExclusiveLock:
    """Hold the engine lock in a ``with`` block. ``timeout=None`` waits as long as it takes."""

    def __init__(self, timeout: float | None = ENGINE_LOCK_TIMEOUT_SEC):
        self.timeout = timeout

    def __enter__(self):
        if not ENGINE_LOCK.acquire(timeout=-1 if self.timeout is None else self.timeout):
            raise EngineBusyError("The ShellArc engine is in use by someone else. Try again later")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        ENGINE_LOCK.release()


class LockedClassicService(ClassicService):
    """ClassicService whose every remote call runs under the engine lock.

    Calls on a Future are let through: a client polls the Future of a running workflow, and
    the workflow holds the lock until it ends."""

    def on_connect(self, conn):
        super().on_connect(conn)
        for handler_id in (consts.HANDLE_CALL, consts.HANDLE_CALLATTR):
            def locked_handler(conn, obj, *args, _handler=conn._HANDLERS[handler_id]):
                # CALL gets a bound method, CALLATTR gets the owner object
                if isinstance(getattr(obj, "__self__", obj), Future):
                    return _handler(conn, obj, *args)
                with EngineExclusiveLock():
                    return _handler(conn, obj, *args)
            conn._HANDLERS[handler_id] = locked_handler
