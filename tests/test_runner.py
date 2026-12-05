import unittest

from motionrun.logic import KEY_ACTIONS, Coin, Obstacle, Runner


class RunnerTests(unittest.TestCase):
    def test_requested_keyboard_mapping(self):
        self.assertEqual({key: KEY_ACTIONS[key] for key in "wads"},
                         {"w": "UP", "a": "LEFT", "d": "DOWN", "s": "RIGHT"})

    def game(self):
        game = Runner(seed=7)
        game.spawn_left = 1000
        return game

    def advance(self, game, seconds):
        for _ in range(round(seconds * 120)):
            game.step(1 / 120)

    def test_lane_limits_and_responsive_transition(self):
        game = self.game()
        for _ in range(5):
            game.command("LEFT")
        self.advance(game, 0.2)
        self.assertEqual((game.lane, game.x), (-1, -3))
        for _ in range(5):
            game.command("RIGHT")
        self.advance(game, 0.4)
        self.assertEqual((game.lane, game.x), (1, 3))

    def test_jump_clears_hurdle(self):
        game = self.game()
        game.obstacles = [Obstacle(0, "hurdle", -3.5)]
        game.command("UP")
        self.advance(game, 0.5)
        self.assertTrue(game.alive)
        self.assertEqual(game.dodged, 1)
        self.advance(game, 0.6)
        self.assertEqual(game.y, 0)

    def test_slide_clears_gate(self):
        game = self.game()
        game.obstacles = [Obstacle(0, "arch", -3)]
        game.command("DOWN")
        self.advance(game, 0.5)
        self.assertTrue(game.alive)
        self.assertEqual(game.dodged, 1)
        self.advance(game, 0.5)
        self.assertEqual(game.height, 1.8)

    def test_unavoided_obstacles_collide(self):
        for kind in ("wall", "hurdle", "arch"):
            with self.subTest(kind=kind):
                game = self.game()
                game.obstacles = [Obstacle(0, kind, -2)]
                self.advance(game, 0.3)
                self.assertFalse(game.alive)
                self.assertEqual(game.last_hit, kind)

    def test_lane_change_avoids_wall(self):
        game = self.game()
        game.obstacles = [Obstacle(0, "wall", -4)]
        game.command("RIGHT")
        self.advance(game, 0.6)
        self.assertTrue(game.alive)
        self.assertEqual(game.dodged, 1)

    def test_pause_death_and_restart(self):
        game = self.game()
        game.command("PAUSE")
        game.step(0.2)
        game.command("LEFT")
        self.assertEqual((game.distance, game.lane), (0, 0))
        game.command("PAUSE")
        game.obstacles = [Obstacle(0, "wall", -1)]
        self.advance(game, 0.2)
        distance = game.distance
        game.step(0.2)
        self.assertEqual(game.distance, distance)
        game.command("RESTART")
        self.assertTrue(game.alive)
        self.assertEqual((game.score, game.lane, game.obstacles), (0, 0, []))

    def test_rows_always_offer_open_lane(self):
        game = self.game()
        game.distance = 1000
        for _ in range(100):
            game.obstacles = []
            game.spawn_row()
            lanes = [obstacle.lane for obstacle in game.obstacles]
            self.assertLessEqual(len(lanes), 2)
            self.assertEqual(len(set(lanes)), len(lanes))

    def test_large_frame_does_not_skip_collision(self):
        game = self.game()
        game.obstacles = [Obstacle(0, "wall", -2)]
        game.step(0.25)
        self.assertFalse(game.alive)

    def test_coin_is_collected_once_and_adds_ten_points(self):
        game = self.game()
        game.pickups = [Coin(0, -2)]
        self.advance(game, 0.4)
        self.assertEqual(game.coins, 1)
        self.assertEqual(game.score, int(game.distance) + 10)
        self.assertEqual(game.pickups, [])
        self.advance(game, 0.3)
        self.assertEqual(game.coins, 1)

    def test_coins_in_other_lane_are_not_collected(self):
        game = self.game()
        game.pickups = [Coin(1, -2)]
        self.advance(game, 0.8)
        self.assertEqual(game.coins, 0)
        self.assertEqual(game.pickups, [])

    def test_pause_freezes_coins_and_restart_clears_them(self):
        game = self.game()
        game.pickups = [Coin(0, -2)]
        game.command("PAUSE")
        game.step(0.2)
        self.assertEqual(game.pickups[0].z, -2)
        game.command("RESTART")
        self.assertEqual((game.pickups, game.coins), ([], 0))

    def test_coin_trails_are_in_unblocked_lanes(self):
        game = self.game()
        game.distance = 1000
        for _ in range(100):
            game.obstacles, game.pickups = [], []
            game.spawn_row()
            blocked = {obstacle.lane for obstacle in game.obstacles}
            self.assertEqual(len(game.pickups), 5)
            self.assertTrue(all(coin.lane not in blocked for coin in game.pickups))

    def test_collision_does_not_award_coin(self):
        game = self.game()
        game.obstacles = [Obstacle(0, "wall", 0)]
        game.pickups = [Coin(0, 0)]
        game.step(1 / 60)
        self.assertFalse(game.alive)
        self.assertEqual(game.coins, 0)

    def test_coin_compaction_keeps_all_survivors(self):
        game = self.game()
        collected = Coin(0, 0)
        expired = Coin(1, 6)
        survivors = [Coin(-1, -8), Coin(1, -12)]
        game.pickups = [collected, survivors[0], expired, survivors[1]]
        game.step(1 / 120)
        self.assertEqual(game.coins, 1)
        self.assertEqual(game.pickups, survivors)


if __name__ == "__main__":
    unittest.main()
