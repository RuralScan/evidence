"""Turn the T4 tables into the curve files the runtime reads.

curves/<practice>/<family>/<variable>.json   one curve: from the papers' class tables when they have them,
                                             else score 0 at a hard limit and 1 across the optimum,
                                             or, with hard limits and no optimum, 1 up to the limits
curves/<practice>/<family>/land_cover.json  a curve over land-cover classes: 1 where the papers include
                                             the class, else 0 (see class_curves)

A curve keeps T4's unit; the runtime converts its data to it, and leaves out a variable it has no data or role
for.
Each file holds what the runtime reads plus a one-line `source`; which papers, and which numbers an AI read or
wrote, is said there. The rest stays in trace/.

An approved override (expert_rules.csv, Pete's rules in suitability/overrides/candidates/) becomes ordinary
curve files too: one limiting curve per input it scores, with its screens as hard limits. An override whose
score is a ready-made index (the mangrove restoration index) is the family's whole score: it gets no other curve.

An approved host or legal rule (expert_rules.csv) becomes a flat curve on a yes/no layer whose valid_range rules
out the land where the rule fails: no host crop, no grazing, a verified legal exclusion.

Limits withheld in expert_rules.csv are never set, and a withheld row's class tables make no curve.
A row with limits a person set by hand (kind "adjust") is drawn from its limits, not the class tables.
A variable withheld as a whole gets no curve.
A curve that would score 1 everywhere with no hard limit is not written: it neither ranks nor rules out land,
so the build lists it as a gap.

Run from the evidence repo root, after tables.py: python3 runtime_inputs/t4/curves.py (runtime_inputs/build.py
runs it)
"""
import csv
import json
import math
import re
from collections import defaultdict
from itertools import pairwise
from pathlib import Path

from units import converter

HERE = Path(__file__).resolve().parent
OUT = HERE / "curves"
AI = "AI-written, not reviewed"
# category variables written as curves over a standard class scheme: variable -> (unit, class codes).
# Add one here, with its terms in category_classes.csv, to ship it too (soil texture: the 12 USDA classes)
CLASS_SCHEMES = {
    "land_cover": ("ESA WorldCover class", (10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100)),
    # 1 excessively, 2 somewhat excessively, 3 well, 4 moderately well, 5 imperfectly, 6 poorly, 7 very poorly drained
    "soil_drainage": ("FAO drainage class", (1, 2, 3, 4, 5, 6, 7)),
}


def read(name):
    return list(csv.DictReader(open(HERE / name, newline="")))


def num(text):
    """A limit as a number. Blank (nobody said) and "none" (no limit) both leave that side open."""
    return None if text in ("", "none") else float(text)


