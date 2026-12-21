#!/usr/bin/env python3
"""Independent CSV/artist/rounded-value reconciliation for Figure 4 v19."""
import csv
import json
import math
from decimal import Decimal, ROUND_HALF_UP
from paths import QC, TABLES

YEARS = range(2014, 2025)
CATEGORIES = {
    ("LEP", "all", "all"): "LEP overall",
    ("DNG0.5", "all", "all"): "DNG 0.5 mg",
    ("DNG1", "all", "all"): "DNG 1 mg",
    ("LEP", "NET/EE 0.035", "cyclic"): "NET/EE higher-dose estrogen (cyclic)",
    ("LEP", "NET/EE 0.02", "cyclic"): "NET/EE lower-dose estrogen (cyclic)",
    ("LEP", "DRSP/EE", "cyclic"): "DRSP/EE cyclic",
    ("LEP", "DRSP/EE", "flexible"): "DRSP/EE flexible extended (Yaz Flex)",
    ("LEP", "LNG/EE", "cyclic_or_extended"): "LNG/EE cyclic or extended",
    ("LEP", "E4/DRSP", "cyclic"): "E4/DRSP cyclic",
}
KEY = ["year", "class", "ingredient", "regimen"]
FIELDS = ["person_months", "copay_30pct", "originator_copay_30pct",
          "generic_copay_30pct", "generic_share"]


def read_rows(name, *, source):
    rows = {}
    with (TABLES / name).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not source:
            assert reader.fieldnames == KEY + ["category_en"] + FIELDS, reader.fieldnames
        for row in reader:
            year = int(row["year"])
            category = tuple(row[col] for col in KEY[1:])
            if source and (row["scope"] != "combined" or category not in CATEGORIES
                           or year not in YEARS):
                continue
            key = (year, category)
            assert key not in rows, (name, "duplicate", key)
            rows[key] = row
    return rows


def match(actual, expected, where):
    if expected == "":
        assert actual == "", (where, actual, "expected blank")
    else:
        assert actual != "" and math.isclose(float(actual), float(expected),
                                             rel_tol=0, abs_tol=1e-6), (where, actual, expected)


def check_table(costs, shares, table):
    assert costs.keys() == shares.keys(), "t4 and t3 contain different category/year keys"
    assert set(table) == {(year, key) for year in YEARS for key in CATEGORIES}
    for key, row in table.items():
        category = key[1]
        assert row["category_en"] == CATEGORIES[category], (key, row["category_en"])
        for field in FIELDS:
            source = shares if field == "generic_share" else costs
            match(row[field], source.get(key, {}).get(field, ""), (key, field))
        if key in costs:
            match(costs[key]["person_months"], shares[key]["person_months"], (key, "denominator"))


def coordinates(rows, category, field, multiplier=1):
    return [(year, float(rows[year, category][field]) * multiplier) for year in YEARS
            if (year, category) in rows and rows[year, category][field] != ""]


def check_artists(costs, shares):
    expected = {}
    for panel, cls in zip("ABC", ["LEP", "DNG0.5", "DNG1"]):
        category = (cls, "all", "all")
        for name, field in [("Class average", "copay_30pct"),
                            ("Originator", "originator_copay_30pct"),
                            ("Generic", "generic_copay_30pct")]:
            expected[panel, name] = coordinates(costs, category, field)
        expected[panel + "′", "Generic share (%)"] = coordinates(shares, category, "generic_share", 100)
    for category, name in CATEGORIES.items():
        if category[2] == "all":
            continue
        points = coordinates(costs, category, "copay_30pct")
        expected["D", name] = points
        years = [year for year, share in coordinates(shares, category, "generic_share") if share > 0]
        if years:
            first = min(years)
            expected["D", "Generic entry | " + name] = [(first, dict(points)[first])]

    path = QC / "fig4_cost_v19_plotted_values.json"
    records = json.loads(path.read_text(encoding="utf-8"))
    seen = set()
    for rec in records:
        key = rec["panel"], rec["series"]
        assert key in expected and key not in seen, ("unexpected or repeated artist", key)
        seen.add(key)
        points = expected[key]
        assert len(rec["x"]) == len(rec["y"]) == len(points), ("point count", key)
        for x, y, (year, value) in zip(rec["x"], rec["y"], points):
            match(x, year, (key, "fiscal year", year))
            match(y, value, (key, "ordinate", year))
    assert seen == set(expected), ("missing artist", set(expected) - seen)
    return len(seen), sum(map(len, expected.values()))


