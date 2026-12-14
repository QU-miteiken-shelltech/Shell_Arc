"""Serves one folder on 127.0.0.1 for the web window. No Qt here."""
import functools
import http.server
import secrets
import threading
from pathlib import Path
from urllib.parse import quote


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Serves one folder, below a secret prefix (/<token>/...). Nothing else is reachable."""

    def __init__(self, *args, token: str, **kwargs):
        self._prefix = f"/{token}/"
        super().__init__(*args, **kwargs)

    def send_head(self):
        """Handle HEAD/GET requests, returning 404 outside the secret token prefix.

        Returns:
            File object or None as returned by ``SimpleHTTPRequestHandler.send_head``,
            or None after sending a 404 error if the request path lacks the prefix.
        """
        if not self.path.startswith(self._prefix):
            self.send_error(404)
            return None
        return super().send_head()

    def translate_path(self, path: str) -> str:
        """Strip the secret token prefix and translate the URL path to a filesystem path.

        Args:
            path: Incoming HTTP request path starting with the token prefix.

        Returns:
            Resolved local filesystem path within the served directory.
        """
        return super().translate_path("/" + path[len(self._prefix):])

    def log_message(self, format, *args) -> None:
        """Suppress standard HTTP server request logging.

        Args:
            format: Printf-style format string for the log message.
            *args: Format arguments for the log message.
        """
        pass


class LocalFolderServer:
    """Serves a folder on 127.0.0.1 (random port) while a page from it is shown.

    A real origin lets the page load its relative files (scripts, images, fetch), and
    web engines that refuse file:// URLs (WKWebView) work the same as the others."""

    def __init__(self, directory: Path):
        self.token = secrets.token_urlsafe(16)
        self.directory = Path(directory)
        handler = functools.partial(_QuietHandler, directory=str(self.directory), token=self.token)
        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def url_of(self, relative: str) -> str:
        """Build the local HTTP URL for a file relative to the served directory.

        Args:
            relative: Path relative to ``self.directory``.

        Returns:
            Full ``http://127.0.0.1`` URL containing the port, secret token,
            and URL-encoded relative path.
        """
        return f"http://127.0.0.1:{self.httpd.server_port}/{self.token}/{quote(relative)}"

    def close(self) -> None:
        """Shut down and close the underlying HTTP server."""
        self.httpd.shutdown()
        self.httpd.server_close()
