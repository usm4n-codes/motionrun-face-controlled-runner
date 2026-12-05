# MotionRun: face controller and VPython runner

A three-lane endless runner built in VPython with integrated MediaPipe head-motion
and keyboard controls. The standalone face preview is also retained.

**Current status:** Hybrid mode enables both inputs by default. Camera capture
and inference run in a separate process; the game stays playable with the
keyboard if camera setup fails. See [the integration design](docs/FACE_INTEGRATION_PLAN.md)
for implementation details and remaining hardware validation.

## Run the game

Use a local Python environment with a graphical browser and audio output.
Python 3.10 or newer is required by the source; availability of camera dependency
wheels also depends on Python version and operating system.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python setup_face.py
python motion_run.py
```

Keep the terminal open. The launcher waits for the local HTTP server and prints
a fresh `http://127.0.0.1:PORT/` address. Click the scene, then press Space or use
the Start expedition button. The browser renders the VPython game; its simulation
and audio run in the local Python process.

| Key | Action | Face equivalent |
| --- | --- | --- |
| W | Jump | Look up |
| A | One lane left | Turn left |
| D | Slide/down | Look down |
| S | One lane right | Turn right |
| Space / Enter | Start or pause/resume | Keep explicit controls |
| P | Pause/resume | Keep explicit controls |
| R | Restart | Keep explicit controls |
| M / N | Toggle music / effects | Keep explicit controls |
| F | Cycle Keyboard / Hybrid / Face modes | Explicit control |
| C | Recalibrate / retry camera | Explicit control |
| K | Keyboard-only fallback | Explicit control |
| + / - | More / less sensitive (recalibrates) | Explicit control |
| Q | Quit, releasing camera and audio | Explicit control |

The custom D/S mapping is intentional. Release a movement key before pressing
it again to issue another action.

Look straight and hold still until calibration finishes, then return to neutral
briefly before each new gesture. A held gesture causes only one action. Small,
comfortable head movements are enough. The HUD shows tracking and input mode.
Keep W/A/D/S available throughout; keyboard input overrides competing face input.

The local environment prepared for this workspace can be launched directly:

```powershell
.\.venv\Scripts\python.exe motion_run.py
```

Use `python motion_run.py --input keyboard` to skip the camera, or `--camera 1`
to select a different webcam. Camera-enabled play waits for calibration and
fresh neutral observations before allowing Start. Startup is bounded to 20 seconds;
press C to retry or K for keyboard-only play. Once ready, temporary tracking loss
or delayed observations disable face actions without pausing the game, restarting
calibration, or closing the camera. This applies to both Hybrid and Face modes;
keyboard backup stays enabled. Return to center to re-arm gestures after recovery.
C explicitly recalibrates/retries and pauses for setup again; SPACE resumes after
readiness. The camera SDK initializes outside the game thread.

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
python -m pip install -r requirements/face.txt
python face_controller.py
```

`python setup_face.py` downloads the model linked by the
[official MediaPipe documentation](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker),
validates its bundle and SHA256 checksum, and saves `assets/models/face_landmarker.task`. It is installed locally for this workspace and remains excluded
from Git. Refer to Google's model terms when obtaining the model. No webcam
frames are saved or uploaded.

The controller opens camera 0 at a requested 640 x 480 resolution and 30 FPS;
actual capture speed depends on hardware. Look comfortably straight and hold
still for calibration. C recalibrates, + increases sensitivity, - decreases it,
and Q closes the standalone controller. These keys currently belong to its
OpenCV preview window, not the game browser.

Output states include LEFT, RIGHT, UP, DOWN, NEUTRAL, CALIBRATING, and NO FACE.
The code uses neutral-relative head angles, smoothing, and hysteresis. It does
not train a new face model or perform identity recognition. The current code
does not save or upload webcam frames.

## Project structure

```text
src/motionrun/       Game, face control, input routing, audio, and startup package
tests/              Automated regression tests
assets/models/      Local face model (excluded from Git)
requirements/       Game and face dependency manifests
docs/               Architecture, game guide, and integration design
motion_run.py       Game launcher (existing command preserved)
face_controller.py  Standalone preview launcher
setup_face.py       Model setup launcher
pyproject.toml      Package configuration and command-line entry points
```

See [the architecture guide](docs/ARCHITECTURE.md) for module responsibilities
and [the game guide](docs/GAME_GUIDE.txt) for gameplay details.
The scenery and sound are generated by code, so there are no external texture
or audio files to keep in assets.

For package development, install with `python -m pip install -e ".[face]"`.
You can then use `python -m motionrun --no-browser` or the `motionrun` command.
`motionrun-preview` and `motionrun-setup` launch the preview and model setup.
The root launchers also work without an editable installation.

## Tests and verification limits

```powershell
python -m pip install -r requirements/game.txt
python -m unittest discover -v
```

The automated tests do not require a camera or model file. They cover movement,
collision timing, coin collection, pause/restart, calibration math, smoothing,
hidden geometry, mesh reuse, audio generation, and server startup behavior.
The test for an unavailable server deliberately prints a timeout diagnostic.

63 tests passed after the package reorganization, including launcher/worker path
checks, gesture replay at 15/30/60 updates
per second and real subprocess protocol tests. A real webcam/model check also
completed calibration, produced NEUTRAL with an observed sample age around 82 ms,
and shut down cleanly. This single observation is not a latency guarantee. Full
physical verification of all four directions has not been independently recorded.
The user reports that integrated camera gameplay now works correctly after the
readiness fix; this is user-reported validation. Browser
rendering, starting a run, obstacle movement, coin collection, scoring, game-over,
and switching into Hybrid mode have now been visually checked. Automated tests
do not establish live FPS or camera accuracy.

The prepared Windows environment uses Python 3.13.6, MediaPipe 1.3.0,
OpenCV-contrib 5.1.0, and VPython 7.6.5. The face dependency manifest pins the
tested camera SDK versions; the model downloader pins its SHA256 checksum.

## Troubleshooting

- **Browser stays on Loading:** stop the old Python process, close its tab, and
  launch again. Use the newly printed URL. Try Edge/Chrome if the default browser
  cannot connect; each run uses a different port.
  Startup now uses a threaded HTTP server so idle browser connections cannot
  block asset loading. Terminal messages distinguish HTTP readiness, browser
  graphics connection, and scene readiness; HTTP readiness alone is not game
  readiness. Use one game tab per run.
  For a manually chosen browser, run `python motion_run.py --no-browser` and open
  the printed URL once. This avoids duplicate game tabs in different browsers.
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