def write(path, data):
    """One field per line, so a person can read and edit the file; a list stays on its line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in data.items()]
    path.write_text("{\n" + ",\n".join(lines) + "\n}\n")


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
    for (x0, y0), (x1, y1) in pairwise(points):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[0][1] if x < points[0][0] else points[-1][1]


def class_shape(papers, lo, hi):
    """One curve from several papers' class tables.

    The score runs down to 0 at each hard limit, so the limits are part of the curve.
    """
    xs = sorted({x for p in papers.values() for points in p["tables"] for x, _ in points})
    # one vote per paper (the mean of its own tables), then the weighted mean across papers
    votes = [([sum(at(t, x) for t in p["tables"]) / len(p["tables"]) for x in xs], p["weight"]) for p in papers.values()]
    total = sum(w for _, w in votes)
    score = [round(sum(ys[i] * w for ys, w in votes) / total, 3) for i in range(len(xs))]
    inside = [i for i, x in enumerate(xs) if (lo is None or x > lo) and (hi is None or x < hi)]
    if not inside:
        return None
    # averaging papers that put the best range in different places lowers the peak, so stretch it back to 1
    top = max(score[i] for i in inside)
    x, score = [xs[i] for i in inside], [min(1.0, round(score[i] / top, 3)) for i in inside]
    # a point at each hard limit, where the score is 0
    if lo is not None:
        x, score = [lo, *x], [0.0, *score]
    if hi is not None:
        x, score = [*x, hi], [*score, 0.0]
    return {"x": x, "score": score}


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
        rule = json.loads((HERE.parents[1] / "suitability/overrides/candidates" / f"{r['input']}.json").read_text())
        profile = rule["profile"]
        inputs = profile["inputs"]
        common = {"practice": practice, "family": family, "built_from": "override",
                  "override": rule["id"], "approval": r["basis"], "weight": None, "papers": []}
        if profile["type"] == "precomputed_unit_index":   # the score is the index itself
            spec = inputs[profile["score_input"]]
            new = {spec["variable"]: {**common, "variable": spec["variable"], "unit": spec["unit"],
                                      "x": [0.0, 1.0], "score": [0.0, 1.0], "valid_range": [None, None]}}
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
    curves = {}
    for leaf in leaves:
        spec = profile["inputs"][leaf["input"]]
        low, high = limits.get((leaf["input"], "abs_min")), limits.get((leaf["input"], "abs_max"))
        if spec["variable"] in curves:
            raise SystemExit(f"{spec['variable']}: scored twice in one rule")
        curve = {**common, "variable": spec["variable"], "unit": spec["unit"],
                 **s_curve(leaf["kind"], leaf["x20"], leaf["x80"], low, high or spec["valid_range"][1]),
                 "valid_range": [low if low is not None else "none", high if high is not None else "none"]}
        season = profile.get("thermal_season")
        if season and leaf["input"] in (season["mean_output"], season["days_output"]):
            # the runtime makes this variable from the 12 monthly means, and must make it the same way
            curve["derived_from"] = {"variable": profile["inputs"][season["input"]]["variable"],
                                     "kind": season["kind"], "threshold": season["threshold"],
                                     "operator": season["operator"], "month_lengths": season["month_lengths"]}
        curves[spec["variable"]] = curve
    return curves


def gate_curves():
    """Each approved host or legal rule in expert_rules.csv as a flat curve on a yes/no layer, with its source.

    The layer is 1 where the rule's condition holds ("coffee_host_fraction > 0", "grazing_system_present") and 0
    where it does not. A rule that must hold rules out 0; a legal exclusion, which must not hold, rules out 1.
    Rules in one `any_of` group share a layer that is 1 where any of them holds: any one host crop is enough.
    """
    groups = defaultdict(list)
    for r in read("expert_rules.csv"):
        if r["kind"] in ("host_gate", "legal_exclusion") and r["status"] == "approved":
            groups[r["nbs_id"], r["family"].split("__")[-1], r["any_of"] or r["name"]].append(r)
    curves = []
    for (practice, family, variable), rules in groups.items():
        tests = {r["passes_when"] for r in rules}
        if not (tests <= {"true", "> 0"} or tests == {"false"}):
            raise SystemExit(f"{practice}/{family}/{variable}: passes_when must be true or > 0 (must hold), "
                             f"or false (must not hold), not both in one layer")
        holds = tests != {"false"}
        condition = " or ".join(r["input"] + ("" if r["passes_when"] in ("true", "false") else f" {r['passes_when']}")
                                for r in rules)
        basis = " ".join(dict.fromkeys(r["basis"] for r in rules))
        curve = {"practice": practice, "family": family, "variable": variable, "unit": "yes/no", "built_from": "gate",
                 "x": [1.0 if holds else 0.0], "score": [1.0],
                 "valid_range": [1.0, "none"] if holds else ["none", 0.0], "weight": None}
        curves.append((curve, f"Expert rule; the layer is 1 where {condition}, else 0. {basis}"))
    return curves


def check(curves):
    """Stop if a withheld variable still scores, or a withheld hard limit is still set, under any unit. Warn about
    a withhold that matches nothing."""
    scoring = {(c["practice"], c["family"], c["variable"]) for c in curves}
    hard = {(c["practice"], c["family"], c["variable"], side) for c in curves
            for side, v in zip(("abs_min", "abs_max"), c["valid_range"]) if v not in (None, "none")}
    rules = [r for r in read("expert_rules.csv") if r["kind"] == "withhold" and r["status"] == "approved"]
    withheld = {(r["nbs_id"], r["family"].split("__")[-1], r["input"]) for r in rules}
    whole = {(r["nbs_id"], r["family"].split("__")[-1], r["input"]) for r in rules if not r["limits"]}
    if whole & scoring:
        raise SystemExit(f"withheld but still scoring: {sorted(whole & scoring)}")
    sides = {(r["nbs_id"], r["family"].split("__")[-1], r["input"], side) for r in rules
             for side in r["limits"].split() if side.startswith("abs")}
    if sides & hard:
        raise SystemExit(f"withheld hard limit still set: {sorted(sides & hard)}")
    in_t4 = {(r["nbs_id"], r["family"].split("__")[-1], r["variable"])
             for r in read("trace/t4.csv") + read("trace/t4_categories.csv")}
    for key in sorted(withheld - in_t4):
        print("withheld, and T4 has no row for it yet:", *key)


def source(curve, row, ai_read):
    """Where a curve's numbers come from, in one line, saying which an AI read or wrote."""
    if curve["built_from"] == "override":
        return f"Expert rule {curve['override']}. {curve['approval']}"
    papers = ", ".join(p + (" (read by AI)" if p in ai_read else "") for p in curve["papers"])
    text = f"{'Class tables' if curve['built_from'] == 'class tables' else 'Limits'} in {papers}" if papers else ""
    if row["general"]:
        general = f"{row['general'].replace(' ', ' and ')} from general knowledge ({AI})"
        text = f"{text}; {general}" if text else f"Hard limits: {general}"
    if row["adjusted"]:
        text += f"; {row['adjusted'].replace(' ', ' and ')} set by a person in expert_rules.csv"
    return text


