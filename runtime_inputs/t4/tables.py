"""Build the T4 suitability tables from the evidence register.

Everything is written to runtime_inputs/t4/trace/ and rebuilt every run:

evidence_weights.csv  one row per claim: how credible it is (see claim_weights)
t4.csv             one row per family, variable and unit (converted to the variable's canonical unit
                   where units.py can): limits plus where it was seen working
t4_categories.csv  one row per family, variable and category: included or excluded
thresholds.csv     one row per claim, before combining, and categories.csv the same for classes
importance.csv     one row per paper and variable: weight as printed, rank within that paper

Runs with or without the files in ai-skill-output/ (rows, categories, general_limits). With
them T4 gains the claims a script cannot parse and the general-knowledge hard limits. In
general_limits.csv "none" means no limit on that side; blank means nobody said.

A person can withhold limits in expert_rules.csv: named ones ("opt_high abs_max"), which are then
never set, neither from a paper nor from a general limit, or the whole variable ("all"), which
curves.py then makes no curve from. The "withheld" column says which. The row stays, so
its evidence can still be read.

A person can also set limits by hand (kind "adjust", with `limits` like "abs_max=30 opt_high=15" in the row's
`unit`). They replace what the papers and general limits give; the "adjusted" column names them.

Run from the evidence repo root: python3 runtime_inputs/t4/tables.py (runtime_inputs/build.py runs it)
"""
import csv
import json
from collections import defaultdict
from pathlib import Path

from units import canonical

csv.field_size_limit(10**9)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PARAMS = ["abs_min", "opt_low", "opt_high", "abs_max"]
NUMS = [*PARAMS, "seen_min", "seen_max"]
UNITS = {"%": "percent", "mm/year": "mm", "degrees_C": "degC"}  # same unit, different spelling
LISTS = {"included_classes": "included", "excluded_classes": "excluded", "observed_classes": "observed"}
REGISTERS = ROOT / "registers/schema/registers"
# Credibility weights copied from CIAT/nbs_ruralscan @ 217513d, src/nbs_ruralscan/recipe/synthesis.py
# (TIER_W, BASIS_W, GREY_DISCOUNT, _weight). Rationale: methodology/T4_generation_method.md, "Credibility scoring"
# (how a source gets its tier) and sections 5.2 and 6 (how weights are used).
TIER_W = {"high": 1.0, "medium": 0.6, "low": 0.35}
BASIS_W = {"primary_measured": 1.0, "table": 0.9, "modelled": 0.7,
           "figure_read": 0.6, "expert_assertion": 0.5, "cited_secondary": 0.4}
GREY_W = 0.9  # grey-literature discount for suitability claims


def claim_weights():
    """How credible each suitability claim is: tier_w x basis_w x grey_w. Written to trace/ with its inputs."""
    sources = {r["source_id"]: r for r in csv.DictReader(open(REGISTERS / "SRC_source_register.csv"))}
    rows = []
    for ev in csv.DictReader(open(REGISTERS / "EV_evidence_register.csv")):
        if ev["use_role"] != "structural_suitability":  # T4 only; other tables need extra factors
            continue
        s = sources[ev["source_id"]]
        tier = s["benchmark_tier"].lower()
        # an unknown tier or basis raises KeyError; the old code defaulted to 0.5
        tw, bw = TIER_W[tier], BASIS_W[ev["claim_basis"]]
        gw = GREY_W if s["source_category"] == "grey" else 1.0
        rows.append({**ev, **s, "benchmark_tier": tier, "tier_w": tw, "basis_w": bw, "grey_w": gw,
                     "weight": round(tw * bw * gw, 4)})
    write("trace/evidence_weights.csv", ["evidence_id", "source_id", "nbs_id", "variable", "review_state",
          "benchmark_tier", "venue_type", "method_type", "source_category", "claim_basis",
          "tier_w", "basis_w", "grey_w", "weight"], rows)
    return {r["evidence_id"]: str(r["weight"]) for r in rows}


