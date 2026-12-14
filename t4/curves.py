"""Turn the T4 tables into the curve and gate files the runtime reads.

<out>/<practice>/<family>/<variable>.json  one curve: from the papers' class tables when they have them,
                                           else score 0 at a hard limit and 1 across the optimum,
                                           or, with hard limits and no optimum, 1 up to the limits
<out>/<practice>/<family>/gates.json       allowed / ruled-out classes, and the host and legal rules
                                           from t4/expert_rules.csv

An approved override (t4/expert_rules.csv, Pete's rules in suitability/overrides/candidates/) becomes ordinary
curve files too: one limiting curve per input it scores, with its screens as hard limits. An override whose
score is a ready-made index (the mangrove restoration index) is the family's whole score: it gets no other curve
or gate.

Limits withheld in t4/expert_rules.csv are never set, and a withheld row's class tables make no curve.
A row with limits a person set by hand (kind "adjust") is drawn from its limits, not the class tables.
A variable withheld as a whole gets no curve and no gate.

Run from the evidence repo root, after t4/build.py: python3 t4/curves.py [out folder]
The out folder defaults to t4/curves.
"""
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

from units import converter

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "curves"


def read(name):
    return list(csv.DictReader(open(HERE / name)))


def num(text):
    """A limit as a number. Blank (nobody said) and "none" (no limit) both leave that side open."""
    return None if text in ("", "none") else float(text)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


# class labels, worst to best. A table's classes are spread evenly: best is 1, an unsuitable class is 0.
RANK = {"very low": 1, "very poor": 1, "s4": 1, "less suitable": 1.5, "marginally suitable": 2, "marginal": 2,
        "low": 2, "poor": 2, "s3": 2, "moderately suitable": 3, "moderate": 3, "medium": 3, "s2": 3, "high": 4,
        "good": 4, "suitable": 4, "strong": 4, "very high": 5, "very good": 5, "very strong": 5,
        "highly suitable": 5, "optimally suitable": 5, "most suitable": 5, "s1": 5,
        "not suitable": 0, "unsuitable": 0, "excluded": 0, "s5": 0}
NUMBER = r"-?\d+(?:\.\d+)?"
RANGE = re.compile(rf"[<>≤≥]?=?\s*(?P<a>{NUMBER})(?:\s*[-–]\s*(?P<b>{NUMBER}))?\s*\D*")


def rank(label):
    """A label's place in its table: a known word, or a bare number (higher read as better). None if neither."""
    label = re.sub(r"\(.*?\)", "", label).strip().lower()
    if re.fullmatch(NUMBER, label):
        return float(label)
    if label == "n":
        return 0
    words = [w for w in sorted(RANK, key=len, reverse=True) if re.search(rf"\b{w}\b", label)]
    return RANK[words[0]] if words and "given" not in label else None


def class_points(text):
    """A class table as (x, score) points: the middle of each class, or its bound when open-ended.

    None when any class cannot be read, so a half-read table never makes a curve.
    """
    classes = []
    for entry in text.split(";"):
        span, _, label = entry.rpartition("=")
        if span.strip() == "N":  # a class the paper names but gives no range for
            continue
        for part in span.split(" or "):  # "7.2-7.4 or 4.6-5.5" is one class in two places
            m = RANGE.fullmatch(part.strip())
            if not m or rank(label) is None:
                return None
            a, b = float(m["a"]), float(m["b"] or m["a"])
            classes.append((round((a + b) / 2, 6), rank(label)))
    xs = [x for x, _ in classes]
    suitable = sorted({r for _, r in classes if r > 0})
    if len(set(xs)) < len(xs) or len({r for _, r in classes}) < 2:
        return None
    return sorted((x, (suitable.index(r) + 1) / len(suitable) if r else 0.0) for x, r in classes)


def at(points, x):
    """Score at x: straight lines between points, flat beyond the first and last."""
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[0][1] if x < points[0][0] else points[-1][1]


