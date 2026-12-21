import pytest

from backend.gestures import validate_gesture
from backend.simulator import EDITABLE_AXES, GESTURES_BY_PROFILE, OPERATOR_ACTIONS
from simulation.webots.controllers.emora_nao.gesture_library import (
    EDITABLE_AXES as CONTROLLER_AXES, HAND_GRIPS, MOTION_PROFILES, OPERATOR_CLIPS,
    OPERATOR_REST, POSE_REST, manual_clip,
)


def test_motion_profiles_match_browser_approved_ids_and_return_to_rest():
    for profile, (rest, clips) in MOTION_PROFILES.items():
        assert set(clips) == GESTURES_BY_PROFILE[profile]
        for gesture_id, clip in clips.items():
            assert not validate_gesture(gesture_id, "browser").physical_approved
            assert clip.sample(0) == clip.sample(1) == {}
            frames = [phase for phase, _ in clip.frames]
            assert frames == sorted(set(frames))
            peaks = clip.excursions()
            assert set(peaks) <= set(rest)
            assert all(offset <= 1.15 for offset in peaks.values())


def test_motion_profiles_preserve_baseline_and_distinguish_expressive_clips():
    baseline = MOTION_PROFILES["baseline-v1"][1]
    expressive = MOTION_PROFILES["expressive-v2"][1]
    assert baseline["JOY_01"].duration_ms == 1440
    assert baseline["JOY_01"].sample(0.5)["LShoulderPitch"] == -0.6
    assert expressive["NEUTRAL_01"].sample(0.5) == {}
    surprise = expressive["SURPRISE_01"].sample(0.22)
    concern = expressive["CONCERN_01"].sample(0.5)
    assert surprise["HeadPitch"] < 0 < concern["HeadPitch"]
    excitement = expressive["EXCITEMENT_01"]
    assert excitement.sample(0.24)["LShoulderPitch"] < excitement.sample(0.24)["RShoulderPitch"]
    assert excitement.sample(0.46)["LShoulderPitch"] > excitement.sample(0.46)["RShoulderPitch"]


def test_operator_contract_matches_the_webots_controller():
    assert EDITABLE_AXES == CONTROLLER_AXES
    assert set(OPERATOR_CLIPS) == {clip for pair in OPERATOR_ACTIONS.values() for clip in pair.values()}
    assert all(clip.excursions().keys() <= OPERATOR_REST.keys() for clip in OPERATOR_CLIPS.values())
    clip = manual_clip(1600, [{"HeadYaw": 0.2}, {"HeadYaw": -0.2}])
    assert clip.sample(0) == clip.sample(1) == {}
    assert clip.sample(1 / 3)["HeadYaw"] == 0.2
    assert clip.sample(2 / 3)["HeadYaw"] == -0.2


def test_arm_keyframes_expand_grips_and_return_all_actuators_to_rest():
    left = {"LElbowYaw": 0.3, "LElbowRoll": -0.6, "LWristYaw": 0.5}
    right = {"RElbowYaw": -0.3, "RElbowRoll": 0.6, "RWristYaw": -0.5}
    clip = manual_clip(2400, [{**left, "LHandGrip": 0.45}, {**right, "RHandGrip": 0.3}])
    assert clip.sample(1 / 3) == {**left, **dict.fromkeys(HAND_GRIPS["LHandGrip"], 0.45)}
    assert clip.sample(2 / 3) == {
        **dict.fromkeys(left.keys() | set(HAND_GRIPS["LHandGrip"]), 0),
        **right,
        **dict.fromkeys(HAND_GRIPS["RHandGrip"], 0.3),
    }
    assert len(clip.excursions()) == 22
    assert clip.excursions().keys() <= POSE_REST.keys()
    assert clip.sample(1) == {}


def test_leg_keyframes_expand_to_both_legs_and_reject_unlinked_targets():
    pose = {"LegHipPitch": -0.13, "LegKneePitch": 0.24, "LegAnklePitch": -0.11, "RWristYaw": 0.3}
    clip = manual_clip(2400, [pose])
    assert clip.sample(0.5) == {
        "LHipPitch": -0.13, "RHipPitch": -0.13, "LKneePitch": 0.24, "RKneePitch": 0.24,
        "LAnklePitch": -0.11, "RAnklePitch": -0.11, "RWristYaw": 0.3,
    }
    assert clip.sample(1) == {}
    assert clip.excursions().keys() <= POSE_REST.keys()
    with pytest.raises(ValueError, match="tilt the feet"):
        manual_clip(2400, [{**pose, "LegAnklePitch": -0.02}])
