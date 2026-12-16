"""Publish images from the movable studio camera in the simulated world."""
import json
import math
import os
from pathlib import Path


def orbit_pose(yaw, pitch, zoom):
    azimuth = math.radians(yaw)
    elevation = math.radians(pitch)
    distance = 1.68 / zoom
    target_height = 0.30 + max(0, zoom - 1) * 0.18
    horizontal = distance * math.cos(elevation)
    position = [
        horizontal * math.cos(azimuth),
        horizontal * math.sin(azimuth),
        target_height + distance * math.sin(elevation),
    ]

    # The Webots Camera looks along its local +X axis.
    half_heading = (azimuth - math.pi) / 2
    half_tilt = elevation / 2
    vector = [
        -math.sin(half_heading) * math.sin(half_tilt),
        math.cos(half_heading) * math.sin(half_tilt),
        math.sin(half_heading) * math.cos(half_tilt),
    ]
    norm = math.hypot(*vector)
    scalar = math.cos(half_heading) * math.cos(half_tilt)
    if norm < 1e-8:
        return position, [0, 0, 1, 0]
    return position, [*(part / norm for part in vector), 2 * math.atan2(norm, scalar)]


def main():
    directory = os.getenv("EMORA_SIMULATOR_VIEW_DIR")
    if not directory:
        return
    from controller import Supervisor

    robot = Supervisor()
    observer = robot.getSelf()
    translation = observer.getField("translation")
    rotation = observer.getField("rotation")
    initial_position = translation.getSFVec3f()
    initial_rotation = rotation.getSFRotation()
    interval = int(robot.getBasicTimeStep()) * 8
    camera = robot.getDevice("StudioView")
    camera.enable(interval)
    directory = Path(directory)
    settings = directory / "camera.json"
    pending = directory / "pending.jpg"
    latest = directory / "latest.jpg"
    applied = None
    (directory / "camera.ready").touch()

    while robot.step(interval) != -1:
        try:
            requested = settings.read_bytes()
        except FileNotFoundError:
            requested = None
        if requested != applied:
            view = json.loads(requested)["view"] if requested else None
            position, orientation = orbit_pose(**view) if view else (initial_position, initial_rotation)
            translation.setSFVec3f(position)
            rotation.setSFRotation(orientation)
            applied = requested
        if camera.saveImage(str(pending), 68) == 0:
            try:
                pending.replace(latest)
            except OSError as error:
                print(f"Webots viewport unavailable: {error}", flush=True)
                return


if __name__ == "__main__":
    main()
