"""Blender background sampler. Reopen each saved file before running this script."""
import hashlib
import json
import sys
from itertools import combinations
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from structure_review import load, require, selection, sha256, validate


def capture(checks):
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    mm = scene.unit_settings.scale_length * 1000
    topology, samples, cache, trees = {}, {}, {}, {}

    def geometry(name):
        if name not in cache:
            obj = bpy.context.view_layer.objects.get(name)
            require(obj is not None and obj.type in ("MESH", "CURVES"), "missing mesh or curves: " + name)
            ob = obj.evaluated_get(graph)
            data = ob.data
            if ob.type == "MESH":
                vertices, attr = data.vertices, "co"
                indices = np.empty(len(data.loops), dtype=np.int32)
                data.loops.foreach_get("vertex_index", indices)
                breaks = np.empty(len(data.polygons), dtype=np.int32)
                data.polygons.foreach_get("loop_start", breaks)
            else:
                vertices, attr = data.attributes["position"].data, "vector"
                indices = np.empty(0, dtype=np.int32)
                breaks = np.array([x.first_point_index for x in data.curves], dtype=np.int32)
            require(len(vertices) > 0, "empty " + name)
            v = np.empty(len(vertices)*3, "f")
            vertices.foreach_get(attr, v)
            matrix = np.asarray(ob.matrix_world)
            xyz = (v.reshape(-1, 3) @ matrix[:3, :3].T + matrix[:3, 3]) * mm
            require(np.isfinite(xyz).all(), "invalid world coordinates")
            header = f"{ob.type}/{len(vertices)}/{len(indices)}/{len(breaks)}".encode()
            h = hashlib.sha256(header + indices.tobytes() + breaks.tobytes()).hexdigest()
            cache[name] = xyz, ob, h
        return cache[name]

    def tree(name):
        if name not in trees:
            v, ob, _ = geometry(name)
            require(ob.type == "MESH" and len(ob.data.polygons), "contact requires mesh faces: " + name)
            ob.data.calc_loop_triangles()
            triangles = [tuple(t.vertices) for t in ob.data.loop_triangles]
            trees[name] = BVHTree.FromPolygons(v.tolist(), triangles, all_triangles=True)
        return trees[name]

    for key, c in checks.items():
        if c["kind"] == "pivot":
            continue
        if c["kind"] == "contacts":
            samples[key] = [[a, b, len(tree(a).overlap(tree(b)))]
                            for a, b in combinations(sorted(c["objects"]), 2)]
        else:
            name = c["object"]
            xyz, ob, topology[name] = geometry(name)
            ids = np.asarray(c["ids"])
            require(ids.max() < len(xyz), "sample index outside " + name)
            if ob.type == "CURVES":
                require(c["kind"] == "free_span" and (np.diff(ids) > 0).all(), "expected ordered strand points")
                index = next((i for i,t in enumerate(ob.data.curves)
                              if t.first_point_index <= ids[0] and ids[-1] < t.first_point_index + t.points_length), None)
                require(index is not None, "points cross strands")
                cyclic = ob.data.attributes.get("cyclic")
                require(cyclic is None or not cyclic.data[index].value, "closed strand is not a free span")
            samples[key] = xyz[ids].tolist()
    return dict(unit="mm_Zup", model_sha256=sha256(bpy.data.filepath), frame=scene.frame_current,
                scene=scene.name, selection=selection(checks), topology=topology, samples=samples)


if __name__ == "__main__":
    plan, dest = map(Path, sys.argv[sys.argv.index("--")+1:])
    spec = load(plan)["structure"]
    validate(spec)
    result = capture(spec["checks"])
    with dest.open("x", encoding="utf8") as stream:
        json.dump(result, stream, ensure_ascii=False, allow_nan=False)
    print("Samples", list(result["samples"]), "SHA256", sha256(dest))
