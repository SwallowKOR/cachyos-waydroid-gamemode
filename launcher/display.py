"""Run as Cage's primary client. Report its private socket and stay until it closes."""

import os
import socket
from pathlib import Path

if __name__ == "__main__":
    name = os.environ["WAYLAND_DISPLAY"]
    with socket.socket(socket.AF_UNIX) as client:
        client.connect(str(Path(os.environ["XDG_RUNTIME_DIR"]) / name))
        print(name, flush=True)
        # Cage waits for its primary client on shutdown. A Wayland disconnect
        # (e.g. closing the host window) must release that wait too.
        while client.recv(4096):
            pass
