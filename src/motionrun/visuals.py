"""Build dynamic geometry without exposing partially assembled obstacles."""


def create_obstacle(obstacle, graphics):
    origin = graphics.vector(obstacle.lane * 3, 0, obstacle.z)

    def box(position, size, tint):
        return graphics.box(pos=origin + graphics.vector(*position),
                            size=graphics.vector(*size), color=graphics.vector(*tint), visible=False)

    gold = (0.97, 0.72, 0.29)
    if obstacle.kind == "wall":
        parts = [box((0, 2.25, 0), (2.2, 4.5, 1), (0.53, 0.29, 0.23)),
                 box((0, 4.35, 0), (2.25, 0.25, 1.05), gold),
                 box((0, 2.3, 0.52), (0.22, 2.4, 0.05), gold)]
    elif obstacle.kind == "hurdle":
        parts = [box((0, 0.425, 0), (2.2, 0.85, 1), (0.76, 0.42, 0.18)),
                 box((0, 0.78, 0), (2.22, 0.14, 1.02), gold),
                 graphics.cone(pos=origin + graphics.vector(0, 0.33, 0.53),
                               axis=graphics.vector(0, 0.37, 0), radius=0.17,
                               color=graphics.vector(1, 0.94, 0.77), visible=False)]
    else:
        parts = [box((0, 2.825, 0), (2.2, 3.35, 1), (0.16, 0.43, 0.43)),
                 box((0, 1.25, 0.52), (2.2, 0.18, 0.06), (0.16, 0.68, 0.64)),
                 box((-1.23, 2.25, 0), (0.2, 4.5, 1), (0.46, 0.42, 0.34)),
                 box((1.23, 2.25, 0), (0.2, 4.5, 1), (0.46, 0.42, 0.34))]
    # VPython flushes and waits during compound(): neither the pieces nor
    # the assembled mesh may be visible until its position is synchronized.
    return graphics.compound(parts, origin=origin, visible=False)


class VisualPool:
    """Reuse hidden meshes instead of accumulating discarded browser objects."""

    def __init__(self, factory, kind=lambda obj: obj.kind):
        self.factory, self.kind = factory, kind
        self.active, self.spare = {}, {}

    def sync(self, objects, position):
        live = set(objects)
        for obj in self.active.keys() - live:
            model = self.active.pop(obj)
            model.visible = False
            self.spare.setdefault(self.kind(obj), []).append(model)
        for obj in objects:
            if obj not in self.active:
                pool = self.spare.get(self.kind(obj), [])
                model = pool.pop() if pool else self.factory(obj)
                position(obj, model)
                model.visible = True
                self.active[obj] = model
            else:
                position(obj, self.active[obj])


def set_changed(obj, **attributes):
    """Avoid sending unchanged UI and shape properties to the browser."""
    for name, value in attributes.items():
        if getattr(obj, name) != value:
            setattr(obj, name, value)
