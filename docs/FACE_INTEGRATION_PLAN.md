# Face and keyboard integration plan

Status: initial integration implemented. The original design below is retained
as rationale; the implementation notes here describe the delivered behavior.

## Current source layout

Implementation now lives in `src/motionrun/`: `logic.py`, `visuals.py`,
`audio.py`, `startup.py`, `input_router.py`, `face_controller.py`,
`face_camera.py`, `model_setup.py`, and `game.py`. The root Python files are
compatibility launchers. Tests live in `tests/`, dependencies in `requirements/`,
and the local ignored model in `assets/models/`. Older names below describe
historical design; see [ARCHITECTURE.md](ARCHITECTURE.md) for current paths.

## Implementation and verification

- `HeadPoseTracker` in `face_controller.py` reuses calibration, head-angle,
  smoothing, and direction functions from the existing standalone controller.
- `face_camera.py` launches a camera-only Python subprocess, avoiding Windows
  multiprocessing re-import of the VPython renderer. A reader thread replaces
  one latest-observation slot; there is no growing frame backlog.
- `runner_input.py` gates gestures on 80 ms direction dwell and 100 ms neutral
  re-arming, rejects data over 150 ms old, and gives keyboard input a 250 ms
  priority period. Configuration generations reject pre-recalibration samples.
- The renderer feeds face and keyboard actions through the same dispatcher,
  preserving jump/slide effects. Start/pause/retry/mode changes clear gestures.
- Hybrid is the default. Both camera modes continue gameplay during invalid
  tracking; face actions are rejected until fresh neutral re-arming. Keyboard
  backup remains available. Startup/recalibration alone gates readiness, with
  a 20-second timeout and explicit C retry / K keyboard-only fallback.
- F cycles modes; C recalibrates/retries; +/- adjusts sensitivity and recalibrates.
  Q exits with bounded worker cleanup. No OpenCV preview steals browser focus.
- The local model was downloaded with `setup_face.py`; model weights and the
  project environment are excluded from Git. Source dependencies are recorded.

60 automated tests passed, including a real subprocess bridge and pose-to-command
replays at 15/30/60 updates/sec. Real webcam inference reached calibrated NEUTRAL
and shutdown succeeded. One observation was about 82 ms old; this is not an FPS
or latency guarantee. Browser rendering and gameplay (obstacles, coins, score,
game-over, and switching to Hybrid mode) have been visually verified after fixing
the lazy HTTP backend initialization. The user reports successful integrated camera gameplay after the readiness fix;
individual physical gesture checks have not been independently recorded. A slower face-specific difficulty preset remains
future work; existing game physics have not changed.

## Findings from the current source

The face controller has its own blocking capture/inference/display loop. It
produces a continuous direction state in a local `game_output` dictionary, but
does not expose that state to the runner. Console output is disabled by default.
The game has a separate 60 Hz render loop, and keyboard callbacks directly call
`Runner.command()` with LEFT, RIGHT, UP, or DOWN. Its keyboard path also triggers
jump/slide effects; a shared dispatcher must preserve those effects for face input.

Directly calling `face_controller.main()` from the game would block the game
loop. Sending each detected direction every frame would repeatedly change lanes
or automatically jump again after landing. Operating-system key injection would
also depend on which window has focus. None of these is the proposed design.

## Proposed architecture

```text
Camera worker process
  capture -> Face Landmarker -> calibration -> smoothing -> pose state
                                     |
                    timestamped latest-state mailbox
                                     |
Browser keyboard -> shared input router <- gesture adapter on game thread
                           |
                    Runner.command(action)
                           |
                 existing simulation + feedback
```

Only the game thread touches VPython, simulation state, and game sound effects.
The camera worker owns camera capture and MediaPipe. Start with the existing
VIDEO-mode inference inside that worker to preserve current behavior. Consider
LIVE_STREAM only after measuring latency; MediaPipe provides asynchronous result
callbacks for that mode, but callback lifecycle and skipped frames need testing.

Use a bounded latest-state mailbox, replacing old observations rather than
queuing every frame. Include monotonic capture timestamp, sequence number,
direction, calibration/tracking status, yaw, and pitch. Receive without blocking.
Use explicit detection/presence status rather than inventing a per-frame model
confidence score that the current controller does not export.

## Shared input rules

| Existing key | Face gesture | Shared command |
| --- | --- | --- |
| W | Look up | UP (jump) |
| A | Turn left | LEFT (one lane) |
| D | Look down | DOWN (slide) |
| S | Turn right | RIGHT (one lane) |

Keep the existing key mapping and keyboard path active. Introduce Keyboard,
Face, and Hybrid modes; Hybrid enables both movement sources. Administrative
actions remain explicit keyboard/buttons: start, pause, retry, and recalibration.
No gesture may start or restart a run unexpectedly.

