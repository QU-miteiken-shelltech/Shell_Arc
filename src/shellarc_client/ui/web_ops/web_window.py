"""A window that shows an HTML file in the web engine of the OS (pywebview).

    python -m shellarc_client.ui.web_ops.web_window <file.html> [--title TEXT]

WKWebView on macOS, WebView2 on Windows, WebKitGTK on Linux. pywebview needs the main thread
of its process for its event loop, as Qt does, so the client starts this as a separate process
(see run_webbased() in ui/package_ops/package_chip.py). No Qt is imported here.
"""
import argparse
import sys
from pathlib import Path

from shellarc_client.ui.web_ops.web_server import LocalFolderServer

BACKGROUND = "#1b1d22"      # shown until the page is drawn


def main() -> int:
    """Parse CLI arguments and display the specified HTML file in a pywebview window.

    Returns:
        Process exit code: ``0`` on normal exit, or ``2`` if the target HTML
        file does not exist.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument("html", type=Path)
    parser.add_argument("--title", default="ShellArc 2027 - Web")
    args = parser.parse_args()

    html = args.html.resolve()
    if not html.is_file():
        print(f"File not found: {html}", file=sys.stderr)
        return 2

    import webview

    server = LocalFolderServer(html.parent)
    try:
        webview.create_window(
            args.title, url=server.url_of(html.name),
            width=1100, height=720, background_color=BACKGROUND,
        )
        webview.start()
    finally:
        server.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
