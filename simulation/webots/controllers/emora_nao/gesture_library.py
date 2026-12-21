"""Fixed Webots motion clips for the simulated NAO V5."""
import math
from dataclasses import dataclass

Offsets = dict[str, float]


@dataclass(frozen=True)
class Clip:
    duration_ms: int
    frames: tuple[tuple[float, Offsets], ...]
    baseline: bool = False

    def sample(self, phase: float) -> Offsets:
        if not 0 < phase < 1:
            return {}
        if self.baseline:
            envelope = math.sin(math.pi * phase) ** 2
            return {name: angle * envelope for name, angle in self.frames[1][1].items()}
        for (start, before), (end, after) in zip(self.frames, self.frames[1:]):
            if phase <= end:
                progress = (phase - start) / (end - start)
                blend = progress * progress * (3 - 2 * progress)
                return {name: before.get(name, 0) * (1 - blend) + after.get(name, 0) * blend
                        for name in before.keys() | after.keys()}
        return {}

    def excursions(self) -> Offsets:
        peaks: Offsets = {}
        for _, offsets in self.frames:
            for name, value in offsets.items():
                peaks[name] = max(peaks.get(name, 0), abs(value))
        return peaks


def baseline_clip(duration_ms: int, offsets: Offsets) -> Clip:
    return Clip(duration_ms, ((0, {}), (0.5, offsets), (1, {})), baseline=True)


def motion_clip(duration_ms: int, *poses: tuple[float, Offsets]) -> Clip:
    return Clip(duration_ms, ((0, {}), *poses, (1, {})))


BASELINE_REST = {"LShoulderPitch": 1.36, "RShoulderPitch": 1.36, "HeadPitch": 0.0}
EXPRESSIVE_REST = {**BASELINE_REST, "LShoulderRoll": 0.12, "RShoulderRoll": -0.12, "HeadYaw": 0.0}

BASELINE_CLIPS = {
    "NEUTRAL_01": baseline_clip(640, {}),
    "JOY_01": baseline_clip(1440, {"LShoulderPitch": -0.6, "RShoulderPitch": -0.6, "HeadPitch": -0.12}),
    "CONCERN_01": baseline_clip(1280, {"LShoulderPitch": -0.24, "RShoulderPitch": -0.24, "HeadPitch": 0.16}),
    "SURPRISE_01": baseline_clip(960, {"LShoulderPitch": -0.30, "RShoulderPitch": -0.30, "HeadPitch": -0.26}),
    "EXCITEMENT_01": baseline_clip(1600, {"LShoulderPitch": -0.72, "RShoulderPitch": -0.40, "HeadPitch": -0.08}),
}

EXPRESSIVE_CLIPS = {
    "NEUTRAL_01": motion_clip(640),
    "JOY_01": motion_clip(
        1792,
        (0.28, {"LShoulderPitch": -1.02, "RShoulderPitch": -1.02, "LShoulderRoll": 0.24,
                "RShoulderRoll": -0.24, "HeadPitch": -0.14}),
        (0.49, {"LShoulderPitch": -0.78, "RShoulderPitch": -0.78, "LShoulderRoll": 0.22,
                "RShoulderRoll": -0.22, "HeadPitch": 0.03}),
        (0.68, {"LShoulderPitch": -1.04, "RShoulderPitch": -1.04, "LShoulderRoll": 0.24,
                "RShoulderRoll": -0.24, "HeadPitch": -0.10}),
    ),
    "CONCERN_01": motion_clip(
        1760,
        (0.38, {"LShoulderPitch": -0.16, "RShoulderPitch": -0.54, "HeadPitch": 0.21, "HeadYaw": -0.13}),
        (0.68, {"LShoulderPitch": -0.16, "RShoulderPitch": -0.54, "HeadPitch": 0.21, "HeadYaw": -0.13}),
    ),
    "SURPRISE_01": motion_clip(
        1216,
        (0.22, {"LShoulderPitch": -0.84, "RShoulderPitch": -0.84, "LShoulderRoll": 0.32,
                "RShoulderRoll": -0.32, "HeadPitch": -0.26}),
        (0.44, {"LShoulderPitch": -0.84, "RShoulderPitch": -0.84, "LShoulderRoll": 0.32,
                "RShoulderRoll": -0.32, "HeadPitch": -0.26}),
        (0.74, {"LShoulderPitch": -0.24, "RShoulderPitch": -0.24, "HeadPitch": -0.07}),
    ),
    "EXCITEMENT_01": motion_clip(
        2176,
        (0.24, {"LShoulderPitch": -1.13, "RShoulderPitch": -0.43, "HeadYaw": 0.15, "HeadPitch": -0.12}),
        (0.46, {"LShoulderPitch": -0.45, "RShoulderPitch": -1.13, "HeadYaw": -0.15, "HeadPitch": -0.09}),
        (0.70, {"LShoulderPitch": -1.12, "RShoulderPitch": -0.52, "HeadYaw": 0.13, "HeadPitch": -0.14}),
    ),
    "SADNESS_01": motion_clip(
        1952,
        (0.40, {"LShoulderPitch": 0.13, "RShoulderPitch": 0.13, "HeadPitch": 0.30, "HeadYaw": 0.11}),
        (0.70, {"LShoulderPitch": 0.13, "RShoulderPitch": 0.13, "HeadPitch": 0.30, "HeadYaw": 0.11}),
    ),
}