Proposed initial tuning values, to be validated on hardware:

- Require a direction to remain stable for 60-100 ms before one action.
- Emit once per gesture; require about 100 ms of neutral to re-arm. Holding a
  turn must not traverse both lanes, and holding up must not repeat jumps.
- Preserve existing neutral calibration, angle wrapping, hysteresis, and
  adjustable thresholds. Validate physical left/right and up/down signs first.
- A keyboard movement wins over face movement in the same update. Suppress and
  discard competing face events for about 250 ms, then require neutral re-arming.
- Reject observations older than about 150 ms. Do not replay ignored actions.
- Clear pending gestures when pausing, restarting, recalibrating, changing input
  mode, or regaining tracking. Never perform a delayed jump after resuming.

## Limitations, problems, and proposed solutions

| Problem | Proposed solution and practical limit |
| --- | --- |
| Camera inference slows rendering | Isolated worker, latest observation only, no inference on the VPython thread; target 20-30 camera updates/sec while keeping the existing render target. Measure rather than assume 60 FPS. |
| Sustained head pose repeats actions | Stable gesture detection plus one-action latch and neutral re-arming. Rapid repeated actions require deliberate neutral returns. |
| Head jitter or accidental diagonal commands | Existing hysteresis/axis dominance plus short dwell; tune against recordings of direction states without storing images. Higher dwell reduces false positives but adds latency. |
| Mirrored preview reverses perceived direction | Calibrate with actual left/right/up/down movements. Mirror only presentation; document and test the sign convention. |
| Looking down hides the eyes/face or looking away loses tracking | Small comfortable movements and adjustable thresholds. Stop face events immediately on missing/stale data; never reuse the last direction. |
| Tracking lost for more than about 500 ms | In Face mode, pause and request explicit resume after tracking and neutral recover. In Hybrid mode, disable face events with an indicator while keyboard remains usable. |
| Calibration during gameplay causes collisions | Pause in Face mode during calibration. In Hybrid mode, suspend face input while keyboard remains available. Do not silently move the neutral baseline during a run. |
| Keyboard and face disagree | Deterministic keyboard priority, short suppression period, discard old gestures rather than queueing them. |
| OpenCV preview steals browser keyboard focus | Hide the separate preview during normal play; show tracking status in the game HUD. Diagnostic preview is optional. The browser must still be focused for keys. |
| Camera unavailable, worker crash, missing weights | Start keyboard-only with a visible reason and retry option; game startup must not depend on the camera. |
| Increased speed exceeds human gesture response | Measure response time and obstacle lead time; provide a slower face-control difficulty preset before changing global game physics. |
| Fatigue, glasses, lighting, occlusion, varied posture | Per-user calibration, adjustable sensitivity, comfortable angle range, keyboard fallback; camera accuracy cannot be guaranteed for every setup. |
| User closes game while camera is active | Signal worker shutdown, release camera/detector, join with a bounded timeout, then close audio. Test repeated launch/quit cycles. |
| Windows multiprocessing imports VPython in the worker | Keep worker entry points in a camera-only module, protect startup with the main guard, and avoid renderer imports in the worker. |
| Privacy or data growth | Process locally; no frame recording or network transfer. Keep diagnostics limited to timings, states, and counters by default. |

## Implementation sequence after approval

1. Verify the standalone model and physical direction signs on the target webcam.
2. Extract camera processing into a worker-compatible, camera-only module,
   preserving standalone diagnostics; do not touch game physics.
3. Test the gesture adapter and shared dispatcher with synthetic timestamped
   states, including held poses, jitter, stale frames, reversals, and re-arming.
4. Add optional Face/Hybrid modes and connection/tracking indicators while
   keeping keyboard-only launch independent of camera dependencies.
5. Test actual play at 15/30/60 render rates, camera loss, calibration, conflicting
   inputs, pause/retry, focus changes, and clean shutdown.

Acceptance: one deliberate gesture produces one intended action; keyboard
mapping is unchanged; keyboard overrides conflicts; old states never trigger
actions after pause/reconnect; and camera failure leaves keyboard play available.
Measure capture-to-command latency separately from displayed render rate. Use
the proposed 150 ms budget as an initial target, not a promised result.

## Reference

[Official MediaPipe Face Landmarker documentation](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker)
and [Python FaceLandmarkerOptions](https://ai.google.dev/edge/api/mediapipe/python/mp/tasks/vision/FaceLandmarkerOptions)
describe running modes and asynchronous callbacks. The input arbitration,
gesture timing, failure policy, and process architecture above are project
design recommendations based on the current source, not MediaPipe guarantees.
