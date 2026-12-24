"""Audit rectangular hair card grids from CSV. Optional contact data is per card."""
import argparse
import csv
import json
import math
from pathlib import Path


def audit(path, budget, extras):
    if budget <= 0 or extras < 0:
        raise ValueError("expected budget > 0 and extras >= 0")
    layers = {name: dict(cards=0, triangles=0) for name in ("Inner", "Middle", "Outer")}
    ids, risks = set(), []
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f, strict=True)
        cols = rows.fieldnames or []
        if len(cols) != len(set(cols)) or not {"id", "layer", "rows", "columns", "triangles"} <= set(cols):
            raise ValueError("expected unique headers including id,layer,rows,columns,triangles")
        for row in rows:
            if None in row or None in row.values():
                raise ValueError(f"line {rows.line_num}: inconsistent field count")
            key, layer = row["id"].strip(), row["layer"].strip()
            if not key or key in ids or layer not in layers:
                raise ValueError(f"line {rows.line_num}: missing/duplicate id or unknown layer")
            ids.add(key)
            r, c, t = (int(row[k]) for k in ("rows", "columns", "triangles"))
            if min(r, c) < 2 or 2 * (r - 1) * (c - 1) != t:
                raise ValueError(f"card {key}: invalid grid or triangle count")
            layers[layer]["cards"] += 1
            layers[layer]["triangles"] += t
            if "weighted_mm" in row:
                w = float(row["weighted_mm"])
                if not math.isfinite(w) or w < 0:
                    raise ValueError(f"card {key}: invalid weighted_mm")
                if w:
                    risks.append(dict(id=key, layer=layer, weighted_mm=w))
    if not ids:
        raise ValueError("empty card list")
    total = sum(group["triangles"] for group in layers.values()) + extras
    result = dict(layers=layers, cards=len(ids), extras=extras, total=total,
                  budget=budget, remaining=budget-total, within_budget=total <= budget)
    if "weighted_mm" in cols:
        # Each segment contributes to both card IDs in the full manifest.
        result["pair_weighted_mm"] = round(math.fsum(r["weighted_mm"] for r in risks) / 2, 4)
        result["inspect_first"] = sorted(risks, key=lambda r: -r["weighted_mm"])[:10]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--budget", required=True, type=int)
    parser.add_argument("--extras", required=True, type=int, help="triangles outside CSV, e.g. pins")
    args = parser.parse_args()
    try:
        data = audit(args.csv, args.budget, args.extras)
    except (ValueError, OSError, csv.Error, OverflowError) as error:
        parser.error(str(error))
    print(json.dumps(data, indent=2, allow_nan=False))
    raise SystemExit(0 if data["within_budget"] else 1)