def class_shape(papers, lo, hi):
    """One curve from several papers' class tables, with how far the papers disagree.

    The score runs down to 0 at each hard limit, so the limits are part of the curve.
    """
    xs = sorted({x for p in papers.values() for points in p["tables"] for x, _ in points})
    # one vote per paper (the mean of its own tables), then the weighted mean across papers
    votes = [([sum(at(t, x) for t in p["tables"]) / len(p["tables"]) for x in xs], p["weight"]) for p in papers.values()]
    total = sum(w for _, w in votes)
    lines = {"score": [round(sum(ys[i] * w for ys, w in votes) / total, 3) for i in range(len(xs))]}
    if len(votes) > 1:
        lines["low"] = [round(min(ys[i] for ys, _ in votes), 3) for i in range(len(xs))]
        lines["high"] = [round(max(ys[i] for ys, _ in votes), 3) for i in range(len(xs))]
    inside = [i for i, x in enumerate(xs) if (lo is None or x > lo) and (hi is None or x < hi)]
    if not inside:
        return None
    # averaging papers that put the best range in different places lowers the peak, so stretch it back to 1
    top = max(lines["score"][i] for i in inside)
    shape = {"x": [xs[i] for i in inside],
             **{key: [min(1.0, round(ys[i] / top, 3)) for i in inside] for key, ys in lines.items()}}
    for key in shape:  # a point at each hard limit, where every line is 0
        start = [] if lo is None else [lo if key == "x" else 0.0]
        end = [] if hi is None else [hi if key == "x" else 0.0]
        shape[key] = start + shape[key] + end
    return shape


def limit_shape(r, lo, hi):
    """Score 0 at a hard limit and 1 across the optimum, or 1 up to the hard limits when there is no optimum
    (valid_range then rules out the land past them). None when the limits are out of order."""
    edge = 1.0 if r["kind"] == "gate" else 0.0
    points = [(lo, edge), (num(r["opt_low"]), 1.0), (num(r["opt_high"]), 1.0), (hi, edge)]
    points = [(x, y) for x, y in points if x is not None]
    # where a hard limit equals the optimum, keep the optimum; valid_range still cuts the score off
    points = [p for p in points if p[1] == 1.0 or all(q[0] != p[0] for q in points if q[1] == 1.0)]
    xs = [x for x, _ in points]
    if "limits out of order" in r["conflict"] or xs != sorted(xs):
        return None
    points = sorted(set(points))
    return {"x": [x for x, _ in points], "score": [y for _, y in points]}


def class_tables():
    """Readable class tables, as {(practice, family, variable, unit): {paper: tables and weight}}, and the unreadable ones."""
    tables = defaultdict(lambda: defaultdict(lambda: {"tables": [], "weight": 0.0}))
    unread = []
    for r in read("trace/thresholds.csv"):
        if r["classes"] and r["claim_scope"] == "practice_technology":
            points = class_points(r["classes"])
            found = converter(r["variable"], r["unit_stated"])
            if points and found:  # the table is in the unit the paper used
                points = [(found[1](x), score) for x, score in points]
            if points:
                paper = tables[r["nbs_id"], r["family"], r["variable"], r["unit"]][r["source_id"]]
                paper["tables"].append(points)
                paper["weight"] = max(paper["weight"], float(r["weight"]))
            else:
                unread.append(f"{r['evidence_id']}: {r['classes']}")
    return tables, unread


def weight_shares():
    """A paper's weight for a variable as a share of that paper's total: {(practice, family, variable): {paper: share}}."""
    by_paper = defaultdict(list)
    for r in read("trace/importance.csv"):
        if r["comparable"] == "yes":
            by_paper[r["nbs_id"], r["family"], r["source_id"]].append(r)
    shares = defaultdict(dict)
    # a paper's weights only compare inside that paper, so each becomes a share of the paper's total
    for (nbs_id, family, paper), rows in by_paper.items():
        total = sum(abs(float(r["weight"])) for r in rows)
        for r in rows:
            shares[nbs_id, family, r["variable"]][paper] = round(abs(float(r["weight"])) / total, 3)
    return shares


