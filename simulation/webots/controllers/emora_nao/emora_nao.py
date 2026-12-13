"""Webots-only controller. Server messages select fixed clips by ID."""
import json
import math
import os
import time
from urllib.error import URLError
from urllib.request import Request, urlopen

from controller import Robot

CLIPS = {
    "NEUTRAL_01": (640, {}),
    "JOY_01": (1440, {"LShoulderPitch": -0.6, "RShoulderPitch": -0.6, "HeadPitch": -0.12}),
    "CONCERN_01": (1280, {"LShoulderPitch": -0.24, "RShoulderPitch": -0.24, "HeadPitch": 0.16}),
    "SURPRISE_01": (960, {"LShoulderPitch": -0.30, "RShoulderPitch": -0.30, "HeadPitch": -0.26}),
    "EXCITEMENT_01": (1600, {"LShoulderPitch": -0.72, "RShoulderPitch": -0.40, "HeadPitch": -0.08}),
}
REST = {"LShoulderPitch": 1.36, "RShoulderPitch": 1.36, "HeadPitch": 0.0}


def request(base, token, route, payload=None):
    data = json.dumps(payload).encode() if payload is not None else b""
    headers = {"Content-Type": "application/json", "X-Emora-Simulator-Token": token}
    with urlopen(Request(base + route, data=data, headers=headers), timeout=0.75) as response:
        body = response.read()
        return json.loads(body) if body else None


def run_clip(robot, step, motors, sensors, gesture):
    duration, offsets = CLIPS[gesture]
    started = robot.getTime()
    initial_pose = {name: sensor.getValue() for name, sensor in sensors.items()}
    excursion = {name: 0.0 for name in offsets}
    while robot.step(step) != -1:
        elapsed = (robot.getTime() - started) * 1000
        phase = min(1.0, elapsed / duration)
        envelope = math.sin(math.pi * phase) ** 2 if phase < 1 else 0
        for name, motor in motors.items():
            motor.setPosition(REST[name] + offsets.get(name, 0) * envelope)
        for name in excursion:
            excursion[name] = max(excursion[name], abs(sensors[name].getValue() - initial_pose[name]))
        if phase < 1:
            continue
        moved = all(excursion[name] >= abs(offset) * 0.35 for name, offset in offsets.items())
        settled = all(abs(sensor.getValue() - REST[name]) < 0.10 for name, sensor in sensors.items())
        if moved and settled or elapsed >= duration + 800:
            return ("completed" if moved and settled else "error"), round(elapsed)
    return "error", 0


def main():
    token = os.environ.get("EMORA_SIMULATOR_TOKEN")
    if not token:
        raise SystemExit("Set EMORA_SIMULATOR_TOKEN for the backend and Webots.")
    base = os.environ.get("EMORA_SIMULATOR_API", "http://127.0.0.1:8765") + "/api/simulator/controller"
    robot = Robot()
    step = int(robot.getBasicTimeStep())
    motors = {name: robot.getDevice(name) for name in REST}
    sensors = {name: motor.getPositionSensor() for name, motor in motors.items()}
    for name, motor in motors.items():
        motor.setPosition(REST[name])
        sensors[name].enable(step)
    next_poll = 0.0
    while robot.step(step) != -1:
        if time.monotonic() < next_poll:
            continue
        next_poll = time.monotonic() + 0.3
        try:
            job = request(base, token, "/next")
            if job is None:
                continue
            route = "/jobs/" + job["id"]
            if job["gesture_id"] not in CLIPS:
                request(base, token, route, {"state": "error"})
                continue
            request(base, token, route, {"state": "started"})
            state, duration = run_clip(robot, step, motors, sensors, job["gesture_id"])
            request(base, token, route, {"state": state, "simulated_ms": duration})
        except (URLError, TimeoutError) as error:
            print(f"Simulator connection unavailable: {error}", flush=True)
            next_poll = time.monotonic() + 2


if __name__ == "__main__":
    main()