def load_claims():
    """Keep live findings for coverage; use only eligible findings for scoring."""
    exclusions = {}
    with (HERE / "scoring_exclusions.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            ids = row["evidence_ids"].split()
            if not ids or not row["source_note"].strip() or not row["restriction"].strip():
                raise ValueError("A scoring exclusion needs evidence IDs, a source note and a restriction")
            for eid in ids:
                if eid in exclusions:
                    raise ValueError(f"Duplicate scoring exclusion: {eid}")
                exclusions[eid] = row["source_id"]

    live, eligible = [], []
    with (ROOT / "registers/schema/registers/EV_evidence_register.csv").open(newline="") as stream:
        for ev in csv.DictReader(stream):
            eid = ev["evidence_id"]
            excluded_source = exclusions.pop(eid, None)
            if excluded_source is not None and excluded_source != ev["source_id"]:
                raise ValueError(f"Scoring exclusion source does not match register: {eid}")
            if ev["use_role"] == "structural_suitability" and ev["review_state"] != "dropped":
                ev["rel"] = json.loads(ev["relationship"] or "{}")
                live.append(ev)
                if excluded_source is None:
                    eligible.append(ev)
    if exclusions:
        raise ValueError(f"Unknown evidence IDs in scoring exclusions: {', '.join(sorted(exclusions))}")
    return live, eligible


claims, scoring_claims = load_claims()

# limits a person ruled out (kind "withhold" in expert_rules.csv): the named ones, or "all" when none is named.
# They apply in every unit and to every source, so no AI file, general limit or new unit label brings them back
WITHHELD = {(r["nbs_id"], r["family"], r["input"]): r["limits"] or "all"
            for r in csv.DictReader(open(HERE / "expert_rules.csv"))
            if r["kind"] == "withhold" and r["status"] == "approved"}

# limits a person set by hand: {(practice, family, variable, unit): {side: value}}
ADJUSTED = {(r["nbs_id"], r["family"], r["input"], r["unit"]): dict(pair.split("=") for pair in r["limits"].split())
            for r in csv.DictReader(open(HERE / "expert_rules.csv"))
            if r["kind"] == "adjust" and r["status"] == "approved"}


def held(key):
    """The limits withheld for a (practice, family, variable): all four when the whole variable is withheld."""
    w = WITHHELD.get(key[:3], "")
    return set(PARAMS) if w == "all" else set(w.split())


# an approved adjustment may not set a limit a person withheld
CLASH = sorted(f"{'/'.join(key)}: {' '.join(sorted(set(sides) & held(key)))}"
               for key, sides in ADJUSTED.items() if set(sides) & held(key))
if CLASH:
    raise SystemExit(f"adjust rows that set a withheld limit: {CLASH}")


def ai_file(name):
    """Rows of an AI-written file; none when it is missing."""
    path = HERE / "ai-skill-output" / name
    return list(csv.DictReader(open(path))) if path.exists() else []


def write(name, cols, rows):
    with open(HERE / name, "w", newline="") as f:
        out = csv.DictWriter(f, cols, extrasaction="ignore")
        out.writeheader()
        out.writerows(rows)


def num(row, col):
    """A cell as a number, or None when blank. Script rows hold numbers, AI rows hold text."""
    return None if row.get(col) in (None, "") else float(row[col])


def flatten():
    """One row per thing a paper states: numbers in one list, categories in the other."""
    weights = claim_weights()
    ai_rows, ai_cats = defaultdict(list), defaultdict(list)  # a claim can give several rows
    for r in ai_file("rows.csv"):
        ai_rows[r["evidence_id"]].append(r)
    for r in ai_file("categories.csv"):
        ai_cats[r["evidence_id"]].append(r)

    numbers, categories = [], []
    for ev in scoring_claims:
        eid = ev["evidence_id"]
        base = {**ev, "family": ev["suitability_family_id"], "weight": weights[eid], "flattened_by": "script"}
        rel = dict(ev["rel"])
        # a plain range is a pair of hard limits; a bare threshold only counts as an upper cut-off
        rel.setdefault("abs_min", rel.get("lower"))
        rel.setdefault("abs_max", rel.get("upper"))
        if rel.get("direction") == "exclude_above":
            rel["abs_max"] = rel.get("threshold")
        rel["seen_min"], rel["seen_max"] = rel.get("observed_min"), rel.get("observed_max")
        # note: the register reads "751 – 1 000 mm" as 751 to 1; drop the broken top end
        if isinstance(rel["seen_min"], (int, float)) and isinstance(rel["seen_max"], (int, float)) \
                and rel["seen_max"] < rel["seen_min"]:
            rel["seen_max"] = None
        nums = {k: rel[k] for k in NUMS if isinstance(rel.get(k), (int, float))}
        cats = [(c, status) for key, status in LISTS.items() for c in rel.get(key) or []]
        # an AI row replaces what the script read: it corrects guidance the register stores as a hard limit
        if nums and eid not in ai_rows:
            observed = "seen_min" in nums or "seen_max" in nums
            numbers.append(canonical({**base, **nums, "unit": UNITS.get(rel.get("unit"), rel.get("unit")),
                                      "basis": "observed" if observed else "stated"}, NUMS))
        elif cats and not nums:  # category labels on a numeric claim only repeat its numbers, so skip those
            categories += [{**base, "category": category, "status": status} for category, status in cats]
        by = "ai, replaces script" if nums else "ai"
        numbers += [canonical({**base, **row, "unit": UNITS.get(row["unit"], row["unit"]), "flattened_by": by}, NUMS)
                    for row in ai_rows.get(eid, [])]
        if not cats:
            categories += [{**base, **row, "flattened_by": "ai"} for row in ai_cats[eid]]

    shared = ["weight", "claim_scope", "taxon", "source_id", "evidence_id", "flattened_by", "reason"]
    write("trace/thresholds.csv", ["nbs_id", "family", "variable", "unit", "unit_stated", "basis", *NUMS, "classes", *shared], numbers)
    write("trace/categories.csv", ["nbs_id", "family", "variable", "category", "status", *shared], categories)
    return numbers, categories


def weighted_middle(pairs):
    """Value at which half the total weight is reached; the lower one on an exact tie."""
    pairs = sorted(pairs)
    half = sum(w for _, w in pairs) / 2
    acc = 0
    for value, w in pairs:
        acc += w
        if acc >= half:
            return value


def kind(row):
    if row.get("opt_low") or row.get("opt_high"):
        return "curve"
    if any(row.get(s) not in (None, "", "none") for s in ("abs_min", "abs_max")):
        return "gate"
    return "observed" if row.get("seen_min") or row.get("seen_max") else "no limit"


def combine_numbers(numbers):
    general = {}
    for g in ai_file("general_limits.csv"):
        sides = [g[s] for s in ("abs_min", "abs_max") if g[s]]
        [float(v) for v in sides if v != "none"]  # note: a bad number stops the build here
        if not sides or not g["mechanism"]:
            raise SystemExit(f"general_limits.csv: {g['family']} {g['variable']} needs a limit and a mechanism")
        g = canonical(g, ("abs_min", "abs_max"))
        general[g["nbs_id"], g["family"], g["variable"], g["unit"]] = g

    # how many of a practice's papers report each variable at all, whether or not it gave a usable number
    papers, mentions, cases = defaultdict(set), defaultdict(set), defaultdict(set)
    for ev in claims:
        papers[ev["nbs_id"]].add(ev["source_id"])
        mentions[ev["nbs_id"], ev["variable"]].add(ev["source_id"])
        # a documented case reports the same fixed list of site conditions every time, so count it apart
        if ev["rel"].get("type") == "observed_presence":
            cases[ev["nbs_id"], ev["variable"]].add(ev["source_id"])

    def mention_cols(nbs_id, variable):
        n = len(mentions[nbs_id, variable])
        return {"n_papers": n, "pct_of_papers": round(100 * n / len(papers[nbs_id])) if n else 0,
                "n_cases": len(cases[nbs_id, variable])}

    groups = defaultdict(list)
    for r in numbers:
        groups[r["nbs_id"], r["family"], r["variable"], r["unit"]].append(r)

    cols = ["nbs_id", "family", "variable", "unit", "kind", "withheld", "adjusted", *PARAMS, "n_sources", "spread", "seen_min", "seen_max",
            "n_observed", "conflict", "general", "mechanism", "n_papers", "pct_of_papers", "n_cases",
            "source_classes", "evidence_ids"]
    table = []
    for key, rows in sorted(groups.items()):
        row = dict(zip(cols, key))
        stated = [r for r in rows if r["basis"] == "stated"]
        observed = [r for r in rows if r["basis"] == "observed"]
        spread = []
        for p in PARAMS:
            if p in held(key):
                continue
            by_source = defaultdict(list)
            for r in stated:
                if num(r, p) is not None:
                    by_source[r["source_id"]].append((num(r, p), float(r["weight"])))
            if not by_source:
                continue
            # the low side takes a source's lowest value and the high side its highest, so no number is invented
            widest = min if p in ("abs_min", "opt_low") else max
            votes = [(widest(v for v, _ in c), max(w for _, w in c)) for c in by_source.values()]
            # hard limits: the widest any source states. optimum: the weighted middle across sources
            row[p] = widest(v for v, _ in votes) if p.startswith("abs") else weighted_middle(votes)
            lo, hi = min(v for v, _ in votes), max(v for v, _ in votes)
            if lo != hi:
                spread.append(f"{p} {lo:g}-{hi:g}")
        # observed cases are kept apart from stated limits: the full range where it was seen working
        for col, pick in (("seen_min", min), ("seen_max", max)):
            seen = [num(r, col) for r in observed if num(r, col) is not None]
            if seen:
                row[col] = pick(seen)

        values = [row[p] for p in PARAMS if p in row]
        conflict = []
        if values != sorted(values):  # sources that disagree can give limits in the wrong order
            conflict.append("limits out of order")

        def beyond(side, limit, stated=()):
            """Whether a stated value, or the whole of a seen range, lies outside a limit.

            A seen range is often the class a site falls in ("0-20 cm"), so its far end is what counts.
            """
            far, near = ("seen_max", "seen_min") if side == "abs_min" else ("seen_min", "seen_max")
            ends = [num(r, far) if num(r, far) is not None else num(r, near) for r in observed]
            return any(v < limit if side == "abs_min" else v > limit for v in [*stated, *ends])

        if any(side in row and beyond(side, row[side]) for side in ("abs_min", "abs_max")):
            conflict.append("seen working outside the limits")
        g = general.pop(key, None)
        if g:
            used = []
            for side in ("abs_min", "abs_max"):
                if g[side] not in ("", "none") and beyond(side, float(g[side]), values):
                    conflict.append(f"evidence outside general {side} {g[side]}")
                elif g[side] and side not in row and side not in held(key):
                    row[side] = g[side]
                    used.append(side)
            row["general"] = " ".join(used)  # which sides came from general knowledge
            row["mechanism"] = g["mechanism"]
        row["kind"] = kind(row)
        row["n_sources"] = len({r["source_id"] for r in stated})
        row["n_observed"] = len({r["source_id"] for r in observed})
        row["spread"] = "; ".join(spread)
        row["conflict"] = "; ".join(conflict)
        row["source_classes"] = " | ".join(sorted(f"{r['source_id']}: {r['classes']}" for r in rows if r.get("classes")))
        row["evidence_ids"] = " ".join(sorted(r["evidence_id"] for r in rows))
        table.append({**row, **mention_cols(key[0], key[2])})
    # general limits for cells no paper gives a number for
    for key, g in sorted(general.items()):
        sides = [s for s in ("abs_min", "abs_max") if g[s] and s not in held(key)]
        row = {**dict(zip(cols, key)), **{s: g[s] for s in sides}, "n_sources": 0,
               "n_observed": 0, "general": " ".join(sides),
               "mechanism": g["mechanism"], **mention_cols(key[0], key[2])}
        table.append({**row, "kind": kind(row)})
    for row in table:
        row["withheld"] = WITHHELD.get((row["nbs_id"], row["family"], row["variable"]), "")
        sides = ADJUSTED.pop((row["nbs_id"], row["family"], row["variable"], row["unit"]), {})
        row.update(sides, adjusted=" ".join(sides), kind=kind({**row, **sides}))
        row["general"] = " ".join(s for s in row.get("general", "").split() if s not in sides)
    if ADJUSTED:
        raise SystemExit(f"adjust rows that match no T4 row: {sorted(ADJUSTED)}")
    write("trace/t4.csv", cols, table)


def combine_categories(categories):
    # one vote per source for each status, at its best weight
    votes = defaultdict(lambda: defaultdict(dict))
    for r in categories:
        by_source = votes[r["nbs_id"], r["family"], r["variable"], r["category"].strip().lower()][r["status"]]
        by_source[r["source_id"]] = max(float(r["weight"]), by_source.get(r["source_id"], 0))

    cols = ["nbs_id", "family", "variable", "category", "verdict", "withheld", "included", "excluded", "n_observed", "conflict"]
    table = []
    for key, v in sorted(votes.items()):
        inc, exc = sum(v["included"].values()), sum(v["excluded"].values())
        verdict = "excluded" if exc > inc else "included" if inc > exc else "conflict" if inc else "observed"
        table.append({**dict(zip(cols, key)), "verdict": verdict, "included": round(inc, 4), "excluded": round(exc, 4),
                      "n_observed": len(v["observed"]), "conflict": "yes" if inc and exc else "",
                      "withheld": "all" if WITHHELD.get(key[:3]) == "all" else ""})
    write("trace/t4_categories.csv", cols, table)


def importance():
    """Weights are ranked inside one paper, never compared between papers."""
    rows, fields = [], defaultdict(set)
    for ev in scoring_claims:
        for field, weight in ev["rel"].items():
            # "normalized" fields restate another weight field of the same claim
            if "weight" in field.lower() and "normalized" not in field and isinstance(weight, (int, float)):
                # some papers put the variable name in the field: AHP_weight_SOC -> ahp_weight
                field = "ahp_weight" if field.startswith("AHP_weight_") else field
                rows.append({"nbs_id": ev["nbs_id"], "family": ev["suitability_family_id"],
                             "source_id": ev["source_id"], "variable": ev["variable"], "weight": weight,
                             "weight_field": field, "evidence_id": ev["evidence_id"]})
                fields[ev["source_id"]].add(field)

    groups = defaultdict(list)  # one paper's weights for one practice family
    for r in rows:
        groups[r["nbs_id"], r["family"], r["source_id"]].append(r)

    for (_, _, source_id), group in groups.items():
        variables = [r["variable"] for r in group]
        if len(fields[source_id]) > 1:
            note = "no: weights at different levels of the paper's model"
        elif len(set(variables)) < len(variables):
            note = "no: several weights for one variable"
        elif len(group) < 2:
            note = "no: only one variable weighted"
        else:
            note = "yes"
        for r in group:
            r["comparable"] = note
            if note == "yes":
                # size matters, not sign: a negative weight is a direction, not low importance
                r["rank"] = 1 + sum(abs(o["weight"]) > abs(r["weight"]) for o in group)
                r["n_ranked"] = len(group)

    write("trace/importance.csv", ["nbs_id", "family", "source_id", "variable", "weight", "weight_field", "rank",
                             "n_ranked", "comparable", "evidence_id"],
          sorted(rows, key=lambda r: (r["nbs_id"], r["source_id"], r["family"], r.get("rank", 99))))


numbers, categories = flatten()
# species and crop claims don't set practice limits
combine_numbers([r for r in numbers if r["claim_scope"] == "practice_technology"])
combine_categories([r for r in categories if r["claim_scope"] == "practice_technology"])
importance()
