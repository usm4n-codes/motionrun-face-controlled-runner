"""MotionRun: a VPython endless runner. Start with python motion_run.py."""
import math
import random
import time
import atexit
import argparse
import sys

from runner_startup import configure_vpython, scene_ready

if __name__ == "__main__":
    configure_vpython(open_browser="--no-browser" not in sys.argv)

from vpython import (box, button, canvas, color, compound, cone, cylinder,
                     distant_light, label, rate, ring, sphere, vector)
import vpython as graphics

from runner_audio import Audio
from runner_logic import KEY_ACTIONS, Runner
from runner_visuals import VisualPool, create_obstacle, set_changed
from runner_input import InputRouter, MODES, CameraReadiness
from face_camera import FaceCamera


def v(rgb):
    return vector(*rgb)


SAND = (0.46, 0.42, 0.34)
GOLD = (0.97, 0.72, 0.29)
TEAL = (0.16, 0.68, 0.64)
INK = (0.09, 0.17, 0.21)


def main():
    parser = argparse.ArgumentParser(description="MotionRun with face and keyboard controls")
    parser.add_argument("--input", choices=("hybrid", "face", "keyboard"), default="hybrid")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true", help="Print the URL without opening a second game tab")
    args = parser.parse_args()
    scene = canvas(title="<h1 style='margin:12px 0 2px;color:#e5bd77'>MOTION / RUN</h1>"
                         "<span style='color:#728c91'>THE SUNKEN TEMPLE &nbsp; / &nbsp; An endless expedition</span><br>",
                   width=1100, height=680, background=v((0.57, 0.69, 0.71)))
    scene.caption = ("<br><b>W</b> Jump &nbsp; <b>A</b> Left &nbsp; <b>D</b> Slide &nbsp; <b>S</b> Right"
                     " &nbsp; / &nbsp; <b>P</b> Pause &nbsp; <b>R</b> Retry"
                     " &nbsp; / &nbsp; <b>M</b> Music &nbsp; <b>N</b> Effects<br>"
                     "<b>K</b> Keyboard only &nbsp; <b>F</b> Input mode &nbsp; <b>C</b> Recalibrate / retry camera"
                     " &nbsp; <b>+ / -</b> Face sensitivity &nbsp; <b>Q</b> Quit<br>"
                     "Face: turn left/right to change lane, look up to jump, down to slide."
                     " Return to center between gestures. Keyboard stays available.<br>"
                     "Follow the gold. Jump the low barriers, slide under gates, dodge stone walls.<br><br>")
    scene.userspin = scene.userzoom = scene.userpan = scene.autoscale = False
    scene.camera.pos = vector(0, 6.8, 13)
    scene.camera.axis = vector(0, -4.4, -31)
    scene.fov = 0.88
    scene.ambient = vector(0.62, 0.61, 0.57)
    distant_light(direction=vector(-0.6, -1, -0.5), color=v((1, 0.87, 0.67)))

    # Layered landscape stays outside the playable path.
    box(pos=vector(0, -1.4, -45), size=vector(240, 1, 240), color=v((0.3, 0.43, 0.42)))
    sphere(pos=vector(-35, 28, -145), radius=12, color=v((1, 0.86, 0.59)), emissive=True)
    rng = random.Random(41)
    for layer, tint in [(0, (0.43, 0.56, 0.57)), (1, (0.32, 0.47, 0.48))]:
        for index in range(11):
            height = rng.uniform(13, 32)
            cone(pos=vector(-100 + index * 20, -1, -145 + layer * 40),
                 axis=vector(rng.uniform(-4, 4), height, 0), radius=rng.uniform(16, 25), color=v(tint))
    for x in (-19, 19):
        box(pos=vector(x, -0.8, -38), size=vector(22, 0.3, 120), color=v((0.22, 0.4, 0.42)), shininess=0.7)
    box(pos=vector(0, -0.35, -38), size=vector(10, 0.6, 116), color=v(SAND))
    for x in (-5, 5):
        box(pos=vector(x, 0.12, -38), size=vector(0.32, 0.32, 116), color=v(GOLD))
    scrolling = []
    for z in range(-92, 17, 4):
        tiles = []
        for x in (-3, 0, 3):
            tiles.append(box(pos=vector(x, -0.035, z), size=vector(2.92, 0.06, 3.9),
                             color=v((0.5 + (z % 3) * 0.015, 0.46, 0.38))))
        scrolling.append((compound(tiles), 112))
    for z in range(-92, 17, 12):
        for x in (-6.3, 6.3):
            pillar = compound([
                box(pos=vector(x, 0.18, z), size=vector(1.4, 0.36, 1.4), color=v(SAND)),
                box(pos=vector(x, 1.8, z), size=vector(0.75, 3.3, 0.75), color=v((0.38, 0.43, 0.37))),
                box(pos=vector(x, 3.45, z), size=vector(1.1, 0.25, 1.1), color=v(GOLD)),
                sphere(pos=vector(x, 3.85, z), radius=0.18, color=v((1, 0.65, 0.2)), emissive=True),
            ])
            scrolling.append((pillar, 108))
            tree = compound([
                cylinder(pos=vector(x * 1.85, 0, z - 5), axis=vector(0.3, 4, 0), radius=0.22, color=v((0.28, 0.3, 0.22))),
                cone(pos=vector(x * 1.85, 2.5, z - 5), axis=vector(0, 4, 0), radius=2, color=v((0.16, 0.34, 0.29))),
                cone(pos=vector(x * 1.85, 4, z - 5), axis=vector(0, 3, 0), radius=1.5, color=v((0.22, 0.4, 0.32))),
            ])
            scrolling.append((tree, 108))

    # Articulated explorer, with a visible running and sliding silhouette.
    body = box(size=vector(0.62, 0.65, 0.42), color=v(TEAL))
    pack = box(size=vector(0.48, 0.5, 0.2), color=v((0.5, 0.28, 0.18)))
    head = sphere(radius=0.23, color=v((0.87, 0.66, 0.43)))
    hat = cylinder(axis=vector(0, 0.08, 0), radius=0.34, color=v(GOLD))
    arms = [cylinder(radius=0.09, color=v(TEAL)) for _ in range(2)]
    legs = [cylinder(radius=0.12, color=v(INK)) for _ in range(2)]
    shadow = cylinder(pos=vector(0, 0.005, 0), axis=vector(0, 0.006, 0), radius=0.5,
                      color=color.black, opacity=0.2)

    hud = label(pixel_pos=True, pos=vector(28, 640, 0), align="left", box=True, border=12,
                background=v(INK), opacity=0.9, height=17, color=v((1, 0.93, 0.79)), line=False)
    status = label(pixel_pos=True, pos=vector(1070, 640, 0), align="right", box=True, border=12,
                   background=v(INK), opacity=0.9, height=13, color=color.white, line=False)
    banner = label(pixel_pos=True, pos=vector(550, 375, 0), height=23, box=True, border=26,
                   background=v(INK), color=v((1, 0.91, 0.72)), opacity=0.95, line=False)
    pickup_text = label(pos=vector(0, 2.7, 0), height=17, box=False, color=v(GOLD), visible=False)
    face_status = label(pixel_pos=True, pos=vector(28, 600, 0), align="left", box=True, border=8,
                        background=v(INK), opacity=0.9, height=13, color=color.white, line=False)
    game = Runner()
    audio = Audio()
    router = InputRouter(game, audio.play)
    readiness = CameraReadiness()
    camera_usable = False
    diagnostic_at = 0
    camera = FaceCamera(camera_index=args.camera)
    atexit.register(camera.close)
    running = True
    game.paused = True
    ready = True
    best = 0
    held = set()
    obstacles = VisualPool(lambda obj: create_obstacle(obj, graphics))
    coins = VisualPool(lambda obj: ring(pos=vector(obj.lane * 3, obj.y, obj.z), visible=False,
                                       radius=0.28, thickness=0.085, axis=vector(0, 0, 1),
                                       color=v(GOLD), shininess=0.9), kind=lambda obj: "coin")
    pickup_until = 0

    def start(_=None):
        nonlocal ready
        if router.mode != "KEYBOARD" and not camera_usable:
            game.paused = True
            return
        if ready or not game.alive:
            game.reset()
            ready = False
        else:
            game.command("PAUSE")
        router.reset(time.monotonic())
        held.clear()

    def toggle_music(_=None):
        audio.music_enabled = not audio.music_enabled

    def toggle_effects(_=None):
        audio.effects_enabled = not audio.effects_enabled

    button(text="Start expedition / Pause", bind=start)
    button(text="Music on / off", bind=toggle_music)
    button(text="Effects on / off", bind=toggle_effects)

    def set_input(mode):
        nonlocal camera_usable
        if mode == "KEYBOARD":
            camera.close()
        elif camera.process is None or camera.process.poll() is not None:
            camera.start()
        readiness.begin(time.monotonic())
        camera_usable = mode == "KEYBOARD"
        if not camera_usable:
            game.paused = True
        router.set_mode(mode, time.monotonic(), camera.generation)
        mode_button.text = f"Input: {mode} (F)"

    def cycle_input(_=None):
        set_input(MODES[(MODES.index(router.mode) + 1) % len(MODES)])

    def calibrate(_=None, sensitivity=None):
        nonlocal camera_usable
        if router.mode != "KEYBOARD":
            game.paused = True
            camera_usable = False
            readiness.begin(time.monotonic())
            camera.configure(sensitivity)
            router.set_mode(router.mode, time.monotonic(), camera.generation)

    mode_button = button(text="Input", bind=cycle_input)
    button(text="Recalibrate / retry camera (C)", bind=calibrate)
    button(text="Keyboard only (K)", bind=lambda _: set_input("KEYBOARD"))
    set_input(args.input.upper())

    def keydown(event):
        nonlocal ready, running
        key = event.key.lower()
        if key in held:
            return
        held.add(key)
        if key in (" ", "space", "enter"):
            start()
        elif key == "m":
            toggle_music()
        elif key == "n":
            toggle_effects()
        elif key == "r":
            if router.mode == "KEYBOARD" or camera_usable:
                game.command("RESTART")
                ready = False
                router.reset(time.monotonic())
        elif key == "k":
            set_input("KEYBOARD")
        elif key == "p" and router.mode != "KEYBOARD" and not camera_usable:
            pass
        elif key == "f":
            cycle_input()
        elif key == "c":
            calibrate()
        elif key in ("+", "=", "-", "_"):
            calibrate(sensitivity=camera.sensitivity + (-0.1 if key in ("+", "=") else 0.1))
        elif key == "q":
            running = False
        elif key in KEY_ACTIONS and not ready:
            router.keyboard(KEY_ACTIONS[key], time.monotonic())

    scene.bind("keydown", keydown)
    scene.bind("keyup", lambda event: held.discard(event.key.lower()))

    last_time = time.perf_counter()
    last_distance = 0
    rendered_distance = -1
    last_pose = None
    animation_time = 0
    scene_ready()
    try:
        while running:
            rate(60)
            now = time.perf_counter()
            dt = min(now - last_time, 0.25)
            last_time = now
            old_coins, was_alive = game.coins, game.alive
            sample = camera.poll()
            input_now = time.monotonic()
            # Startup/recalibration is a one-time gate, not a per-frame health
            # requirement. InputRouter rejects bad observations during play.
            if router.mode != "KEYBOARD" and not camera_usable:
                camera_usable = readiness.update(sample, input_now, camera.generation)
                if readiness.state == "ERROR" and camera.process is not None:
                    camera.close()
                if not camera_usable:
                    game.paused = True
            router.update(sample, input_now, enabled=not ready and camera_usable)
            age = f"{(input_now-sample.timestamp)*1000:.0f}ms" if sample else "n/a"
            if input_now >= diagnostic_at:
                diagnostic_at = input_now + 1
                print(f"[face] mode={router.mode} readiness={readiness.state} "
                      f"gen={sample.generation if sample else '-'} / {router.generation} "
                      f"seq={sample.sequence if sample else '-'} age={age} "
                      f"pose={sample.direction if sample else '-'} "
                      f"yaw={sample.yaw if sample else 0:.1f} pitch={sample.pitch if sample else 0:.1f} "
                      f"armed={router.gate.armed} reason={router.reason} "
                      f"stage={sample.message if sample else '-'} last={router.last_action}", flush=True)
            game.step(dt)
            playing = game.alive and not game.paused and not ready
            audio.update(playing)
            if game.coins > old_coins:
                audio.play("coin")
                pickup_until = now + 0.45
                pickup_text.text = f"+{(game.coins - old_coins) * 10}"
            if was_alive and not game.alive:
                audio.play("hit")
            best = max(best, game.score)
            moved = max(0, game.distance - last_distance)
            last_distance = game.distance
            if playing:
                animation_time += dt
            if moved:
                for item, wrap in scrolling:
                    item.pos.z += moved
                    if item.pos.z > 18:
                        item.pos.z -= wrap
            sliding = game.height < 1
            pose = (game.x, game.y, sliding, animation_time, playing)
            if pose != last_pose:
                bob = 0.035 * math.sin(animation_time * 19) if playing and game.y == 0 and not sliding else 0
                base = vector(game.x, game.y + bob, 0)
                body.pos = base + vector(0, 0.35 if sliding else 1.02, 0)
                set_changed(body, size=vector(0.62, 0.32 if sliding else 0.65, 0.85 if sliding else 0.42))
                pack.pos = body.pos + vector(0, 0.05, 0.3)
                head.pos = base + vector(0, 0.42 if sliding else 1.49, -0.3 if sliding else 0)
                set_changed(head, radius=0.2 if sliding else 0.23)
                hat.pos = head.pos + vector(0, 0.17, 0)
                for index, sign in enumerate((-1, 1)):
                    swing = math.sin(animation_time * 16 + index * math.pi) * 0.28 if playing and not sliding else 0
                    arms[index].pos = base + vector(sign * 0.39, 0.4 if sliding else 1.2, 0)
                    arms[index].axis = vector(0, -0.25 if sliding else -0.48, swing)
                    legs[index].pos = base + vector(sign * 0.18, 0.25 if sliding else 0.72, 0.2 if sliding else 0)
                    legs[index].axis = vector(0, -0.18 if sliding else -0.62, 0.45 if sliding else -swing)
                shadow.pos.x = game.x
                shadow.radius = max(0.25, 0.5 - game.y * 0.08)
                last_pose = pose
            if moved or game.distance != rendered_distance:
                obstacles.sync(game.obstacles, lambda obj, model: setattr(model, "pos", vector(obj.lane * 3, 0, obj.z)))
                coin_axis = vector(math.sin(animation_time * 3), 0, math.cos(animation_time * 3))

                def position_coin(obj, model):
                    model.pos = vector(obj.lane * 3, obj.y + 0.09 * math.sin(animation_time * 4 + obj.z), obj.z)
                    model.axis = coin_axis

                coins.sync(game.pickups, position_coin)
                rendered_distance = game.distance
            set_changed(pickup_text, visible=now < pickup_until and playing)
            if pickup_text.visible:
                pickup_text.pos = vector(game.x, game.y + 2.5 + (0.45 - max(0, pickup_until - now)), 0)
            set_changed(hud, text=f"SCORE  {game.score:05d}     /     COINS  {game.coins:03d}     /     BEST  {best:05d}")
            sound_state = (f"MUSIC {'ON' if audio.music_enabled else 'OFF'}  /  FX {'ON' if audio.effects_enabled else 'OFF'}"
                           if audio.available else "AUDIO UNAVAILABLE")
            set_changed(status, text=f"{int(game.distance)} m  /  {game.speed:.1f} m/s\n{sound_state}")
            set_changed(face_status, text=f"{router.mode} | {router.status[:90]} | age {age}\n{router.reason} | last {router.last_action} | sensitivity {camera.sensitivity:.1f}")
            if router.mode != "KEYBOARD" and not camera_usable:
                message = (f"CAMERA {'NEEDS ATTENTION' if readiness.state == 'ERROR' else 'PREPARING'}\n\n"
                           f"{readiness.message[:120]}\n\nLook straight and hold still.\n"
                           "C retry / recalibrate    K keyboard only\nThe expedition is paused.")
            elif ready:
                message = "THE SUNKEN TEMPLE\n\nCollect gold. Find your rhythm.\n\nW jump    A left    D slide    S right\n\nPress SPACE or click Start expedition"
            elif not game.alive:
                advice = {"wall": "Dodge the tall stone walls: A / S", "hurdle": "Jump the low gold barriers: W",
                          "arch": "Slide beneath the teal gates: D"}[game.last_hit]
                message = f"EXPEDITION COMPLETE\n\n{game.score} points    /    {game.coins} coins\n\n{advice}\n\nPress R or click Start to try again"
            elif game.paused:
                message = "TAKE A BREATH\n\nPress P or SPACE to continue"
            else:
                message = ""
            set_changed(banner, text=message, visible=bool(message))
    finally:
        camera.close()
        audio.close()
        atexit.unregister(camera.close)


if __name__ == "__main__":
    main()
