"""The server without a window, to work on the page in a normal browser.

``python -m photo_darkroom_manager.server`` prints the address holding the
key and serves until Ctrl+C.
"""

from __future__ import annotations

from photo_darkroom_manager.core import configure_logging, open_core
from photo_darkroom_manager.server import start_server


def main() -> None:
    configure_logging(console_level="WARNING")
    server = start_server(open_core())
    print(f"Open {server.opening_address}\nStop with Ctrl+C.", flush=True)
    try:
        server.wait_until_stopped()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()


if __name__ == "__main__":
    main()
