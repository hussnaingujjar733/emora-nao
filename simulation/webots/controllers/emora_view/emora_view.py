"""Publish frames from a fixed camera in the simulated world."""
import os
from pathlib import Path

from controller import Robot


def main():
    directory = os.getenv("EMORA_SIMULATOR_VIEW_DIR")
    if not directory:
        return
    robot = Robot()
    interval = int(robot.getBasicTimeStep()) * 8
    camera = robot.getDevice("StudioView")
    camera.enable(interval)
    pending = Path(directory) / "pending.jpg"
    latest = Path(directory) / "latest.jpg"
    while robot.step(interval) != -1:
        if camera.saveImage(str(pending), 68) == 0:
            try:
                pending.replace(latest)
            except OSError as error:
                print(f"Webots viewport unavailable: {error}", flush=True)
                return


if __name__ == "__main__":
    main()