def check_published(table):
    # Read from the checked S12 export so the assertions also exercise the deliverable.
    by_name = {(year, row["category_en"]): row for (year, _), row in table.items()}
    known = [
        (2014, "LEP overall", "copay_30pct", 2123),
        (2024, "LEP overall", "copay_30pct", 968),
        (2024, "LEP overall", "originator_copay_30pct", 2006),
        (2024, "LEP overall", "generic_copay_30pct", 570),
        (2020, "DNG 0.5 mg", "copay_30pct", 2797),
        (2024, "DNG 0.5 mg", "copay_30pct", 803),
        (2024, "DNG 0.5 mg", "originator_copay_30pct", 1724),
        (2024, "DNG 0.5 mg", "generic_copay_30pct", 771),
        (2014, "DNG 1 mg", "copay_30pct", 7988),
        (2024, "DNG 1 mg", "copay_30pct", 1067),
        (2024, "LEP overall", "generic_share", 72.3),
        (2024, "DNG 0.5 mg", "generic_share", 96.7),
        (2021, "DRSP/EE cyclic", "copay_30pct", 1972),
        (2024, "DRSP/EE cyclic", "copay_30pct", 798),
        (2024, "DRSP/EE flexible extended (Yaz Flex)", "copay_30pct", 2353),
        (2024, "E4/DRSP cyclic", "copay_30pct", 1517),
        (2024, "LNG/EE cyclic or extended", "copay_30pct", 1744),
        (2024, "NET/EE higher-dose estrogen (cyclic)", "copay_30pct", 497),
        (2024, "NET/EE lower-dose estrogen (cyclic)", "copay_30pct", 493),
    ]
    for year, category, field, reference in known:
        value = Decimal(by_name[year, category][field])
        precision = Decimal("1")
        if field == "generic_share":
            value *= 100
            precision = Decimal("0.1")
        rounded = value.quantize(precision, rounding=ROUND_HALF_UP)
        assert rounded == Decimal(str(reference)), (year, category, field, rounded, reference)
    return len(known)


def check_generic_subset(table):
    """Weight the three LEP formulations with observed generics by treatment-months."""
    eligible = {
        ("LEP", "NET/EE 0.035", "cyclic"),
        ("LEP", "NET/EE 0.02", "cyclic"),
        ("LEP", "DRSP/EE", "cyclic"),
    }
    for year, share, copay in [(2023, 89.8, 702), (2024, 92.8, 619)]:
        formulations = {key: row for (y, key), row in table.items()
                        if y == year and key[0] == "LEP" and key[2] != "all" and row["person_months"]}
        assert {k for k, row in formulations.items() if float(row["generic_share"]) > 0} == eligible
        months = sum(Decimal(formulations[k]["person_months"]) for k in sorted(eligible))

        def weighted(field):
            return sum(Decimal(formulations[k]["person_months"]) * Decimal(formulations[k][field])
                       for k in sorted(eligible)) / months

        pct = 100 * weighted("generic_share")
        payment = weighted("copay_30pct")
        assert round(pct, 1) == Decimal(str(share)) and round(payment) == copay
        print(f"FY{year} LEP formulations with generics: generic share {pct:.1f}%, JPY {payment:.0f}")
        if year == 2024:
            all_lep = Decimal(table[year, ("LEP", "all", "all")]["person_months"])
            other = 100 * (1 - months / all_lep)
            assert round(other, 1) == Decimal("22.1")
            print(f"FY2024 share of LEP treatment-months without generic alternatives: {other:.1f}%")


def main():
    costs = read_rows("t4_cost.csv", source=True)
    shares = read_rows("t3_generic_share.csv", source=True)
    table = read_rows("t15_formulation_copay_v19.csv", source=False)
    check_table(costs, shares, table)
    artists, points = check_artists(costs, shares)
    anchors = check_published(table)
    check_generic_subset(table)
    print(f"PASS: {len(table)} rows, {len(table) * len(FIELDS)} numeric/blank cells, "
          f"{artists} artist series, {points} points, {anchors} reference values.")


if __name__ == "__main__":
    main()