def shape_for(r, papers, lo, hi):
    """The curve for one T4 row: from the papers' class tables when they have them, else from its limits."""
    shape = class_shape(papers, lo, hi) if papers else None
    if shape:
        return {**shape, "built_from": "class tables"}
    shape = limit_shape(r, lo, hi) if r["kind"] in ("curve", "gate") else None
    return shape and {**shape, "built_from": "limits"}


def class_gates():
    """Allowed and ruled-out classes, and the expert rules, as gate entries: {(practice, family): [gate]}."""
    classes = defaultdict(lambda: {"yes": [], "no": []})
    for r in read("t4_categories.csv"):
        if r["verdict"] in ("included", "excluded") and r["withheld"] != "all":
            side = "yes" if r["verdict"] == "included" else "no"
            classes[r["nbs_id"], r["family"].split("__")[-1], r["variable"]][side].append(r["category"])
    gates = defaultdict(list)
    for (nbs_id, family, variable), c in classes.items():
        gates[nbs_id, family].append({"name": variable, "variable": variable, "type": "classes", **c})
    for r in read("expert_rules.csv"):  # hand-written rules no paper states as a number: host crops, legal exclusions
        if r["kind"] not in ("withhold", "override"):  # withholds act in build.py; overrides become curves
            rule = {k: v for k, v in r.items() if v and k not in ("nbs_id", "family")}
            gates[r["nbs_id"], r["family"].split("__")[-1]].append({"type": "expert", **rule})
    return gates


def s_curve(kind, x20, x80, start, stop):
    """Points on one of Pete's S-shaped curves (0.2 at x20, 0.8 at x80; log_logistic works in log x), from start to
    stop. Straight lines between them stay within 0.001 of the curve."""
    forward, back = (math.log, math.exp) if kind == "log_logistic" else (float, float)
    lo, hi = forward(x20), forward(x80)

    def score(x):
        return 1 / (1 + math.exp(-2 * math.log(4) * ((forward(x) - lo) / (hi - lo) - 0.5)))

    def x_at(s):
        return back(lo + (hi - lo) * (0.5 + math.log(s / (1 - s)) / (2 * math.log(4))))

    start = x_at(0.001) if start is None else start
    stop = x_at(0.999) if stop is None else min(stop, x_at(0.999))
    a, b = forward(start), forward(stop)
    xs = [back(a + (b - a) * i / 80) for i in range(81)]   # spaced evenly where the curve bends
    return {"x": [float(f"{x:.6g}") for x in xs], "score": [round(score(x), 4) for x in xs]}


SIDES = {"lt": "abs_min", "gt": "abs_max"}  # the screens Pete uses; past the threshold the land is ruled out


def override_curves():
    """Each approved override as curve files, {(practice, family, variable): curve}, and the families an index
    scores whole."""
    curves, whole = {}, set()
    for r in read("expert_rules.csv"):
        if r["kind"] != "override" or r["status"] != "approved":
            continue
        practice, family = r["nbs_id"], r["family"].split("__")[-1]
        rule = json.loads((HERE.parent / "suitability/overrides/candidates" / f"{r['input']}.json").read_text())
        profile = rule["profile"]
        inputs = profile["inputs"]
        common = {"practice": practice, "family": family, "shape": "linear", "built_from": "override",
                  "override": rule["id"], "approval": r["basis"], "weight": None, "papers": []}
        if profile["type"] == "precomputed_unit_index":   # the score is the index itself
            spec = inputs[profile["score_input"]]
            new = {spec["variable"]: {**common, "variable": spec["variable"], "unit": spec["unit"],
                                      "x": [0.0, 1.0], "score": [0.0, 1.0], "valid_range": [None, None],
                                      "limiting": False}}
            whole.add((practice, family))
        elif profile["type"] == "composite_scoping":
            new = composite_curves(profile, common)
        else:
            raise SystemExit(f"{rule['id']}: profile type {profile['type']!r} has no curve form")
        for variable, curve in new.items():
            if (practice, family, variable) in curves:
                raise SystemExit(f"{practice}/{family}/{variable}: two overrides score it")
            curves[practice, family, variable] = curve
    return curves, whole


