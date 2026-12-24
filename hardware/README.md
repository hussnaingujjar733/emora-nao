# Physical NAO lab handoff

The lab tool prepares a physical connection from a computer on the authorized lab network. It uses the same gesture registry as EMORA Studio. The NAOqi probe reads robot identity and firmware metadata. Gesture planning and the probe both report `movement_enabled: false`.

## Verify the gesture ID

From the repository root, using the Studio virtual environment:

```sh
.venv/bin/python -m hardware.naoqi plan JOY_01
```

The plan displays the robot expression, browser reference duration and physical approval status. Unreviewed gesture IDs are rejected by the existing registry. Physical approval is false for the current gesture entries.

## Verify the lab connection

Get the robot's IP address and its NAOqi version from the lab. Prepare the vendor SDK for that version on the lab computer. Select a Python interpreter that can import the SDK's `qi` bindings. The Studio can keep its own Python environment. The probe launches the SDK interpreter as a separate process, which accommodates SDKs built for a different Python version. [Official qi Python bindings](https://github.com/aldebaran/libqi-python)

```sh
.venv/bin/python -m hardware.naoqi probe --host ROBOT_IP --sdk-python /path/to/naoqi/python
```

Replace `ROBOT_IP` and the interpreter path with the lab values. Use `--port` if the lab uses a different NAOqi port from 9559. The probe has a 12-second deadline. A successful response contains the robot name, NAOqi version, model type and the hardware revision fields supplied by NAOqi. The worker uses the read-only methods `ALSystem.robotName`, `ALSystem.systemVersion` and `ALMotion.getRobotConfig`. [ALSystem reference](https://doc.aldebaran.com/2-5/naoqi/core/alsystem-api.html) · [ALMotion configuration reference](https://doc.aldebaran.com/2-5/naoqi/motion/tools-general-api.html)

Record the reported body and NAOqi versions for the lab handoff. Network and SDK errors are reported in JSON with a nonzero exit status. Test the connection explicitly from the lab computer or an approved lab VPN.

The probe reports `connection_profile` as `nao_v5`, `nao_v6` or `unrecognized`. It matches reported NAO body revisions and checks for a conflicting head revision when the SDK supplies one. Record the firmware version separately to select the lab's SDK. The profile describes identity only. Use Studio's local laptop or USB microphone and camera for this milestone. Testing the robot's own audio and camera requires access to the exact lab unit.

## Later physical validation

The reusable interface between EMORA and its robot adapters is the approved gesture ID, such as `JOY_01`. A physical adapter will need a reviewed behavior for each ID on the exact robot model. Hardware validation requires the lab supervisor's approval and a working emergency stop. The connection probe has been tested with a fake SDK. A physical NAO and the vendor's installed runtime still need a lab verification.

## Adapter framework

The backend exposes the registered adapter inventory through `GET /api/robot/adapters` and
`GET /api/robot/status`. The Webots adapter remains separate from its existing simulator
router, while the NAOqi adapter is a future physical boundary with movement disabled.
Only the mock adapter executes in the current backend.

Every adapter must expose strict identity, capability and safety metadata. It may accept only
allowlisted gesture IDs and must report `movement_enabled: false` until the exact robot behavior
has been reviewed, supervised and tested. Arbitrary joint commands are not an EMORA adapter
contract. Adding another robot requires a vendor-specific adapter, robot-profile validation,
an emergency-stop path and separate hardware acceptance.
