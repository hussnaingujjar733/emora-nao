"""Webots-only controller. Server messages select fixed clips by ID."""
import json
import os
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from controller import Robot

from gesture_library import MOTION_PROFILES


def request(base, token, profile, route, payload=None):
    data = json.dumps(payload).encode() if payload is not None else b""
    headers = {"Content-Type": "application/json", "X-Emora-Simulator-Token": token,
               "X-Emora-Motion-Profile": profile}
    with urlopen(Request(base + route, data=data, headers=headers), timeout=0.75) as response:
        body = response.read()
        return json.loads(body) if body else None


def run_clip(robot, step, motors, sensors, rest, clip):
    duration = clip.duration_ms
    peaks = clip.excursions()
    started = robot.getTime()
    initial_pose = {name: sensor.getValue() for name, sensor in sensors.items()}
    excursion = dict.fromkeys(peaks, 0.0)
    while robot.step(step) != -1:
        elapsed = (robot.getTime() - started) * 1000
        phase = min(1.0, elapsed / duration)
        offsets = clip.sample(phase)
        for name, motor in motors.items():
            motor.setPosition(rest[name] + offsets.get(name, 0))
        for name in excursion:
            excursion[name] = max(excursion[name], abs(sensors[name].getValue() - initial_pose[name]))
        if phase < 1:
            continue
        moved = all(excursion[name] >= peak * 0.35 for name, peak in peaks.items())
        settled = all(abs(sensor.getValue() - rest[name]) < 0.10 for name, sensor in sensors.items())
        if moved and settled or elapsed >= duration + 800:
            return ("completed" if moved and settled else "error"), round(elapsed)
    return "error", 0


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
    motors = {name: robot.getDevice(name) for name in rest}
    sensors = {name: motor.getPositionSensor() for name, motor in motors.items()}
    for name, motor in motors.items():
        motor.setPosition(rest[name])
        sensors[name].enable(step)
    next_poll = 0.0
    while robot.step(step) != -1:
        if time.monotonic() < next_poll:
            continue
        next_poll = time.monotonic() + 0.3
        try:
            job = request(base, token, profile, "/next")
            if job is None:
                continue
            route = "/jobs/" + job["id"]
            if job["gesture_id"] not in clips:
                request(base, token, profile, route, {"state": "error"})
                continue
            request(base, token, profile, route, {"state": "started"})
            state, duration = run_clip(robot, step, motors, sensors, rest, clips[job["gesture_id"]])
            request(base, token, profile, route, {"state": state, "simulated_ms": duration})
        except (URLError, TimeoutError) as error:
            print(f"Simulator connection unavailable: {error}", flush=True)
            next_poll = time.monotonic() + 2


if __name__ == "__main__":
    main()