def composite_curves(profile, common):
    """A composite rule's curves. Its score is the lowest of its S-curves, which is what limiting curves do."""
    leaves = []

    def walk(node):
        if node["kind"] == "minimum":
            for child in node["children"]:
                walk(child)
        else:
            leaves.append(node)

    walk(profile["score"])
    limits = {}
    for screen in profile["screens"]:
        if screen["operator"] not in SIDES:
            raise SystemExit(f"screen {screen['id']}: operator {screen['operator']!r} is not a hard limit")
        limits[screen["input"], SIDES[screen["operator"]]] = screen["threshold"]
    season = profile.get("thermal_season")
    curves = {}
    for leaf in leaves:
        spec = profile["inputs"][leaf["input"]]
        low, high = limits.get((leaf["input"], "abs_min")), limits.get((leaf["input"], "abs_max"))
        if spec["variable"] in curves:
            raise SystemExit(f"{spec['variable']}: scored twice in one rule")
        curve = {**common, "variable": spec["variable"], "unit": spec["unit"],
                 **s_curve(leaf["kind"], leaf["x20"], leaf["x80"], low, high or spec["valid_range"][1]),
                 "valid_range": [low if low is not None else "none", high if high is not None else "none"],
                 "limiting": low is not None or high is not None}
        if season and leaf["input"] in (season["mean_output"], season["days_output"]):
            # how the runtime makes this variable from the 12 monthly means
            curve["derived_from"] = {"variable": profile["inputs"][season["input"]]["variable"],
                                     "kind": season["kind"], "threshold": season["threshold"],
                                     "operator": season["operator"], "month_lengths": season["month_lengths"]}
        curves[spec["variable"]] = curve
    return curves


def check():
    """Stop if a withheld variable still scores, or a withheld hard limit is still set, under any unit. Warn about
    a withhold that matches nothing."""
    scoring, hard = set(), set()      # hard: (practice, family, variable, side) with a hard limit set
    for path in OUT.glob("*/*/*.json"):
        data = json.loads(path.read_text())
        for item in data["gates"] if path.name == "gates.json" else [data]:
            key = (data["practice"], data["family"], item.get("variable") or item.get("input"))
            scoring.add(key)
            low, high = item.get("valid_range", [None, None])
            hard |= {(*key, side) for side, v in (("abs_min", low), ("abs_max", high))
                     if v is not None and v != "none"}
    rules = [r for r in read("expert_rules.csv") if r["kind"] == "withhold" and r["status"] == "approved"]
    withheld = {(r["nbs_id"], r["family"].split("__")[-1], r["input"]) for r in rules}
    whole = {(r["nbs_id"], r["family"].split("__")[-1], r["input"]) for r in rules if not r["limits"]}
    if whole & scoring:
        raise SystemExit(f"withheld but still scoring: {sorted(whole & scoring)}")
    sides = {(r["nbs_id"], r["family"].split("__")[-1], r["input"], side) for r in rules
             for side in r["limits"].split() if side.startswith("abs")}
    if sides & hard:
        raise SystemExit(f"withheld hard limit still set: {sorted(sides & hard)}")
    in_t4 = {(r["nbs_id"], r["family"].split("__")[-1], r["variable"]) for r in read("t4.csv") + read("t4_categories.csv")}
    for key in sorted(withheld - in_t4):
        print("withheld, and T4 has no row for it yet:", *key)


