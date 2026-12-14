import mimetypes
from pathlib import Path

import requests

from shellarc_engine.transfer.transfer_base import TransferBase, RemoteKeyPrefix

class FileTransfer(TransferBase):
    def __init__(self):
        super().__init__()

    def upload_file(self,
                    local_file_path: Path | str,
                    r2_key_prefix: RemoteKeyPrefix,
                    r2_filename: str,
                    ) -> str:
        """Upload a local file to remote R2 storage via presigned URL.

        Args:
            local_file_path: Path to the local file to upload.
            r2_key_prefix: Remote object key prefix.
            r2_filename: Remote filename appended to ``r2_key_prefix``.

        Returns:
            The resulting remote object key confirmed by ``/upload/complete``.
        """
        if isinstance(local_file_path, str):
            local_file_path = Path(local_file_path)
        content_type = mimetypes.guess_type(local_file_path.name)[0] or "appliction/octet-stream"
        ext = local_file_path.suffix.lstrip(".")
        r2_filename = r2_filename.lstrip("/")
        r2_key = f"{r2_key_prefix}{r2_filename}"

        resp = self._msk_post(
            url_path="/upload/presign",
            body={
                "contentType": content_type,
                "ext": ext,
                "key": r2_key
            }
        )
        resp.raise_for_status()
        info = resp.json()

        with local_file_path.open("rb") as f:
            put = requests.put(
                url=info["url"],
                data=f,
                headers=info["headers"],
                timeout=300
            )
        put.raise_for_status()

        resp = self._msk_post(
            url_path="/upload/complete",
            body={"key": info["key"]}
        )
        resp.raise_for_status()

        return info["key"]

    def download_file(self,
                      r2_key_prefix: RemoteKeyPrefix,
                      r2_filename: str,
                      local_destination_path: Path | str
                      ) -> Path:
        """Download a file from remote R2 storage via presigned URL.

        Args:
            r2_key_prefix: Remote object key prefix.
            r2_filename: Remote filename appended to ``r2_key_prefix``.
            local_destination_path: Local file path where the downloaded bytes
                are written.

        Returns:
            ``Path`` to the downloaded local file.

        Raises:
            ValueError: If ``local_destination_path`` points to an existing
                directory.
        """
        if isinstance(local_destination_path, str):
            local_destination_path = Path(local_destination_path)
        if local_destination_path.is_dir():
            raise ValueError("User cannot download a file as a folder")
        r2_filename = r2_filename.lstrip("/")
        r2_key = f"{r2_key_prefix}{r2_filename}"
        print(r2_key)

        resp = self._msk_post(
            url_path="/download/presign",
            body={
                "key": r2_key,
                "filename": r2_filename
            }
        )
        resp.raise_for_status()
        presigned_url = resp.json()["url"]

        with requests.get(url=presigned_url, stream=True, timeout=600) as resp:
            resp.raise_for_status()
            with local_destination_path.open("wb") as f:
                for chunk in resp.iter_content(chunk_size=1024 * 1024):
                    f.write(chunk)

        return local_destination_path




