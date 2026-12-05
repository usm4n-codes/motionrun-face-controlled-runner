from types import SimpleNamespace
import unittest

from motionrun.logic import Coin, Obstacle
from motionrun.visuals import VisualPool, create_obstacle, set_changed


class Vec:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z

    def __add__(self, other):
        return Vec(self.x + other.x, self.y + other.y, self.z + other.z)


class VisualTests(unittest.TestCase):
    def test_repeated_spawns_reuse_meshes_without_showing_old_position(self):
        created = []

        def factory(obj):
            model = SimpleNamespace(visible=False, pos=None, kind=obj.kind)
            created.append(model)
            return model

        def position(obj, model):
            self.assertFalse(model.visible)
            self.assertEqual(model.kind, obj.kind)
            model.pos = (obj.lane, obj.z)

        pool = VisualPool(factory)
        for i in range(500):
            obj = Obstacle(i % 3 - 1, ("wall", "hurdle", "arch")[i % 3], -65 - i)
            pool.sync([obj], position)
            self.assertTrue(pool.active[obj].visible)
            self.assertEqual(pool.active[obj].pos, (obj.lane, obj.z))
            pool.sync([], position)
            self.assertTrue(all(not model.visible for model in created))
        self.assertEqual(len(created), 3)

    def test_unchanged_properties_do_not_trigger_browser_writes(self):
        class Label:
            text = "score 10"
            writes = 0

            def __setattr__(self, name, value):
                object.__setattr__(self, "writes", self.writes + 1)
                object.__setattr__(self, name, value)

        label = Label()
        for _ in range(60):
            set_changed(label, text="score 10")
        self.assertEqual(label.writes, 0)
        set_changed(label, text="score 20")
        self.assertEqual(label.writes, 1)

    def test_pool_updates_live_objects_and_reuses_only_matching_kind(self):
        pool = VisualPool(lambda obj: SimpleNamespace(visible=False, kind=obj.kind))
        wall, gate = Obstacle(0, "wall"), Obstacle(1, "arch")

        def position(obj, model):
            self.assertEqual(model.kind, obj.kind)
            model.z = obj.z

        pool.sync([wall, gate], position)
        wall_mesh = pool.active[wall]
        wall.z += 1
        pool.sync([wall], position)
        self.assertIs(pool.active[wall], wall_mesh)
        self.assertTrue(wall_mesh.visible)
        self.assertEqual(wall_mesh.z, wall.z)
        replacement = Obstacle(-1, "arch", -70)
        pool.sync([wall, replacement], position)
        self.assertEqual(pool.active[replacement].z, -70)
        self.assertEqual(pool.active[replacement].kind, "arch")

    def test_no_parts_visible_during_compound_wait(self):
        # Simulate the browser receiving primitives before compound() finishes.
        for kind in ("wall", "hurdle", "arch"):
            for lane in (-1, 0, 1):
                with self.subTest(kind=kind, lane=lane):
                    parts = []

                    def primitive(**attributes):
                        part = SimpleNamespace(**attributes)
                        parts.append(part)
                        self.assertFalse(part.visible)
                        self.assertLess(part.pos.z, -60)
                        self.assertLess(abs(part.pos.x - lane * 3), 1.5)
                        return part

                    def compound(objects, **attributes):
                        self.assertTrue(objects)
                        self.assertTrue(all(not part.visible for part in parts))
                        self.assertFalse(attributes["visible"])
                        self.assertEqual(attributes["origin"].z, -65)
                        self.assertEqual(attributes["origin"].x, lane * 3)
                        return SimpleNamespace(**attributes)

                    graphics = SimpleNamespace(vector=Vec, box=primitive, cone=primitive, compound=compound)
                    model = create_obstacle(Obstacle(lane, kind), graphics)
                    self.assertFalse(model.visible)

    def test_identical_entities_cannot_share_visual_entries(self):
        for cls, args in [(Obstacle, (0, "wall")), (Coin, (0, -65))]:
            first, second = cls(*args), cls(*args)
            cache = {first: "old visual", second: "new visual"}
            self.assertEqual(len(cache), 2)
            del cache[first]
            self.assertEqual(cache[second], "new visual")


if __name__ == "__main__":
    unittest.main()
