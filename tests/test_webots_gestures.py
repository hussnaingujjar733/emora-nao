from backend.gestures import validate_gesture
from backend.simulator import GESTURES_BY_PROFILE
from simulation.webots.controllers.emora_nao.gesture_library import MOTION_PROFILES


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
