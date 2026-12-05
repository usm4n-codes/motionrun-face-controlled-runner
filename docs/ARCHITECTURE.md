# Project structure

```text
motionrun-face-controlled-runner/
|-- src/motionrun/          Python package
|   |-- cli.py             Options and startup ordering
|   |-- game.py            VPython scene, animation, controls, HUD
|   |-- logic.py           Simulation, collisions, coins, scoring
|   |-- visuals.py         Mesh construction and pooling
|   |-- audio.py           Synthesized music and effects
|   |-- startup.py         HTTP readiness and browser launch
|   |-- input_router.py    Gesture filtering and keyboard arbitration
|   |-- face_controller.py Pose math, calibration, standalone preview
|   |-- face_camera.py     Camera subprocess and latest observation
|   |-- model_setup.py     Model download and checksum validation
|   |-- paths.py           Shared model location
|   |-- __main__.py        python -m motionrun entry point
|-- tests/                 Automated tests; no camera required
|-- assets/models/         Local model binary (ignored) and instructions
|-- requirements/          Game and face dependency manifests
|-- docs/                  Game guide, architecture, integration design
|-- motion_run.py          Existing game launch command
|-- face_controller.py     Existing standalone preview launch command
|-- setup_face.py          Existing model setup command
|-- pyproject.toml         Package metadata and command-line entry points
|-- requirements.txt       Full dependency installation
|-- README.md              Setup, controls, verification, troubleshooting
```

The root launchers only locate the source package and call its entry point.
Internal modules use package-relative imports. Tests import `motionrun` modules.

## Startup and camera isolation

The CLI parses arguments and configures VPython's local HTTP backend **before**
importing the renderer. `--help` exits without starting the server or camera.
The camera launches with `python -u -m motionrun.face_camera` in the source
package directory; it does not import the game or depend on the caller's working
directory. No editable installation is required for the existing root launchers.

Startup/recalibration waits for usable neutral observations, with a bounded
timeout. Once ready, tracking gaps only disable face commands; the simulation
continues. The worker retains calibration until explicitly reset. W/A/D/S and
the one-action-per-gesture behavior are unchanged.

## Development

```powershell
python -m pip install -e ".[face]"
python -m unittest discover -v
python -m motionrun --no-browser
```

The editable install also exposes `motionrun`, `motionrun-preview`, and
`motionrun-setup` commands. Install without `[face]` for keyboard-only use.
Dependency text files remain available for the existing installation workflow.
The model is downloaded separately and never bundled with the package.

The local `.venv/`, caches, model, and unrelated `assignment/` coursework are
outside the source package and excluded from the Git backup.