MOTION_PROFILES = {
    "baseline-v1": (BASELINE_REST, BASELINE_CLIPS),
    "expressive-v2": (EXPRESSIVE_REST, EXPRESSIVE_CLIPS),
}

# Fixed operator actions use a separate registry from the expression clips.
OPERATOR_REST = {
    **EXPRESSIVE_REST,
    **{side + joint: 0.0 for side in ("L", "R") for joint in ("HipPitch", "KneePitch", "AnklePitch")},
}

OPERATOR_CLIPS = {
    "LOOK_LEFT": motion_clip(1440, (0.32, {"HeadYaw": 0.38}), (0.65, {"HeadYaw": 0.38})),
    "LOOK_RIGHT": motion_clip(1440, (0.32, {"HeadYaw": -0.38}), (0.65, {"HeadYaw": -0.38})),
    "RAISE_LEFT_HAND": motion_clip(1728, (0.36, {"LShoulderPitch": -0.85, "LShoulderRoll": 0.10}),
                                   (0.68, {"LShoulderPitch": -0.85, "LShoulderRoll": 0.10})),
    "RAISE_RIGHT_HAND": motion_clip(1728, (0.36, {"RShoulderPitch": -0.85, "RShoulderRoll": -0.10}),
                                    (0.68, {"RShoulderPitch": -0.85, "RShoulderRoll": -0.10})),
}

for side, name in (("L", "BEND_LEFT_KNEE"), ("R", "BEND_RIGHT_KNEE")):
    # A shallow knee bend keeps the foot angle level through hip and ankle flexion.
    pose = {side + "HipPitch": -0.065, side + "KneePitch": 0.13, side + "AnklePitch": -0.065}
    OPERATOR_CLIPS[name] = motion_clip(1920, (0.38, pose), (0.64, pose))


LEG_AXES = {
    "LegHipPitch": (-0.19, 0.0),
    "LegKneePitch": (0.0, 0.32),
    "LegAnklePitch": (-0.19, 0.0),
}
LEG_MOTORS = {
    axis: ("L" + axis.removeprefix("Leg"), "R" + axis.removeprefix("Leg"))
    for axis in LEG_AXES
}


EDITABLE_AXES = {
    "HeadYaw": (-0.55, 0.55),
    "HeadPitch": (-0.24, 0.24),
    "LShoulderPitch": (-0.55, 0.15),
    "RShoulderPitch": (-0.55, 0.15),
    "LShoulderRoll": (-0.12, 0.18),
    "RShoulderRoll": (-0.18, 0.12),
    "LElbowYaw": (-0.55, 0.55),
    "RElbowYaw": (-0.55, 0.55),
    "LElbowRoll": (-0.70, 0.0),
    "RElbowRoll": (0.0, 0.70),
    "LWristYaw": (-0.65, 0.65),
    "RWristYaw": (-0.65, 0.65),
    "LHandGrip": (0.0, 0.45),
    "RHandGrip": (0.0, 0.45),
    **LEG_AXES,
}


HAND_GRIPS = {
    side + "HandGrip": tuple(f"{side}Phalanx{number}" for number in range(1, 9))
    for side in ("L", "R")
}
POSE_REST = {
    **EXPRESSIVE_REST,
    **{side + joint: 0.0 for side in ("L", "R") for joint in ("ElbowYaw", "ElbowRoll", "WristYaw")},
    **{joint: 0.0 for fingers in HAND_GRIPS.values() for joint in fingers},
    **{joint: 0.0 for pair in LEG_MOTORS.values() for joint in pair},
}


def manual_clip(duration, frames):
    if not 1 <= len(frames) <= 4 or not max(1400, 500 * (len(frames) + 1)) <= duration <= 5000:
        raise ValueError("Invalid pose duration or keyframe count.")
    poses = []
    for index, frame in enumerate(frames, 1):
        offsets = {}
        for name, angle in frame.items():
            bounds = EDITABLE_AXES.get(name)
            if bounds is None or not math.isfinite(angle) or not bounds[0] <= angle <= bounds[1]:
                raise ValueError("Unsupported joint or angle.")
            joints = LEG_MOTORS[name] if name in LEG_MOTORS else HAND_GRIPS.get(name, (name,))
            for joint in joints:
                offsets[joint] = angle
        hip, knee, ankle = (frame.get(axis, 0.0) for axis in LEG_AXES)
        if abs(hip + knee + ankle) > 0.008 or abs(hip - ankle) > 0.061:
            raise ValueError("Linked leg targets would tilt the feet.")
        poses.append((index / (len(frames) + 1), offsets))
    return motion_clip(duration, *poses)
