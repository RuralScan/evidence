"""Combine a T4 expert panel's proposals into runtime_inputs/t4/ai-skill-output/proposals.csv.

Each panel member writes one CSV (columns in FIELDS) to a folder outside the repo. A transfer or adjustment is
kept when more than half of the panel makes it: same family, kind, target, unit and region. A gap changes nothing,
so it is kept when any member flags it, with its support. For an adjustment, each limit is the
median of the members who set it, kept when more than half of the supporters set it. For a transfer, a curve to
replace is kept when more than half of the supporters name it. Proposals that touch a scientific hold are refused.

Run from the evidence repo root: python3 skills/t4-expert/panel.py <folder with one CSV per member>
"""
import csv
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

T4 = Path(__file__).resolve().parents[2] / "runtime_inputs" / "t4"
OUT = T4 / "ai-skill-output" / "proposals.csv"
FIELDS = ["nbs_id", "family", "kind", "target", "unit", "limits", "replaces", "region", "basis", "rationale"]
KEY = ("nbs_id", "family", "kind", "target", "unit", "region")
SIDES = ("abs_min", "opt_low", "opt_high", "abs_max")


def limits(text):
    """'abs_max=30 opt_high=15' as {'abs_max': '30', 'opt_high': '15'}."""
    pairs = [part.split("=", 1) for part in text.split()]
    if any(len(p) != 2 or p[0] not in SIDES or (p[1] != "none" and not p[1].replace(".", "", 1).lstrip("-").isdigit())
           for p in pairs):
        raise ValueError(f"limits {text!r}: write sides as abs_min=1 opt_high=15, or =none")
    return dict(pairs)


def problems(row, t4, rules):
    """Why a member's row cannot be used, or None."""
    if row["kind"] not in ("gap", "transfer", "adjust") or not row["target"] or not row["rationale"]:
        return "needs kind gap, transfer or adjust, a target and a rationale"
    held = t4.get((row["nbs_id"], row["family"], row["target"], row["unit"]), {}).get("withheld", "")
    if row["kind"] == "transfer" and row["target"] not in rules:
        return f"{row['target']} is not an approved rule in expert_rules.csv"
    if row["kind"] == "adjust":
        if (row["nbs_id"], row["family"], row["target"], row["unit"]) not in t4:
            return "no row in trace/t4.csv with this family, variable and unit"
        try:
            sides = limits(row["limits"])
        except ValueError as error:
            return str(error)
        if not sides:
            return "an adjustment needs limits"
        if held == "all" or set(sides) & set(held.split()):
            return f"touches a scientific hold ({held})"
    return None


def combine(members, t4, rules):
    votes, refused = defaultdict(list), []
    for name, rows in members.items():
        for row in rows:
            why = problems(row, t4, rules)
            if why:
                refused.append(f"{name}: {row['family']} {row['kind']} {row['target']}: {why}")
            else:
                votes[tuple(row[k] for k in KEY)].append((name, row))
    half = len(members) / 2
    kept, minority = [], []
    for key, entries in sorted(votes.items()):
        rows = list({name: row for name, row in entries}.values())  # one vote per member
        support = len(rows)
        if support <= half and key[2] != "gap":
            minority.append(f"{support}/{len(members)}: {' '.join(k for k in key if k)}")
            continue
        out = dict(zip(KEY, key, strict=True))
        if out["kind"] == "adjust":
            values = defaultdict(list)
            for r in rows:
                for side, v in limits(r["limits"]).items():
                    values[side].append(v)
            sides, spread = [], []
            for side in SIDES:
                given = values.get(side, [])
                if len(given) <= support / 2:
                    continue
                numbers = [float(v) for v in given if v != "none"]
                if len(numbers) <= len(given) / 2:
                    sides.append(f"{side}=none")
                    continue
                sides.append(f"{side}={statistics.median(numbers):g}")
                spread.append(f"{side} {min(numbers):g}-{max(numbers):g}")
            out["limits"], out["spread"] = " ".join(sides), "; ".join(spread)
        if out["kind"] == "transfer":
            named = Counter(v for r in rows for v in set(r["replaces"].split()))
            out["replaces"] = " ".join(sorted(v for v, n in named.items() if n > support / 2))
        out["basis"] = Counter(r["basis"] for r in rows).most_common(1)[0][0]
        out["rationale"] = " / ".join(dict.fromkeys(r["rationale"] for r in rows))
        out["support"] = f"{support}/{len(members)}"
        kept.append(out)
    return kept, minority, refused


def main():
    folder = Path(sys.argv[1])
    members = {p.stem: list(csv.DictReader(open(p, newline=""))) for p in sorted(folder.glob("*.csv"))}
    if not members:
        raise SystemExit(f"no member files in {folder}")
    t4 = {(r["nbs_id"], r["family"], r["variable"], r["unit"]): r for r in csv.DictReader(open(T4 / "trace/t4.csv"))}
    rules = {r["input"] for r in csv.DictReader(open(T4 / "expert_rules.csv"))
             if r["kind"] == "override" and r["status"] == "approved"}
    kept, minority, refused = combine(members, t4, rules)
    with open(OUT, "w", newline="") as f:
        writer = csv.DictWriter(f, [*FIELDS, "support", "spread"], extrasaction="ignore")
        writer.writeheader()
        writer.writerows(kept)
    print(f"{len(members)} panel members; {len(kept)} proposals kept in {OUT.relative_to(T4.parents[1])}")
    print("\n".join(["made by half the panel or fewer:"] + minority) if minority else "no minority proposals")
    print("\n".join(["refused:"] + refused) if refused else "nothing refused")


if __name__ == "__main__":
    main()
