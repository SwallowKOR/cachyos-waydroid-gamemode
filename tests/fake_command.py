#!/usr/bin/env python3
"""Stand-ins for Linux programs. No real Waydroid, systemd, or hardware access."""

import json
import os
import signal
import sys
import time
from pathlib import Path

command = Path(sys.argv[0]).name
args = sys.argv[1:]
env = os.environ
with Path(env["CALLS"]).open("a") as out:
    print(
        json.dumps([command, *args, env.get("WAYLAND_DISPLAY"), env.get("DISPLAY"), env.get("WLR_BACKENDS")]),
        file=out,
    )

ready = Path(env["CALLS"]).with_suffix(".ready")
if command == "waydroid":
    if args == ["status"]:
        print(env.get("STATUS", "Session:\tSTOPPED\nVendor type:\tMAINLINE"))
    elif args == ["prop", "get", "sys.boot_completed"]:
        print(env.get("BOOT", "1") if ready.exists() else "0")
    elif args == ["show-full-ui"] or args[:2] == ["app", "launch"]:
        if env.get("EARLY"):
            sys.exit(int(env["EARLY"]))
        ready.touch()
        if env.get("REAL_CAGE"):
            import subprocess

            subprocess.run(["wlr-randr"], check=True)
            time.sleep(1.4)
        else:
            signal.pause()
    else:
        sys.exit(12)
elif command == "xdpyinfo":
    print("  dimensions:    1280x800 pixels (325x203 millimeters)")
elif command == "cage":
    if env.get("FAIL_BACKEND") == env["WLR_BACKENDS"]:
        sys.exit(1)
    if env.get("HANG") != "1":
        print(env.get("NESTED", "wayland-42"), flush=True)
    signal.pause()
elif command == "wlr-randr":
    if args == ["--json"]:
        if "NO_JSON" in env:
            sys.exit(2)
        print('[{"name":"off","enabled":false}, {"name":"WL-9","enabled":true}]')
    elif not args:
        print('X11-7 "external"\n  Enabled: yes')
    elif env.get("RESIZE_FAIL"):
        sys.exit(3)
elif command == "pacman":
    if "-T" in args and args[-1] in env.get("MISSING_PACKAGES", "").split():
        sys.exit(127)
elif command not in ("systemctl", "sudo", "steamos-add-to-steam"):
    sys.exit(90)
