# MotionRun: face controller and VPython runner

A three-lane endless runner built in VPython, alongside a MediaPipe head-motion
controller. This repository backs up both projects before they are integrated.

**Current status:** the game uses the keyboard. The face controller runs separately.
Face-to-game integration is planned, not implemented. See
[the integration plan](docs/FACE_INTEGRATION_PLAN.md) for the architecture, risks,
proposed input rules, and validation sequence.

## Run the game

Use a local Python environment with a graphical browser and audio output.
Python 3.10 or newer is required by the source; availability of camera dependency
wheels also depends on Python version and operating system.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-game.txt
python motion_run.py
```

Keep the terminal open. The launcher waits for the local HTTP server and prints
a fresh `http://127.0.0.1:PORT/` address. Click the scene, then press Space or use
the Start expedition button. The browser renders the VPython game; its simulation
and audio run in the local Python process.

| Key | Action | Proposed face equivalent |
| --- | --- | --- |
| W | Jump | Look up |
| A | One lane left | Turn left |
| D | Slide/down | Look down |
| S | One lane right | Turn right |
| Space / Enter | Start or pause/resume | Keep explicit controls |
| P | Pause/resume | Keep explicit controls |
| R | Restart | Keep explicit controls |
| M / N | Toggle music / effects | Keep explicit controls |

The custom D/S mapping is intentional. Release a movement key before pressing
it again to issue another action.

## Gameplay

- Dodge tall stone walls, jump low gold barriers, and slide under teal gates.
- Gold trails identify an open lane; each collected coin adds 10 points.
- Score = integer distance in metres + 10 x collected coins.
- Speed increases with distance. BEST lasts for the current session.
- Sunset scenery, temple columns, water, trees, and an animated explorer are
  generated with VPython geometry. Music and effects are synthesized locally;
  there are no downloaded music assets.

Mesh pooling limits discarded browser objects, road tiles move as 28 row meshes
instead of 84 individual tiles, and unchanged properties are not resent.

## Run the standalone face controller

```powershell
python -m pip install -r requirements-face.txt
python face_controller.py
```

Before running, download Google's compatible Face Landmarker task bundle from
the [official MediaPipe model/setup documentation](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker)
and place it beside `face_controller.py` as `face_landmarker.task`.
**The pretrained model binary is not included in this backup:** it was absent
from the workspace. The controller source is included. Refer to Google's model
terms and documentation when obtaining the model.

The controller opens camera 0 at a requested 640 x 480 resolution and 30 FPS;
actual capture speed depends on hardware. Look comfortably straight and hold
still for calibration. C recalibrates, + increases sensitivity, - decreases it,
and Q closes the standalone controller. These keys currently belong to its
OpenCV preview window, not the game browser.

Output states include LEFT, RIGHT, UP, DOWN, NEUTRAL, CALIBRATING, and NO FACE.
The code uses neutral-relative head angles, smoothing, and hysteresis. It does
not train a new face model or perform identity recognition. The current code
does not save or upload webcam frames.

## Project files

| File | Responsibility |
| --- | --- |
| `motion_run.py` | VPython scene, animation, keyboard events, HUD |
| `runner_logic.py` | Simulation, commands, collision checks, coins, scoring |
| `runner_visuals.py` | Hidden obstacle assembly and reusable mesh pools |
| `runner_audio.py` | Original synthesized soundtrack and sound effects |
| `runner_startup.py` | Local HTTP readiness check and browser launch |
| `face_controller.py` | Standalone camera capture, inference, pose classification |
| `test_*.py` | Simulation, controller math, audio, startup, visual-lifetime tests |
| `docs/FACE_INTEGRATION_PLAN.md` | Proposed integration; no implementation yet |

## Tests and verification limits

```powershell
python -m pip install -r requirements-game.txt
python -m unittest -v test_runner test_runner_visuals test_runner_audio test_runner_startup test_face_controller
```

The automated tests do not require a camera or model file. They cover movement,
collision timing, coin collection, pause/restart, calibration math, smoothing,
hidden geometry, mesh reuse, audio generation, and server startup behavior.
The test for an unavailable server deliberately prints a timeout diagnostic.

At backup time, 36 tests passed. Full visual browser testing and combined
camera/game latency testing remain outstanding; automated logic tests do not
establish live FPS or camera accuracy.

## Troubleshooting

- **Browser stays on Loading:** stop the old Python process, close its tab, and
  launch again. Use the newly printed URL. Try Edge/Chrome if the default browser
  cannot connect; each run uses a different port.
- **`pkg_resources` deprecation warning:** this warning alone is not a crash.
  Inspect any following traceback or server timeout message.
- **No sound:** check Python computer audio output and M/N controls. The HUD
  displays AUDIO UNAVAILABLE if the device cannot initialize; gameplay continues.
- **No camera or missing dependency:** close other camera applications, check
  camera access, and install the face requirements into the same environment.
- **Wrong face direction:** recalibrate first and inspect yaw/pitch with actual
  movements. Camera orientation and sign mapping require hardware verification.

Unrelated coursework, caches, local environments, credentials, recordings, and
the externally obtained model binary are excluded from the source backup.
