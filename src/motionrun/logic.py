"""Simulation for MotionRun; independent of VPython so it can be tested."""
from dataclasses import dataclass
import random

LANE_WIDTH = 3.0
PLAYER_WIDTH = 0.7
PLAYER_DEPTH = 0.7
STANDING_HEIGHT = 1.8
SLIDING_HEIGHT = 0.65
GRAVITY = 24.0
JUMP_SPEED = 10.0
SLIDE_SECONDS = 0.85
OBSTACLE_DEPTH = 1.0
OBSTACLE_BOUNDS = {"wall": (0, 4.5), "hurdle": (0, 0.85), "arch": (1.15, 4.5)}
KEY_ACTIONS = {"w": "UP", "a": "LEFT", "d": "DOWN", "s": "RIGHT",
               "p": "PAUSE", "r": "RESTART"}


@dataclass(eq=False, slots=True)
class Obstacle:
    lane: int
    kind: str
    z: float = -65.0
    passed: bool = False


@dataclass(eq=False, slots=True)
class Coin:
    lane: int
    z: float
    y: float = 1.0


class Runner:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.reset()

    def reset(self):
        self.lane = 0
        self.x = 0.0
        self.y = 0.0
        self.vy = 0.0
        self.slide_left = 0.0
        self.distance = 0.0
        self.dodged = 0
        self.coins = 0
        self.pickups = []
        self.alive = True
        self.paused = False
        self.obstacles = []
        self.spawn_left = 0.8
        self.last_hit = None

    @property
    def speed(self):
        return min(24.0, 11.0 + self.distance / 180.0)

    @property
    def height(self):
        return SLIDING_HEIGHT if self.slide_left > 0 else STANDING_HEIGHT

    @property
    def score(self):
        return int(self.distance) + self.coins * 10

    def command(self, action):
        """Named actions also provide a future head-controller integration point."""
        if action == "RESTART":
            self.reset()
            return
        if action == "PAUSE" and self.alive:
            self.paused = not self.paused
            return
        if not self.alive or self.paused:
            return
        if action == "LEFT":
            self.lane = max(-1, self.lane - 1)
        elif action == "RIGHT":
            self.lane = min(1, self.lane + 1)
        elif action == "UP" and self.y <= 0 and self.slide_left <= 0:
            self.vy = JUMP_SPEED
        elif action == "DOWN" and self.y <= 0 and self.vy <= 0:
            self.slide_left = SLIDE_SECONDS

    def spawn_row(self):
        # Every row has at least one open lane. Rows are separated by >1.6s.
        count = 2 if self.distance > 250 and self.rng.random() < 0.4 else 1
        blocked = self.rng.sample([-1, 0, 1], count)
        for lane in blocked:
            self.obstacles.append(Obstacle(lane, self.rng.choice(["wall", "hurdle", "arch"])))
        safe_lane = self.rng.choice([lane for lane in (-1, 0, 1) if lane not in blocked])
        self.pickups.extend(Coin(safe_lane, -65.0 - index * 3) for index in range(5))

    def step(self, dt):
        if not self.alive or self.paused or dt <= 0:
            return
        # Small physics steps prevent tunnelling through obstacles after a stall.
        remaining = min(dt, 0.25)
        while remaining > 1e-9 and self.alive:
            tick = min(remaining, 1 / 120)
            self._tick(tick)
            remaining -= tick

    def _tick(self, dt):
        speed = self.speed
        self.distance += speed * dt
        target = self.lane * LANE_WIDTH
        delta = target - self.x
        self.x += max(-18 * dt, min(18 * dt, delta))
        self.slide_left = max(0.0, self.slide_left - dt)
        if self.y > 0 or self.vy > 0:
            self.y = max(0.0, self.y + self.vy * dt - 0.5 * GRAVITY * dt * dt)
            self.vy -= GRAVITY * dt
            if self.y <= 0:
                self.vy = 0.0
        self.spawn_left -= dt
        if self.spawn_left <= 0:
            self.spawn_row()
            self.spawn_left = self.rng.uniform(1.65, 2.3)
        player_top = self.y + self.height
        for obstacle in self.obstacles:
            obstacle.z += speed * dt
            near = abs(obstacle.z) < (PLAYER_DEPTH + OBSTACLE_DEPTH) / 2
            same_lane = abs(self.x - obstacle.lane * LANE_WIDTH) < (PLAYER_WIDTH + 2.2) / 2
            bottom, top = OBSTACLE_BOUNDS[obstacle.kind]
            overlaps = self.y < top and player_top > bottom
            if near and same_lane and overlaps:
                self.alive = False
                self.last_hit = obstacle.kind
                break
            if obstacle.z > 1 and not obstacle.passed:
                obstacle.passed = True
                self.dodged += 1
        if self.obstacles and self.obstacles[0].z >= 16:
            self.obstacles[:] = [o for o in self.obstacles if o.z < 16]
        if not self.alive:
            return
        keep = 0
        for coin in self.pickups:
            coin.z += speed * dt
            near = abs(coin.z) < 0.8 and abs(self.x - coin.lane * LANE_WIDTH) < 0.8
            reachable = self.y - 0.3 <= coin.y <= player_top + 0.3
            if near and reachable:
                self.coins += 1
            elif coin.z < 5:
                self.pickups[keep] = coin
                keep += 1
        del self.pickups[keep:]
