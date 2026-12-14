from typing import Optional

from shellarc_engine.transfer.transfer_base import TransferBase

class DurableLock(TransferBase):
    def __init__(self):
        super().__init__()

    def acquire_lock(self, metadata: Optional[dict]=None) -> str | None:
        """Attempt to acquire the remote ``"MSK_submission"`` durable lock.

        Args:
            metadata: Optional metadata dictionary to attach to the lock lease.

        Returns:
            Lock ownership token string on success, or ``None`` if the lock is
            already held (HTTP 409).
        """
        resp = self._msk_post(
            url_path="/lock/acquire",
            body={
                "name": "MSK_submission",
                "ttlSec": 65,
                "metadata": metadata if metadata is not None else ""
            }
        )
        if resp.status_code == 409:
            return None
        resp.raise_for_status()
        return resp.json().get("token", None)

    def query_lock_info(self) -> dict:
        """Query detailed status and metadata for the ``"MSK_submission"`` lock.

        Returns:
            JSON response dictionary describing the current lock state.
        """
        resp = self._msk_post(
            url_path="/lock/info",
            body={"name": "MSK_submission"}
        )
        resp.raise_for_status()
        return resp.json()

    def is_locked(self) -> bool:
        """Check whether the ``"MSK_submission"`` lock is currently held.

        Returns:
            ``True`` if locked, ``False`` otherwise.
        """
        resp = self._msk_post(
            url_path="/lock/status",
            body={"name": "MSK_submission"}
        )
        resp.raise_for_status()
        return resp.json().get("locked")

    def match_token(self, token: str) -> bool:
        """Verify whether ``token`` matches the active ``"MSK_submission"`` lock.

        Args:
            token: Lock ownership token to validate.

        Returns:
            ``True`` if ``token`` matches the current lock owner, ``False``
            otherwise.
        """
        resp = self._msk_post(
            url_path="/lock/token_match",
            body={
                "name": "MSK_submission",
                "token": token
            }
        )
        resp.raise_for_status()
        return resp.json().get("matched")

    def release_lock(self, token: str) -> dict:
        """Release the ``"MSK_submission"`` durable lock using its ownership token.

        Args:
            token: Lock ownership token returned by ``acquire_lock()``.

        Returns:
            JSON response dictionary from the lock release endpoint.
        """
        resp = self._msk_post(
            url_path="/lock/release",
            body={
                "name": "MSK_submission",
                "token": token  
            }
        )
        resp.raise_for_status()
        return resp.json()


class LockRemote:
    def __init__(self, metadata: Optional[dict]=None):
        self.metadata = metadata
        self.token = None
        self.durable_locker = DurableLock()

    def __enter__(self):
        self.token = (self.durable_locker.acquire_lock(metadata=self.metadata) 
                      if not self.durable_locker.is_locked() else None)
        return self

    def __exit__(self, *exc):
        if self.token is not None:
            self.durable_locker.release_lock(token=self.token)