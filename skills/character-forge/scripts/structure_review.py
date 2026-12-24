"""Independent checks on corresponding samples from reopened DCC scenes (world mm, Z up)."""
import argparse
import hashlib
import json
import math
import re
from itertools import combinations
from pathlib import Path

import numpy as np
from shape_guard import rigid, rigid_transform

# Limits are project decisions, frozen before fitting. All listed metrics are mandatory.
METRICS = {
    "rigid": ("p95_mm", "peak_mm"),
    "pivot": ("separation_mm",),
    "limb": ("length_change_pct", "width_change_pct", "center_shift_mm", "twist_step_deg"),
    "free_span": ("length_change_pct", "root_shift_mm", "rise_mm", "kink_deg"),
    "hem": ("penetration_mm", "float_p95_mm"),
    "contacts": ("intersecting_pairs",),
}


def require(test, message):
    if not test:
        raise ValueError(message)


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load(path):
    return json.loads(Path(path).read_text("utf-8-sig"))


def validate(spec):
    require(isinstance(spec, dict) and set(spec) == {"base_sha256", "checks"}, "expected frozen base and checks")
    require(re.fullmatch("[0-9a-f]{64}", str(spec["base_sha256"])), "invalid reference hash")
    checks = spec["checks"]
    require(isinstance(checks, dict) and checks, "empty structure plan")
    for name, c in checks.items():
        require(name.strip() and isinstance(c, dict), "invalid check")
        kind = c.get("kind")
        require(kind in METRICS, f"{name}: unknown kind")
        limits = c.get("limits")
        require(isinstance(limits, dict) and set(limits) == set(METRICS[kind]), f"{name}: incomplete limits")
        for k, v in limits.items():
            require(type(v) in (float, int) and math.isfinite(v) and v >= 0, f"{name}: invalid {k}")
        fields = {"kind", "limits"}
        if kind == "pivot":
            fields.update(("limb", "block"))
            for key, expected in (("limb", "limb"), ("block", "rigid")):
                ref = checks.get(c.get(key))
                require(isinstance(ref, dict) and ref.get("kind") == expected, f"{name}: expected {expected} reference")
        elif kind == "contacts":
            parts = c.get("objects")
            require(isinstance(parts, list) and len(parts) >= 2 and
                    all(isinstance(x, str) and x.strip() for x in parts) and
                    len(set(parts)) == len(parts), f"{name}: distinct objects needed")
            require(limits["intersecting_pairs"] == 0, "split intentional seams into separate inspections")
            fields.add("objects")
        else:
            fields.update(("object", "ids"))
            require(isinstance(c.get("object"), str) and c["object"].strip(), f"{name}: missing object")
            ids = np.asarray(c.get("ids"), dtype=object)
            ndim = 2 if kind == "limb" else 1
            require(ids.ndim == ndim and min(ids.shape) >= (4 if kind == "rigid" else 3)
                    and all(type(i) is int and i >= 0 for i in ids.flat)
                    and len(set(ids.flat)) == ids.size, f"{name}: need distinct ordered vertex IDs")
            if kind == "hem":
                fields.add("floor_z_mm")
                z = c.get("floor_z_mm")
                require(type(z) in (int, float) and math.isfinite(z), f"{name}: floor level needed")
        require(set(c) == fields, f"{name}: unexpected or missing fields")


def selection(checks):
    """Limits are in the ledger. Sampling geometry must match even before limits are set."""
    data = {name: {k: v for k, v in c.items() if k != "limits"} for name, c in checks.items()
            if c["kind"] != "pivot"}
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def limb(points):
    # Paired landmarks around rings. Compare each ring in a frame carried by the
    # bone axis. In-plane roll of a whole rigidly posed limb cancels between rings.
    center = points.mean(axis=1)
    axis = center[-1] - center[0]
    length = np.linalg.norm(axis)
    require(length > 1e-6, "collapsed limb")
    axis /= length
    u = (center - center[0]) @ axis
    require(np.all(np.diff(u) > 1e-6), "folded or unordered limb")
    radial = points - center[:, None]
    radial -= (radial @ axis)[..., None] * axis
    x = radial[0, 0]
    require(np.linalg.norm(x) > 1e-6, "ambiguous first landmark")
    x = x / np.linalg.norm(x)
    y = np.cross(axis, x)
    plane = np.stack((x, y), axis=1)
    cross = radial @ plane
    radii = np.linalg.svd(cross, compute_uv=False)
    require(radii.min() > 1e-6, "collapsed cross section")
    offset = (center - center[0]) @ plane
    return length, radii, offset, cross[:, :, 0] + 1j * cross[:, :, 1], u / length


