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
BALANCE_SENSORS = ("StudioTorso", "LFsr", "RFsr")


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


def balance_reading(devices):
    if len(devices) != len(BALANCE_SENSORS):
        return None
    imu, left, right = (devices[name] for name in BALANCE_SENSORS)
    angles = imu.getRollPitchYaw()
    roll, pitch = (finite_reading(value) for value in angles[:2])
    left_force, right_force = (finite_reading(abs(foot.getValues()[2])) for foot in (left, right))
    stable = (
        roll is not None and pitch is not None and math.hypot(roll, pitch) <= 0.18
        and left_force is not None and right_force is not None and min(left_force, right_force) >= 2.0
    )
    return {"roll": roll, "pitch": pitch, "left_force": left_force, "right_force": right_force,
            "stable": stable}


def at_rest(sensors, rest, tolerance=0.10):
    return all(abs(sensors[name].getValue() - angle) < tolerance for name, angle in rest.items())


def restore_rest(robot, step, motors, sensors, rest, started, outcome, balance_check=None):
    transition_start = robot.getTime()
    initial = {}
    if balance_check:
        for name, angle in rest.items():
            measured = sensors[name].getValue()
            initial[name] = measured if math.isfinite(measured) else angle
    else:
        for name, angle in rest.items():
            motors[name].setPosition(angle)
    deadline = transition_start + 1.8
    while robot.step(step) != -1:
        now = robot.getTime()
        elapsed = round((now - started) * 1000)
        if balance_check:
            progress = min(1.0, (now - transition_start) / 0.60)
            blend = progress * progress * (3 - 2 * progress)
            for name, angle in rest.items():
                motors[name].setPosition(initial[name] * (1 - blend) + angle * blend)
            settled = progress == 1 and at_rest(sensors, rest, 0.045) and balance_check()
        else:
            settled = at_rest(sensors, rest)
        if settled:
            return outcome, elapsed
        if now >= deadline:
            return "error", elapsed
    return "error", 0


def run_clip(robot, step, motors, sensors, rest, clip, can_continue, balance_check=None):
    duration = clip.duration_ms
    peaks = clip.excursions()
    started = robot.getTime()
    initial_pose = {name: sensors[name].getValue() for name in peaks}
    excursion = dict.fromkeys(peaks, 0.0)
    next_poll = 0.0
    unstable_since = None
    while robot.step(step) != -1:
        simulated = robot.getTime()
        if balance_check:
            if balance_check():
                unstable_since = None
            elif unstable_since is None:
                unstable_since = simulated
            elif simulated - unstable_since >= 0.16:
                print("Leg preview lost balance. Returning to rest.", flush=True)
                return restore_rest(robot, step, motors, sensors, rest, started, "error", balance_check)
        now = time.monotonic()
        if now >= next_poll:
            next_poll = now + POLL_SECONDS
            try:
                if not can_continue():
                    return restore_rest(robot, step, motors, sensors, rest, started, "cancelled", balance_check)
            except (URLError, TimeoutError):
                return restore_rest(robot, step, motors, sensors, rest, started, "error", balance_check)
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
        settled = (at_rest(sensors, rest, 0.045 if balance_check else 0.10)
                   and (not balance_check or balance_check()))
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
    balance_devices = {}
    for index in range(robot.getNumberOfDevices()):
        device = robot.getDeviceByIndex(index)
        if device.getName() in BALANCE_SENSORS:
            balance_devices[device.getName()] = device
            device.enable(step)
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


    def snapshot():
        current = joint_snapshot(motors, sensors)
        balance = balance_reading(balance_devices)
        if balance is not None:
            current["balance"] = balance
        return current

    def standing():
        balance = balance_reading(balance_devices)
        return bool(balance and balance["stable"])

    next_poll = 0.0
    while robot.step(step) != -1:
        if time.monotonic() < next_poll:
            continue
        next_poll = time.monotonic() + POLL_SECONDS
        try:
            job = send("/next", snapshot())
            if job is None:
                continue
            route = "/jobs/" + job["id"]
            gesture_id = job["gesture_id"]
            clip = clips.get(gesture_id)
            active_rest = rest
            balance_check = None
            if clip is None and profile == "expressive-v2" and gesture_id in OPERATOR_CLIPS:
                clip = OPERATOR_CLIPS[gesture_id]
                active_rest = {name: OPERATOR_REST[name] for name in clip.excursions()}
            if gesture_id == "CUSTOM_POSE" and profile == "expressive-v2":
                try:
                    pose = job["pose"]
                    clip = manual_clip(pose["duration_ms"], pose["frames"])
                    active_rest = {name: POSE_REST[name] for name in clip.excursions()}
                    if any(name.startswith("Leg") for frame in pose["frames"] for name in frame):
                        balance_check = standing
                except (KeyError, TypeError, ValueError):
                    clip = None
            if clip is None or any(name not in sensors for name in active_rest):
                send(route, {"state": "error"})
                continue
            if gesture_id == "CUSTOM_POSE" and not within_device_limits(motors, active_rest, clip):
                send(route, {"state": "error"})
                continue

            if balance_check and not balance_check():
                send(route, {"state": "error", "snapshot": snapshot()})
                continue

            def can_continue():
                return send(route + "/heartbeat", snapshot())["continue"]

            send(route, {"state": "started"})
            state, duration = run_clip(robot, step, motors, sensors, active_rest, clip, can_continue, balance_check)
            send(route, {"state": state, "simulated_ms": duration,
                         "snapshot": snapshot()})
        except (URLError, TimeoutError) as error:
            print(f"Simulator connection unavailable: {error}", flush=True)
            next_poll = time.monotonic() + 2


if __name__ == "__main__":
    main()