def main():
    for old in OUT.glob("*/*/*.json"):  # so a curve or gate file that is no longer built does not stay behind
        old.unlink()
    tables, unread = class_tables()
    shares = weight_shares()
    paper_of = {r["evidence_id"]: r["source_id"] for r in read("trace/thresholds.csv")}
    gates = class_gates()
    overridden, whole = override_curves()
    seen, skipped, n_curves, n_unknown = set(), [], 0, 0
    # the row with the most sources gets the plain file name when a variable comes in two units
    for r in sorted(read("t4.csv"), key=lambda r: -int(r["n_sources"])):
        if r["withheld"] == "all":
            continue
        family = r["family"].split("__")[-1]
        if (r["nbs_id"], family) in whole:
            skipped.append(f"{r['family']} {r['variable']} ({r['unit']}): an index override scores the family")
            continue
        if (r["nbs_id"], family, r["variable"]) in overridden:
            skipped.append(f"{r['family']} {r['variable']} ({r['unit']}): an override scores it")
            continue
        lo, hi = num(r["abs_min"]), num(r["abs_max"])
        # regional class tables need a basis for use across the whole family, so a withheld row does not use them
        # and limits set by hand replace them
        papers = None if r["withheld"] or r["adjusted"] else tables.get((r["nbs_id"], r["family"], r["variable"], r["unit"]))
        shape = shape_for(r, papers, lo, hi)
        if not shape:
            if r["kind"] in ("curve", "gate"):
                skipped.append(f"{r['family']} {r['variable']} ({r['unit']}): limits out of order")
            continue  # a seen range or "no limit" gives nothing to score
        name = r["variable"]
        if (r["nbs_id"], family, name) in seen:
            name += "__" + re.sub(r"\W+", "_", r["unit"]).strip("_")
        seen.add((r["nbs_id"], family, r["variable"]))
        share = shares.get((r["nbs_id"], r["family"], r["variable"]), {})
        write(OUT / r["nbs_id"] / family / f"{name}.json", {
            "practice": r["nbs_id"], "family": family, "variable": r["variable"], "unit": r["unit"],
            "shape": "linear",  # straight lines between points, flat beyond the first and last
            **shape,
            # no score outside it. "none": no limit on that side. null: nobody said, so the score is held flat there
            "valid_range": ["none" if r[s] == "none" else num(r[s]) for s in ("abs_min", "abs_max")],
            # true: land outside valid_range is ruled out, whatever the other curves score
            "limiting": lo is not None or hi is not None,
            # mean share of a paper's total weight given to this variable; null when no paper weights it
            "weight": round(sum(share.values()) / len(share), 3) if share else None,
            "pct_of_papers": int(r["pct_of_papers"]),  # share of the practice's papers that report this variable
            "papers": sorted({paper_of[e] for e in r["evidence_ids"].split()}),
        })
        n_curves += 1
        n_unknown += "" in (r["abs_min"], r["abs_max"])

    for (nbs_id, family), items in sorted(gates.items()):
        if (nbs_id, family) in whole:
            continue
        write(OUT / nbs_id / family / "gates.json",
              {"practice": nbs_id, "family": family, "gates": sorted(items, key=lambda g: (g["type"], g["name"]))})

    for (practice, family, variable), curve in sorted(overridden.items()):
        write(OUT / practice / family / f"{variable}.json", curve)
    check()
    print(f"{n_curves} curves, {len(overridden)} override curves and {len(gates)} gate files written to {OUT}")
    print(f"{n_unknown} curves have a side where nobody states a limit; the score is held flat there")
    print("\n".join(["skipped:"] + skipped) if skipped else "nothing skipped")
    print("\n".join([f"{len(unread)} class tables could not be read, so those claims use their limits only:"] + unread))


if __name__ == "__main__":
    main()