def compare_limb(base, new):
    a, b = limb(base), limb(new)
    products = (b[3] * a[3].conj()).sum(axis=1)
    denominator = np.linalg.norm(b[3], axis=1) * np.linalg.norm(a[3], axis=1)
    require(np.all(np.abs(products) > 1e-5 * denominator), "ambiguous landmark correspondence")
    turn = np.degrees(np.angle(products[1:] * products[:-1].conj()))
    return dict(length_change_pct=100 * abs(b[0] / a[0] - 1),
                width_change_pct=100 * np.max(abs(b[1] / a[1] - 1)),
                center_shift_mm=np.linalg.norm(np.column_stack((b[2]-a[2], (b[4]-a[4])*b[0])), axis=1).max(),
                twist_step_deg=np.max(abs(turn)))


def span(points):
    segments = np.diff(points, axis=0)
    lengths = np.linalg.norm(segments, axis=1)
    require(lengths.min() > 1e-6, "zero-length segment")
    directions = segments / lengths[:, None]
    cos = (directions[:-1] * directions[1:]).sum(axis=1)
    heights = points[:, 2]
    return lengths.sum(), np.max(heights - np.minimum.accumulate(heights)), np.degrees(np.arccos(cos.clip(-1, 1))).max()


def measure(c, before, after):
    kind = c["kind"]
    if kind == "contacts":
        expected = set(combinations(sorted(c["objects"]), 2))
        for rows in (before, after):
            require(isinstance(rows, list), "missing contact table")
            seen = {}
            for a, b, count in rows:
                pair = tuple(sorted((a, b)))
                require(pair not in seen and type(count) is int and count >= 0, "invalid pair or count")
                seen[pair] = count
            require(seen.keys() == expected, "contact table must include all pairs, including zeros")
        return dict(intersecting_pairs=sum(n > 0 for n in seen.values()))
    a, b = np.asarray(before), np.asarray(after)
    for p in (a, b):
        require(p.shape == np.shape(c["ids"]) + (3,) and p.dtype.kind in "iuf"
                and np.isfinite(p).all(), "invalid coordinate array")
    a, b = a.astype(float), b.astype(float)
    if kind == "rigid":
        r = rigid(a, b)
        return dict(p95_mm=r["p95"], peak_mm=r["peak"])
    if kind == "limb":
        return compare_limb(a, b)
    if kind == "free_span":
        old, new = span(a), span(b)
        return dict(length_change_pct=100 * abs(new[0] / old[0] - 1),
                    root_shift_mm=np.linalg.norm(b[0] - a[0]), rise_mm=new[1], kink_deg=new[2])
    if kind == "hem":
        dz = b[:, 2] - c["floor_z_mm"]
        return dict(penetration_mm=max(0., -dz.min()), float_p95_mm=max(0., np.percentile(dz, 95)))
    raise ValueError("unsupported measurement")


def pivot(c, before, after):
    """Predict the joint center from the distal block, compare with the proximal end ring."""
    ring, block = c["limb"], c["block"]
    matrix, translation = rigid_transform(before[block], after[block])
    expected = np.mean(before[ring][-1], axis=0) @ matrix + translation
    return dict(separation_mm=np.linalg.norm(expected - np.mean(after[ring][-1], axis=0)))


def assess(spec, base, current, model_hash):
    validate(spec)
    checks = spec["checks"]
    for sample in (base, current):
        require(sample["unit"] == "mm_Zup" and sample["selection"] == selection(checks), "wrong sample set or unit")
        require(re.fullmatch("[0-9a-f]{64}", str(sample["model_sha256"])), "missing model hash")
        require(sample["samples"].keys() == {n for n,c in checks.items() if c["kind"] != "pivot"},
                "missing or extra structure samples")
    require(current["model_sha256"] == model_hash, "sampled a different model")
    require(base["topology"] == current["topology"] and set(base["topology"]) ==
            {c["object"] for c in checks.values() if "object" in c}, "vertex correspondence changed")
    require(all(re.fullmatch("[0-9a-f]{64}", str(h)) for h in current["topology"].values()), "invalid topology digest")
    values, failed = {}, []
    for name, c in checks.items():
        if c["kind"] == "pivot":
            metrics = pivot(c, base["samples"], current["samples"])
        else:
            metrics = measure(c, base["samples"][name], current["samples"][name])
        values[name] = {k: float(v) for k, v in metrics.items()}
        for k, v in values[name].items():
            require(math.isfinite(v), "invalid derived value")
            if v > c["limits"][k] + 1e-9:
                failed.append(f"{name}.{k}")
    return dict(failed=failed, values=values, model_sha256=model_hash)


def review(spec, base_file, sample_file, model_hash):
    validate(spec)
    require(sha256(base_file) == spec["base_sha256"], "reference samples changed")
    return assess(spec, load(base_file), load(sample_file), model_hash)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "base", "sample", "model"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = review(load(args.plan)["structure"], args.base, args.sample, sha256(args.model))
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    raise SystemExit(2 if result["failed"] else 0)
