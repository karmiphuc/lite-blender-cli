"""Private Blender-side worker for lite-blender-cli."""
import json
import sys

import bpy

scratch = sys.argv[-1] == "scratch"
scene = bpy.context.scene
parts = []
points = [(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]
faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1),
         (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def sample_objects(names, frames):
    if (not isinstance(names, list) or not 1 <= len(names) <= 64
            or not all(isinstance(n, str) and n for n in names)):
        raise ValueError("Expected 1 to 64 object names")
    if (not isinstance(frames, list) or not 1 <= len(frames) <= 2048
            or not all(type(f) is int and scene.frame_start <= f <= scene.frame_end
                       for f in frames)):
        raise ValueError("Expected 1 to 2048 integer frames in the scene range")
    return [scene.objects[name] for name in names]


def heights(names, frames):
    objects = sample_objects(names, frames)
    rows = []
    for frame in frames:
        scene.frame_set(frame)
        rows.append([scene.frame_current] + [
            round(o.matrix_world.translation.z, 5) for o in objects])
    return rows


def positions(names, frames, relative_to=None):
    objects = sample_objects(names, frames)
    if relative_to is not None and (not isinstance(relative_to, str) or not relative_to):
        raise ValueError("Expected a nonempty reference object name")
    reference = scene.objects[relative_to] if relative_to is not None else None
    rows = []
    for frame in frames:
        scene.frame_set(frame)
        origins = [o.matrix_world.translation for o in objects]
        if reference is not None:
            try:
                inverse = reference.matrix_world.inverted()
            except ValueError as exc:
                raise ValueError(
                    f"Cannot invert {relative_to!r} at frame {frame}") from exc
            origins = [inverse @ p for p in origins]
        rows.append([scene.frame_current] + [
            [round(value, 5) for value in p] for p in origins])
    return rows


def boxes(count):
    if parts or type(count) is not int or not 1 <= count <= 4096:
        raise ValueError("Clear existing boxes first and specify 1 to 4096 boxes")
    mesh = bpy.data.meshes.new("tile0")
    mesh.from_pydata(points, [], faces)
    for i in range(count):
        name = f"tile{i}"
        data = mesh.copy() if i else mesh
        data.name = name
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = (i * 2, 0, 0)
        parts.append(obj)
    bpy.context.view_layer.update()
    return {"count": len(parts), "end": parts[-1].matrix_world.translation.x}


def dispatch(request):
    op = request.pop("op")
    if op == "heights":
        return heights(**request)
    if op == "positions":
        return positions(**request)
    if op == "scene" and not request:
        return {"total": len(bpy.data.objects), "last": scene.frame_end}
    if scratch:
        if op == "boxes":
            return boxes(**request)
        if op == "inspect_boxes" and not request:
            return [[o.name, list(o.location), len(o.data.vertices),
                     len(o.data.polygons), o.data.users] for o in parts]
        if op == "clear_boxes" and not request:
            while parts:
                obj = parts.pop()
                mesh = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                bpy.data.meshes.remove(mesh)
            return len(parts)
    raise ValueError("Operation unavailable in this session")


def send(**reply):
    print("BPY_DIRECT " + json.dumps(reply, allow_nan=False), flush=True)


send(result={"version": bpy.app.version_string})
for line in sys.stdin:
    try:
        send(result=dispatch(json.loads(line)))
    except Exception as exc:
        send(error=str(exc))
