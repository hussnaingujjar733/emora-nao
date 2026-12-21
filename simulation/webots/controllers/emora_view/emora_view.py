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


def project_joint(point, camera_position, orientation, horizontal_fov, aspect):
    relative = [value - origin for value, origin in zip(point, camera_position)]
    forward, left, up = (sum(relative[index] * orientation[index * 3 + axis] for index in range(3))
                         for axis in range(3))
    if not forward > 0.05:
        return None
    scale = 2 * forward * math.tan(horizontal_fov / 2)
    x, y = 0.5 - left / scale, 0.5 - up * aspect / scale
    if 0 <= x <= 1 and 0 <= y <= 1:
        return [round(x, 4), round(y, 4)]
    return None


def endpoint(joint):
    if joint is None:
        return None
    field = joint.getField("endPoint") or joint.getBaseNodeField("endPoint")
    return field.getSFNode() if field is not None else None


def joint_nodes(nao):
    if nao is None:
        return {}
    names = ["HeadYaw"]
    names.extend(side + joint for side in ("L", "R")
                 for joint in ("ShoulderPitch", "ElbowRoll", "HipPitch", "KneePitch", "AnklePitch"))
    joints = {name: endpoint(nao.getFromProtoDef(name)) for name in names}
    for side in ("L", "R"):
        wrist_proto = joints[side + "ElbowRoll"]
        if wrist_proto is not None:
            name = side + "WristYaw"
            joints[name] = endpoint(wrist_proto.getFromProtoDef(name))
    return {name: node for name, node in joints.items() if node is not None}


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
    nodes = joint_nodes(robot.getFromDef("STUDIO_NAO"))
    horizontal_fov = camera.getFov()
    aspect = camera.getWidth() / camera.getHeight()
    directory = Path(directory)
    settings = directory / "camera.json"
    pending = directory / "pending.jpg"
    latest = directory / "latest.jpg"
    pending_joints = directory / "pending-joints.json"
    latest_joints = directory / "latest-joints.json"
    applied = None
    (directory / "camera.ready").touch()

    while robot.step(interval) != -1:
        # The camera image was generated during this step, before applying any new orbit request.
        if camera.saveImage(str(pending), 68) == 0:
            try:
                camera_position = observer.getPosition()
                orientation = observer.getOrientation()
                points = {}
                for name, node in nodes.items():
                    point = project_joint(node.getPosition(), camera_position, orientation, horizontal_fov, aspect)
                    if point is not None:
                        points[name] = point
                frame_id = str(pending.stat().st_mtime_ns)
                try:
                    pending_joints.write_text(json.dumps({"frame_id": frame_id, "points": points}), encoding="ascii")
                    pending_joints.replace(latest_joints)
                except OSError:
                    # An optional overlay write must not interrupt the camera itself.
                    pass
                pending.replace(latest)
            except OSError as error:
                print(f"Webots viewport unavailable: {error}", flush=True)
                return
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


if __name__ == "__main__":
    main()
