import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from dotenv import load_dotenv

import requests

from shellarc_engine.transfer import access_auth

class RemoteKeyPrefix(StrEnum):
    PROJECT_FILE = "production/stage/"
    DATA_BINARY = "production/data/"
    DELIVERIES = "production/delivery/"
    NOTIFICATIONS = "production/notice/"

class TransferBase:
    def __init__(self):
        load_dotenv(str(Path(__file__).resolve().parents[3] / ".secret/.env"))
        self.API_URL = os.environ["API_ENTRY_URL"]

    def _msk_post(self, url_path: str, body: dict, timeout: int=20) -> requests.Response:
        if not url_path.startswith("/"):
            url_path = f"/{url_path}"
        token = access_auth.get_token()
        if token is None:
            raise access_auth.NotLoggedInError("Not logged in to the cloud")
        resp = requests.post(
            url=f"{self.API_URL}{url_path}",
            headers={"cf-access-token": token},
            json=body,
            timeout=timeout,
            allow_redirects=False   # Access answers a rejected token with its login page
        )
        if resp.status_code in (302, 401):
            raise access_auth.NotLoggedInError("The cloud rejected the login. Log in again")
        return resp
