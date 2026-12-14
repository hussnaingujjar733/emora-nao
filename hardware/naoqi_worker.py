"""Read-only SDK worker. Keep this file compatible with Python 2.7."""
from __future__ import print_function

import json
import sys


def read_identity(session, address):
    session.connect(address)
    try:
        system = session.service("ALSystem")
        names, values = session.service("ALMotion").getRobotConfig()
        if len(names) != len(values):
            raise ValueError("Invalid NAOqi robot configuration")
        config = dict(zip(names, values))
        return {
            "robot_name": system.robotName(),
            "naoqi_version": system.systemVersion(),
            "model_type": config["Model Type"],
            "body_version": config.get("Body Version"),
            "head_version": config.get("Head Version"),
        }
    finally:
        session.close()


def main(address):
    try:
        from qi import Session
    except (ImportError, OSError):
        return 2
    try:
        identity = read_identity(Session(), address)
        print("EMORA_NAOQI " + json.dumps(identity))
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError):
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
