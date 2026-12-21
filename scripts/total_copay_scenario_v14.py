"""Deterministic supplementary scenario; no rounding of payment amounts."""
import csv
import shutil
from dispensing_days_sensitivity import build_dispensing_detail

from paths import CONFIG, TABLES as T


def main():
    # Fixed scenario parameters are an input, also exported verbatim for audit.
    shutil.copyfile(CONFIG / "fee_points_scenario_v14.csv", T / "fee_points_scenario_v14.csv")
    with (T / 'fee_points_scenario_v14.csv').open(encoding='utf-8-sig') as f:
        fees = {(int(r['year']), r['item']): float(r['points']) for r in csv.DictReader(f)}
    with (T / 't4_cost.csv').open(encoding='utf-8-sig') as f:
        drugs = {
            (int(r['year']), r['class']): float(r['copay_30pct'])
            for r in csv.DictReader(f)
            if r['scope'] == 'combined' and r['ingredient'] == 'all' and r['regimen'] == 'all'
        }
    weighted_points = build_dispensing_detail()
    rows = []
    for cls, y in [('LEP', 2014), ('LEP', 2024), ('DNG0.5', 2024)]:
        for days in [28, 84]:
            def fee(key):
                return fees[y, key]

            # The scenario uses JPY 10 per point and a 30% copayment.
            visit = sum(fee(k) for k in ['revisit', 'outpatient_management', 'prescription']) * 3 / (days / 28)
            if y == 2014:
                variable = (weighted_points if days == 28 else fee('dispensing_84')) + fee('history')
            else:
                variable = fee('preparation') + fee('management_' + str(days)) + fee('guidance')
            pharmacy = (fee('pharmacy_basic') + variable) * 3 / (days / 28)
            drug = drugs[y, cls]
            total = drug + visit + pharmacy
            rows.append(dict(
                row_type='scenario',
                drug_class=cls,
                year=y,
                prescription_days=days,
                drug_copay_jpy=drug,
                visit_copay_jpy=visit,
                dispensing_copay_jpy=pharmacy,
                total_copay_jpy=total,
                drug_share_pct=drug / total * 100,
                total_change_pct='',
                drug_only_change_pct='',
                reference_fee_jpy=''
            ))
    for r in rows:
        if r['drug_class'] == 'LEP' and r['year'] == 2024:
            base = next(x for x in rows if x['drug_class'] == 'LEP' and x['year'] == 2014 and x['prescription_days'] == r['prescription_days'])
            r['total_change_pct'] = (r['total_copay_jpy'] / base['total_copay_jpy'] - 1) * 100
            r['drug_only_change_pct'] = (r['drug_copay_jpy'] / base['drug_copay_jpy'] - 1) * 100
    # Reference only: 30% of JPY 10 per point, paid once per three calendar months.
    visit_charge = fees[2024, 'gynecological_management'] * 10 * 0.30
    ref = {k: '' for k in rows[0]}
    ref.update(row_type='reference_only', drug_class='gynecological_management',
               year=2024, reference_fee_jpy=visit_charge * 28 / 91.25)
    rows.append(ref)
    with (T / 't14_total_copay_scenario.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    print("Created t14 with six scenarios and one reference fee.")


if __name__ == '__main__':
    main()
