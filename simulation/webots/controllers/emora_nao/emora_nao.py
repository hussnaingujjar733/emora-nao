"""Webots-only controller. Server messages select fixed clips by ID."""
import json
import math
import os
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from controller import Motor, Robot

from gesture_library import MOTION_PROFILES, OPERATOR_CLIPS, OPERATOR_REST, POSE_REST, manual_clip

POLL_SECONDS = 0.10


def request(base, token, profile, route, payload=None):
    data = json.dumps(payload).encode() if payload is not None else b""
    headers = {"Content-Type": "application/json", "X-Emora-Simulator-Token": token,
               "X-Emora-Motion-Profile": profile}
    with urlopen(Request(base + route, data=data, headers=headers), timeout=0.75) as response:
        body = response.read()
        return json.loads(body) if body else None


def finite_reading(value):
    return round(value, 4) if math.isfinite(value) else None


def joint_snapshot(motors, sensors):
    return {"joints": [
        {"name": name, "position": finite_reading(sensors[name].getValue()) if name in sensors else None,
         "target": finite_reading(motor.getTargetPosition()), "minimum": motor.getMinPosition(),
         "maximum": motor.getMaxPosition()}
        for name, motor in sorted(motors.items())
    ]}


def at_rest(sensors, rest):
    return all(abs(sensors[name].getValue() - angle) < 0.10 for name, angle in rest.items())


def restore_rest(robot, step, motors, sensors, rest, started, outcome):
    for name, angle in rest.items():
        motors[name].setPosition(angle)
    deadline = robot.getTime() + 1.2
    while robot.step(step) != -1:
        elapsed = round((robot.getTime() - started) * 1000)
        if at_rest(sensors, rest):
            return outcome, elapsed
        if robot.getTime() >= deadline:
            return "error", elapsed
    return "error", 0


def run_clip(robot, step, motors, sensors, rest, clip, can_continue):
    duration = clip.duration_ms
    peaks = clip.excursions()
    started = robot.getTime()
    initial_pose = {name: sensors[name].getValue() for name in peaks}
    excursion = dict.fromkeys(peaks, 0.0)
    next_poll = 0.0
    while robot.step(step) != -1:
        now = time.monotonic()
        if now >= next_poll:
            next_poll = now + POLL_SECONDS
            try:
                if not can_continue():
                    return restore_rest(robot, step, motors, sensors, rest, started, "cancelled")
            except (URLError, TimeoutError):
                return restore_rest(robot, step, motors, sensors, rest, started, "error")
        elapsed = (robot.getTime() - started) * 1000
        phase = min(1.0, elapsed / duration)
        offsets = clip.sample(phase)
        for name, angle in rest.items():
            motors[name].setPosition(angle + offsets.get(name, 0))
        for name in excursion:
            excursion[name] = max(excursion[name], abs(sensors[name].getValue() - initial_pose[name]))
        if phase < 1:
            continue
        moved = all(excursion[name] >= peak * 0.35 for name, peak in peaks.items())
        settled = at_rest(sensors, rest)
        if moved and settled or elapsed >= duration + 800:
            return ("completed" if moved and settled else "error"), round(elapsed)
    return "error", 0


def within_device_limits(motors, rest, clip):
    for name, angle in rest.items():
        minimum = motors[name].getMinPosition()
        maximum = motors[name].getMaxPosition()
        if minimum == maximum == 0:
            continue  # Webots uses two zero limits for an unlimited motor.
        for _, offsets in clip.frames:
            if not minimum - 1e-6 <= angle + offsets.get(name, 0) <= maximum + 1e-6:
                return False
    return True


def main():
    token = os.environ.get("EMORA_SIMULATOR_TOKEN")
    if not token:
        raise SystemExit("Set EMORA_SIMULATOR_TOKEN for the backend and Webots.")
    base = os.environ.get("EMORA_SIMULATOR_API", "http://127.0.0.1:8765") + "/api/simulator/controller"
    profile = os.environ.get("EMORA_WEBOTS_MOTION_PROFILE", "expressive-v2")
    if profile not in MOTION_PROFILES:
        raise SystemExit("Select baseline-v1 or expressive-v2 for EMORA_WEBOTS_MOTION_PROFILE.")
    rest, clips = MOTION_PROFILES[profile]
    robot = Robot()
    step = int(robot.getBasicTimeStep())
    motors = {}
    sensors = {}
    for index in range(robot.getNumberOfDevices()):
        device = robot.getDeviceByIndex(index)
        if isinstance(device, Motor) and device.getType() == Motor.ROTATIONAL:
            name = device.getName()
            motors[name] = device
            sensor = device.getPositionSensor()
            if sensor is not None:
                sensors[name] = sensor
                sensor.enable(step)
    for name, angle in rest.items():
        motors[name].setPosition(angle)

    def send(route, payload):
        return request(base, token, profile, route, payload)

    next_poll = 0.0
    while robot.step(step) != -1:
        if time.monotonic() < next_poll:
            continue
        next_poll = time.monotonic() + POLL_SECONDS
        try:
            job = send("/next", joint_snapshot(motors, sensors))
            if job is None:
                continue
            route = "/jobs/" + job["id"]
            gesture_id = job["gesture_id"]
            clip = clips.get(gesture_id)
            active_rest = rest
            if clip is None and profile == "expressive-v2" and gesture_id in OPERATOR_CLIPS:
                clip = OPERATOR_CLIPS[gesture_id]
                active_rest = {name: OPERATOR_REST[name] for name in clip.excursions()}
            if gesture_id == "CUSTOM_POSE" and profile == "expressive-v2":
                try:
                    pose = job["pose"]
                    clip = manual_clip(pose["duration_ms"], pose["frames"])
                    active_rest = {name: POSE_REST[name] for name in clip.excursions()}
                except (KeyError, TypeError, ValueError):
                    clip = None
            if clip is None or any(name not in sensors for name in active_rest):
                send(route, {"state": "error"})
                continue
            if gesture_id == "CUSTOM_POSE" and not within_device_limits(motors, active_rest, clip):
                send(route, {"state": "error"})
                continue

            def can_continue():
                return send(route + "/heartbeat", joint_snapshot(motors, sensors))["continue"]

            send(route, {"state": "started"})
            state, duration = run_clip(robot, step, motors, sensors, active_rest, clip, can_continue)
            send(route, {"state": state, "simulated_ms": duration,
                         "snapshot": joint_snapshot(motors, sensors)})
        except (URLError, TimeoutError) as error:
            print(f"Simulator connection unavailable: {error}", flush=True)
            next_poll = time.monotonic() + 2


if __name__ == "__main__":
    main()