def for_runtime(curve, source):
    """The curve with only the fields the runtime reads."""
    return {"practice": curve["practice"], "family": curve["family"], "variable": curve["variable"],
            "unit": curve["unit"], "source": source,
            "shape": "linear",  # straight lines between points, flat beyond the first and last
            "x": curve["x"], "score": curve["score"],
            # past a number the land is ruled out. "none": no limit on that side. null: nobody said
            "valid_range": curve["valid_range"], "weight": curve["weight"],
            **({"derived_from": curve["derived_from"]} if "derived_from" in curve else {})}


def unassessed_notes(scored):
    """List explicit exclusions for families without a shared curve.

    The absence of a curve does not establish the status of every finding.
    """
    family_of = {r["evidence_id"]: (r["nbs_id"], r["suitability_family_id"].split("__")[-1])
                 for r in read(HERE.parents[1] / "registers/schema/registers/EV_evidence_register.csv")}
    notes = defaultdict(list)
    for r in read("scoring_exclusions.csv"):
        for family in dict.fromkeys(family_of[i] for i in r["evidence_ids"].split()):
            notes[family].append(r)
    unassessed = sorted(set(notes) - scored)
    for practice, family in unassessed:
        lines = [f"# {practice} / {family}: unassessed", "",
                 ("No shared suitability curve is available. The runtime skips this family, so it produces "
                  "no score, ranking or eligibility map for it."), "",
                 ("The entries below preserve local guidance for findings explicitly excluded from shared scoring "
                  "in `runtime_inputs/t4/scoring_exclusions.csv`. Other evidence and holds remain in the register "
                  "and review records."), ""]
        for row in notes[practice, family]:
            locator = row["locator"]
            if locator[:1].isdigit():
                locator = f"PDF page {locator}"
            lines.append(f"- [{row['source_id']}]({row['source_url']}) ({locator}) — "
                         f"{row['source_note']} {row['restriction']}")
        path = OUT / practice / family / "unassessed.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n")
    return unassessed


def class_curves(families):
    """For each scored family, a category variable as a curve over the classes of its scheme (CLASS_SCHEMES).

    Like texture classes in a crop table: `x` is the class codes, `score` 1 for a class the papers include and 0
    otherwise. Which classes a paper's term means is category_classes.csv (AI-drafted, each row checked by a person); the scheme is a
    standard (WorldCover's land-cover classes), not one dataset, as a unit is. A class that an excluded term names
    scores 0 even if an included term names it too. Terms the papers disagree on, and terms with no class, are
    named in `source`. A family with no scored curve (unassessed) or scored whole by an index gets none.
    """
    classes_of = defaultdict(dict)                 # variable -> term -> class codes ([] = no class)
    for r in read("category_classes.csv"):
        classes_of[r["variable"]][r["term"]] = [int(c) for c in r["classes"].split()]
    found = defaultdict(lambda: defaultdict(set))
    for r in read("trace/t4_categories.csv"):
        key = (r["nbs_id"], r["family"].split("__")[-1], r["variable"])
        if r["variable"] in CLASS_SCHEMES and key[:2] in families and not r["withheld"]:
            found[key][r["verdict"]].add(r["category"])
    curves, unmapped = [], set()
    for (practice, family, variable), verdicts in sorted(found.items()):
        disputed = verdicts["conflict"] | (verdicts["included"] & verdicts["excluded"])
        included, excluded = verdicts["included"] - disputed, verdicts["excluded"] - disputed
        table = classes_of[variable]
        unmapped |= {(variable, t) for t in included | excluded if t not in table}
        yes = {c for t in included for c in table.get(t, [])}
        no = {c for t in excluded for c in table.get(t, [])}
        if not yes:
            continue
        unit, codes = CLASS_SCHEMES[variable]
        text = (f"Papers include {', '.join(sorted(included))}; exclude {', '.join(sorted(excluded)) or 'nothing'}. "
                "Terms to classes: runtime_inputs/t4/category_classes.csv.")
        no_class = sorted(t for t in included | excluded if table.get(t) == [])
        if no_class:
            text += f" No class for: {', '.join(no_class)}."
        if disputed:
            text += f" Left out, the papers disagree: {', '.join(sorted(disputed))}."
        curves.append({"practice": practice, "family": family, "variable": variable, "unit": unit,
                       "shape": "classes", "x": list(codes),
                       "score": [1.0 if c in yes - no else 0.0 for c in codes], "source": text})
    return curves, sorted(unmapped)


