MotionRun — VPython temple runner

Install: python -m pip install -r requirements.txt
Model:   python setup_face.py
Start:   python motion_run.py
Prepared local environment: .\.venv\Scripts\python.exe motion_run.py

VPython opens a browser window. Keep the Python process running and click
the 3D scene before using the keyboard. Stop the Python process with Ctrl+C
when finished.

Controls (the requested custom mapping):
 W = jump
 A = move one lane left
 D = down / slide
 S = move one lane right
 P = pause / resume
 R = restart
 SPACE / Enter = start / pause / resume
 M = toggle background music
 N = toggle sound effects
 F = cycle input modes (Keyboard / Hybrid / Face)
 C = recalibrate or retry camera
 + / - = adjust face sensitivity and recalibrate
 K = keyboard-only fallback
 Q = quit and release camera/audio
Release a key before pressing it again for another action.

Tall stone walls: change lane. Low gold barriers: jump. Teal gates: slide.
Gold coin trails mark an open lane. Collect a coin for 10 bonus points.
The runner moves forward automatically; speed increases with distance.
Score = distance in metres + 10 points for each coin collected.
BEST shows the highest score in the current session.
Each obstacle row leaves at least one lane open.

Tests: python -m unittest -v test_runner test_runner_audio test_runner_startup test_face_controller
Rendering checks: python -m unittest -v test_runner_visuals

Efficiency: obstacle and coin meshes are recycled after despawning, including
across restarts. Road tiles move as 28 row meshes instead of 84 separate tiles.
Unchanged labels and music state are not resent; paused scenery and character
poses are not repeatedly updated. Audio synthesis uses NumPy arrays. Collision
substeps and custom W/A/D/S controls are preserved.

If the browser stays on Loading:
 Close the old game tab and stop its Python process with Ctrl+C.
 Run python motion_run.py again and use the new URL printed in the terminal.
 Startup waits for the HTTP server before opening http://127.0.0.1:PORT/.
 Keep the terminal running. If Opera still cannot open the local page, paste
 that printed URL into Edge or Chrome. Each run uses a new port; old URLs stop
 working when their Python process ends.
 The pkg_resources deprecation warning alone is not a crash. A traceback or
 local server timeout message is useful for diagnosing an actual failure.

Presentation: sunset sky, layered mountains, water, stone tiles, temple
columns, trees, and an animated explorer. The opening screen waits for you
to start; use the buttons under the scene or click the scene and press SPACE.

Sound: original synthesized 16-second music loop and coin, jump, slide,
and collision cues play through the Python computer's speakers (pygame-ce).
Music pauses with the game. Music and effects have separate mute controls.
No external audio files or downloads are required. If the audio device cannot
initialize, the HUD shows AUDIO UNAVAILABLE and the game still runs.

Hybrid mode uses keyboard and head gestures together. Look straight and hold
still for calibration, then turn left/right, look up to jump, or down to slide.
Return to center between gestures; holding a gesture does not repeat actions.
Keyboard movement takes priority. Missing camera/model/dependencies do not
prevent keyboard play. Use --input keyboard to skip the camera entirely.
Both camera modes keep the game running during tracking loss.
Startup waits for calibration, with a 20-second timeout and C/K recovery options.
