"""Exercise the real Qt event loop and SIGTERM handler in a separate process."""

import signal
import sys
from unittest.mock import patch

from support import ROOT

import gui
from common import Profile


class AutoLaunch(gui.Window):
    def finished(self):
        was_launching = self.worker.start_session
        super().finished()
        if not was_launching:
            self.start.click()

    def update_phase(self, phase):
        super().update_phase(phase)
        if phase == "running":
            assert not self.isVisible()
            print("hidden", flush=True)
            signal.raise_signal(signal.SIGTERM)


def wait_for_stop(profile, stop, report, **kwargs):
    report("running")
    if stop.wait(6):
        print("stopped", flush=True)


if __name__ == "__main__":
    assert (ROOT / "launcher/gui.py").is_file()
    with (
        patch.object(gui, "Window", AutoLaunch),
        patch.object(gui, "checks", return_value=[]),
        patch.object(gui, "launch", wait_for_stop),
    ):
        sys.exit(gui.run(Profile()))
