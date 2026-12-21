"""Independently verify t16 using product quantities and fixed schedule points."""
import csv
from decimal import Decimal
import math

from paths import STUDY_CONFIG, TABLES as T


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def check(row, column, expected):
    assert math.isclose(float(row[column]), float(expected), rel_tol=1e-12), (
        row["ingredient"], column, row[column], expected
    )


def main():
    # Check the 21-day fee and all 19 exported rows.
    name = "fee_points_scenario_v14.csv"
    fees = read(STUDY_CONFIG / name)
    assert len(fees) == 19 and fees == read(T / name)
    assert fees[-1] == dict(item="dispensing_21", year="2014", points="71",
                            article="調剤料 内服 15–21日",
                            source_filename="mhlw_調剤点数表_H26_0000039461.pdf")

    # Reconstruct the weights from t5 tablet quantities, independently of t7 shares.
    # Table 1: tablets, dosing days and FY2014 points for one cycle.
    schedule = {
        "NET/EE 0.035": (21, 21, 71),
        "NET/EE 0.02": (21, 21, 71),
        "DRSP/EE": (28, 28, 81),
    }
    months = {}
    for r in read(T / "t5_product_price.csv"):
        if (r["year"], r["scope"], r["class"]) != ("2014", "combined", "LEP"):
            continue
        key = r["ingredient"]
        assert r["regimen"] == "cyclic" and key in schedule and key not in months
        tablets = schedule[key][0]
        assert Decimal(r["tablets_28days"]) == tablets
        months[key] = Decimal(r["quantity"]) / tablets
        assert months[key] > 0
    assert months.keys() == schedule.keys()
    denominator = sum(months.values())
    net_share = (months["NET/EE 0.035"] + months["NET/EE 0.02"]) / denominator
    mean_points = 81 - (81 - 71) * net_share

    costs = [r for r in read(T / "t4_cost.csv")
             if (r["scope"], r["class"], r["ingredient"], r["regimen"])
             == ("combined", "LEP", "all", "all") and r["year"] in ("2014", "2024")]
    drugs = {int(r["year"]): Decimal(r["copay_30pct"]) for r in costs}
    assert len(costs) == len(drugs) == 2
    yen = 10 * Decimal("0.30")  # One 28-day prescription per treatment-month.
    visit = (72 + 52 + 68) * yen
    pharmacy = (41 + 81 + 41) * yen - (81 - 71) * yen * net_share
    total = drugs[2014] + visit + pharmacy
    comparator = drugs[2024] + (75 + 52 + 60 + 45 + 24 + 50 + 45) * yen
    expected = {
        "person_months": denominator, "share": 1, "dispensing_points": mean_points,
        "drug_copay_jpy": drugs[2014], "visit_copay_jpy": visit,
        "dispensing_copay_jpy": pharmacy, "total_copay_jpy": total,
        "drug_share_pct": 100 * drugs[2014] / total,
        "fy2024_total_copay_jpy": comparator,
        "total_change_pct": 100 * (comparator - total) / total,
    }

    rows = read(T / "t16_dispensing_days_sensitivity.csv")
    assert len(rows) == 4
    for r in rows:
        assert (r["drug_class"], r["year"], r["scope"], r["prescription_days"]) == (
            "LEP", "2014", "combined", "28"
        )
    assert {r["ingredient"] for r in rows[:-1]} == schedule.keys()
    for r in rows[:-1]:
        key = r["ingredient"]
        assert (r["row_type"], r["regimen"]) == ("ingredient", "cyclic")
        assert tuple(int(r[c]) for c in ("tablets_28days", "dosing_days", "dispensing_points")) == schedule[key]
        check(r, "person_months", months[key])
        check(r, "share", months[key] / denominator)
        assert all(not r[c] for c in expected if c.endswith(("_jpy", "_pct")))
    weighted = rows[-1]
    assert (weighted["row_type"], weighted["ingredient"], weighted["regimen"]) == ("weighted", "all", "all")
    assert not weighted["tablets_28days"] and not weighted["dosing_days"]
    for column, value in expected.items():
        check(weighted, column, value)
    print("PASS: FY2014 dosing days, three product weights, fixed fees, copayments and FY2024 change.")


if __name__ == "__main__":
    main()
