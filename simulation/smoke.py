"""Exercise the demo with a running Webots controller and a disposable backend database."""
import argparse
import json
from time import monotonic, sleep
from urllib.request import Request, urlopen


def call(base, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = Request(base + path, data=data, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=5) as reply:
        return json.load(reply)


def wait_for(check, error, timeout=20):
    end = monotonic() + timeout
    while monotonic() < end:
        if result := check():
            return result
        sleep(0.25)
    raise RuntimeError(error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default="http://127.0.0.1:8765")
    args = parser.parse_args()
    base = args.api
    if call(base, "/api/health")["provider"] != "deterministic_demo":
        raise RuntimeError("Run the simulator smoke test in deterministic demo mode.")
    wait_for(lambda: call(base, "/api/simulator/status")["connected"], "Webots controller unavailable.")
    sessions = {}
    for condition in ("B", "C"):
        for prompt in ("I passed my exam!", "I failed my exam.", "Actually, I'm relieved!"):
            payload = {"mode": "demo", "condition": condition, "scenario_id": "exam-repair-v1", "text": prompt}
            if condition in sessions:
                payload["session_id"] = sessions[condition]
            turn = call(base, "/api/interactions", payload)
            session_id = sessions[condition] = turn["session_id"]
            branch = f"/api/simulator/sessions/{session_id}"
            job = call(base, f"{branch}/interactions/{turn['interaction_id']}", {})
            path = f"{branch}/jobs/{job['id']}"

            def finished():
                progress = call(base, path)
                return progress if progress["state"] in {"completed", "error"} else None

            result = wait_for(finished, "Timed out awaiting Webots telemetry.")
            if result["state"] != "completed":
                raise RuntimeError(f"Webots gesture failed: {result}")
            print(condition, result["gesture_id"], result["simulated_ms"], "ms", flush=True)
    for condition, session_id in sessions.items():
        data = call(base, f"/api/sessions/{session_id}/research")
        runs = [run for run in data["playback"] if run["mode"] == "webots"]
        assert len(runs) == 3 and all(run["outcome"] == "completed" for run in runs)
        assert sum(turn["metrics"]["repair"] for turn in data["interactions"]) == (condition == "C")


if __name__ == "__main__":
    main()
