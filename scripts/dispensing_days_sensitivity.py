"""FY2014 LEP dispensing fees by scheduled dosing days. No rounding of payment amounts."""
import csv
import math

from paths import STUDY_CONFIG, TABLES as T


# One tablet on each dosing day. Cyclic DRSP/EE includes four placebo tablets.
TABLETS = {("NET/EE 0.035", "cyclic"): 21, ("NET/EE 0.02", "cyclic"): 21,
           ("DRSP/EE", "cyclic"): 28}
FEE_BY_DAYS = {21: "dispensing_21", 28: "dispensing_28"}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def build_dispensing_detail():
    fees = {(int(r["year"]), r["item"]): int(r["points"])
            for r in read(STUDY_CONFIG / "fee_points_scenario_v14.csv")}
    drugs = {int(r["year"]): float(r["copay_30pct"]) for r in read(T / "t4_cost.csv")
             if r["scope"] == "combined" and r["class"] == "LEP"
             and r["ingredient"] == "all" and r["regimen"] == "all"}
    mix = [r for r in read(T / "t7_lep_composition.csv")
           if r["year"] == "2014" and r["scope"] == "combined"]
    if len(mix) != len(TABLETS) or {(r["ingredient"], r["regimen"]) for r in mix} != TABLETS.keys():
        raise ValueError("Unexpected FY2014 combined LEP composition")

    days = 28  # Prescription interval stays fixed, including tablet-free days.
    common = dict(drug_class="LEP", year=2014, scope="combined", prescription_days=days)
    rows = []
    for r in mix:
        tablets = TABLETS[r["ingredient"], r["regimen"]]
        dosing_days = tablets
        rows.append(dict(
            row_type="ingredient", **common, ingredient=r["ingredient"], regimen=r["regimen"],
            tablets_28days=tablets, dosing_days=dosing_days,
            dispensing_points=fees[2014, FEE_BY_DAYS[dosing_days]],
            person_months=float(r["person_months"]), share=float(r["share"]),
        ))
    share = math.fsum(r["share"] for r in rows)
    if not math.isclose(share, 1, rel_tol=1e-12):
        raise ValueError("FY2014 treatment-month shares must sum to one")
    points = math.fsum(r["dispensing_points"] * r["share"] for r in rows)

    # JPY 10 per point at a 30% patient share, per 28-day treatment-month.
    def copay(year, *items):
        return sum(fees[year, item] for item in items) * 3 / (days / 28)

    visit_items = ("revisit", "outpatient_management", "prescription")
    visit = copay(2014, *visit_items)
    pharmacy = (fees[2014, "pharmacy_basic"] + points + fees[2014, "history"]) * 3 / (days / 28)
    total = drugs[2014] + visit + pharmacy
    comparator = (drugs[2024] + copay(2024, *visit_items)
                  + copay(2024, "pharmacy_basic", "preparation", "management_28", "guidance"))
    weighted = dict(
        row_type="weighted", **common, ingredient="all", regimen="all",
        tablets_28days="", dosing_days="", dispensing_points=points,
        person_months=math.fsum(r["person_months"] for r in rows), share=share,
        drug_copay_jpy=drugs[2014], visit_copay_jpy=visit, dispensing_copay_jpy=pharmacy,
        total_copay_jpy=total, drug_share_pct=drugs[2014] / total * 100,
        fy2024_total_copay_jpy=comparator, total_change_pct=(comparator / total - 1) * 100,
    )
    with (T / "t16_dispensing_days_sensitivity.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=weighted, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        writer.writerow(weighted)
    return points


def main():
    build_dispensing_detail()
    print("Created t16 with three FY2014 LEP ingredients and one weighted comparison.")


if __name__ == "__main__":
    main()