def main():
    for old in [*OUT.glob("*/*/*.json"), *OUT.glob("*/*/unassessed.md")]:  # so nothing no longer built stays behind
        old.unlink()
    tables, unread = class_tables()
    shares = weight_shares()
    claims = read("trace/thresholds.csv")
    paper_of = {r["evidence_id"]: r["source_id"] for r in claims}
    ai_claims = {r["evidence_id"] for r in claims if r["flattened_by"] == "ai"}
    # a rule, or a transfer of one, must name a family that exists: in the family registry or with T4 rows
    registry = read(HERE.parents[1] / "registers/schema/registers/FAM_family_registry.csv")
    families = ({(r["nbs_id"], r["suitability_family_id"]) for r in registry}
                | {(r["nbs_id"], r["family"]) for r in read("trace/t4.csv")})
    unknown = sorted(f"{r['kind']} {r['nbs_id']}/{r['family']}" for r in read("expert_rules.csv")
                     if r["kind"] in ("override", "host_gate", "legal_exclusion") and r["status"] == "approved"
                     and (r["nbs_id"], r["family"]) not in families)
    if unknown:
        raise SystemExit(f"approved rules for a family that does not exist: {unknown}")
    overridden, whole = override_curves()
    curves, skipped = [], []      # curves: (curve, its source)
    # when a variable comes in two units, the row with the most sources is used
    for r in sorted(read("trace/t4.csv"), key=lambda r: -int(r["n_sources"])):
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
        if set(shape["score"]) == {1.0} and lo is None and hi is None:
            skipped.append(f"{r['family']} {r['variable']} ({r['unit']}): a gap, it scores 1 everywhere and has no "
                           "hard limit, so it neither ranks nor rules out land")
            continue
        share = shares.get((r["nbs_id"], r["family"], r["variable"]), {})
        ids = r["evidence_ids"].split()
        curve = {"practice": r["nbs_id"], "family": family, "variable": r["variable"], "unit": r["unit"], **shape,
                 "valid_range": ["none" if r[s] == "none" else num(r[s]) for s in ("abs_min", "abs_max")],
                 # mean share of a paper's total weight given to this variable; null when no paper weights it
                 "weight": round(sum(share.values()) / len(share), 3) if share else None,
                 "papers": sorted({paper_of[e] for e in ids})}
        curves.append((curve, source(curve, r, {paper_of[e] for e in ids if e in ai_claims})))
    curves += [(c, source(c, None, set())) for _, c in sorted(overridden.items())]
    curves += gate_curves()
    check([c for c, _ in curves])

    written = set()
    for curve, text in curves:
        key = (curve["practice"], curve["family"], curve["variable"])
        if key in written:
            skipped.append(f"{'/'.join(key)} ({curve['unit']}): a second unit; the row with more sources is used")
        else:
            write(OUT / curve["practice"] / curve["family"] / f"{curve['variable']}.json", for_runtime(curve, text))
            written.add(key)
    scored = {(practice, family) for practice, family, _ in written}
    unassessed = unassessed_notes(scored)
    classes, unmapped = class_curves(scored - whole)
    for curve in classes:
        write(OUT / curve["practice"] / curve["family"] / f"{curve['variable']}.json", curve)
    for folder in sorted(OUT.glob("*/*"), reverse=True):  # families left with no curve
        if not any(folder.iterdir()):
            folder.rmdir()
    print(f"{len(written)} curves written to {OUT.relative_to(HERE.parents[1])}, "
          f"{sum(c['built_from'] == 'override' for c, _ in curves)} from overrides, "
          f"{sum(c['built_from'] == 'gate' for c, _ in curves)} from host and legal rules")
    built = {(c["practice"], c["family"]) for c, _ in curves}
    ranking = {(c["practice"], c["family"]) for c, _ in curves if len(set(c["score"])) > 1}
    print(f"{len(built - ranking)} families can only show candidate areas, no curve of theirs ranks:",
          *sorted("/".join(f) for f in built - ranking), sep="\n  ")
    print(f"{len(classes)} class curves written ({', '.join(CLASS_SCHEMES)})")
    if unmapped:
        print("terms not in category_classes.csv, so not used:", *(f"{v}: {t}" for v, t in unmapped), sep="\n  ")
    print(f"{len(unassessed)} unassessed families with explicit exclusions and no shared curve:",
          *sorted("/".join(f) for f in unassessed), sep="\n  ")
    print("\n".join(["skipped:"] + skipped) if skipped else "nothing skipped")
    print("\n".join([f"{len(unread)} class tables could not be read, so those claims use their limits only:"] + unread))


if __name__ == "__main__":
    main()
