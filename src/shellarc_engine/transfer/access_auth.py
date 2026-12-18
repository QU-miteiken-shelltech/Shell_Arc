"""Login to the Cloudflare Worker through Cloudflare Access.

``cloudflared`` opens the browser, and keeps the token it gets back under
``~/.cloudflared``; ShellArc stores no credential of its own.
"""
import base64
import json
import os
import shutil
import subprocess
import webbrowser
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv


class NotLoggedInError(Exception):
    pass


class CloudflaredNotFoundError(Exception):
    """Not an ``OSError``: RPyC loses the message of those on the way to the client."""


def _api_url() -> str:
    load_dotenv(str(Path(__file__).resolve().parents[3] / ".secret/.env"))
    url = os.environ.get("API_ENTRY_URL", "")
    if not url:
        raise ValueError("API_ENTRY_URL is not set")
    return url


def is_configured() -> bool:
    """Return whether a cloud to log in to is set up (``API_ENTRY_URL``)."""
    try:
        _api_url()
    except ValueError:
        return False
    return True


def _cloudflared() -> str:
    path = shutil.which("cloudflared")
    if path is None:
        raise CloudflaredNotFoundError("cloudflared is not installed (or not on PATH)")
    return path


def start_login() -> subprocess.Popen:
    """Open the Access login page in the browser.

    Does not wait for the user: poll the returned process, which ends with
    exit code 0 once the login is done.

    Returns:
        The running ``cloudflared access login`` process.

    Raises:
        CloudflaredNotFoundError: If ``cloudflared`` is not installed.
        ValueError: If ``API_ENTRY_URL`` is not set.
    """
    # stdout carries the token: keep it out of the server log
    return subprocess.Popen(
        [_cloudflared(), "access", "login", _api_url()],
        stdout=subprocess.DEVNULL
    )


def get_token() -> str | None:
    """Return the Access token of the current login.

    Returns:
        The token (a JWT), or ``None`` when not logged in or the login has expired.

    Raises:
        CloudflaredNotFoundError: If ``cloudflared`` is not installed.
        ValueError: If ``API_ENTRY_URL`` is not set.
    """
    result = subprocess.run(
        [_cloudflared(), "access", "token", f"-app={_api_url()}"],
        capture_output=True, text=True, timeout=20
    )
    token = result.stdout.strip()
    # a JWT has three dot separated parts; anything else is a message of cloudflared
    if result.returncode != 0 or token.count(".") != 2:
        return None
    return token


def current_user() -> str | None:
    """Return the e-mail address of the logged in user, for display.

    The signature is not checked here: the Worker does that on every request.

    Returns:
        E-mail address, or ``None`` when not logged in or login is not set up.
    """
    try:
        token = get_token()
    except (CloudflaredNotFoundError, ValueError, subprocess.TimeoutExpired):
        return None
    if token is None:
        return None
    return _claims(token).get("email")


def _claims(token: str) -> dict:
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


def logout() -> None:
    """Forget the login on this computer and end the session of the browser.

    ``cloudflared`` has no logout command, so the token files it keeps are removed.
    The browser is opened on the Access logout page: without that, the next login
    would pass without asking who the user is.

    Raises:
        CloudflaredNotFoundError: If ``cloudflared`` is not installed.
        ValueError: If ``API_ENTRY_URL`` is not set.
    """
    token = get_token()
    if token is None:
        return
    claims = _claims(token)
    team_url = claims["iss"]
    audiences = claims["aud"] if isinstance(claims["aud"], list) else [claims["aud"]]
    token_dir = Path.home() / ".cloudflared"
    patterns = [f"*-{aud}-token*" for aud in audiences]
    patterns.append(f"{urlparse(team_url).netloc}-org-token*")
    for pattern in patterns:
        for path in token_dir.glob(pattern):
            path.unlink(missing_ok=True)
    webbrowser.open(f"{team_url}/cdn-cgi/access/logout")
