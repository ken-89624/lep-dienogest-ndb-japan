"""Independent recalculation from author-specified fixed points and original t4."""
import csv
import math

from paths import TABLES as T


def read(name):
    with (T / name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
d = read('t4_cost.csv')
result = read('t14_total_copay_scenario.csv')
assert len(result) == 7
# Recompute treatment-month weights from tablet quantities, independently of t7.
products = [r for r in read('t5_product_price.csv') if
            (r['scope'], r['year'], r['class']) == ('combined', '2014', 'LEP')]
assert len(products) == 3 and {r['ingredient'] for r in products} == {'NET/EE 0.035', 'NET/EE 0.02', 'DRSP/EE'}
months = [(float(r['quantity']) / 21, 71) if r['ingredient'].startswith('NET/') else
          (float(r['quantity']) / 28, 81) for r in products]
weighted = sum(n * point for n, point in months) / sum(n for n, point in months)
expected = {}
seen = set()
for r in result[:6]:
    y = int(r['year'])
    days = int(r['prescription_days'])
    cls = r['drug_class']
    key = (cls, y, days)
    assert key not in seen
    seen.add(key)
    matches = [x for x in d if x['year'] == str(y) and x['class'] == cls and x['scope'] == 'combined' and x['ingredient'] == 'all' and x['regimen'] == 'all']
    assert len(matches) == 1
    drug = float(matches[0]['copay_30pct'])
    months = days // 28
    visit = ({2014: 72 + 52 + 68, 2024: 75 + 52 + 60}[y]) * 10 * 0.3 / months
    pharmacy = ((41 + {28: weighted, 84: 89}[days] + 41) if y == 2014 else (45 + 24 + {28: 50, 84: 60}[days] + 45)) * 10 * 0.3 / months
    total = drug + visit + pharmacy
    expected[key] = total
    for col, value in [
        ('drug_copay_jpy', drug),
        ('visit_copay_jpy', visit),
        ('dispensing_copay_jpy', pharmacy),
        ('total_copay_jpy', total),
        ('drug_share_pct', drug / total * 100)
    ]:
        assert math.isclose(float(r[col]), value, rel_tol=1e-12), (key, col)
    if cls == 'LEP' and y == 2024:
        assert math.isclose(
            float(r['total_change_pct']),
            (total / expected[cls, 2014, days] - 1) * 100,
            rel_tol=1e-12
        )
        old = next(x for x in d if x['year'] == '2014' and x['class'] == 'LEP' and x['scope'] == 'combined' and x['ingredient'] == 'all' and x['regimen'] == 'all')
        assert math.isclose(
            float(r['drug_only_change_pct']),
            (drug / float(old['copay_30pct']) - 1) * 100,
            rel_tol=1e-12
        )
assert seen == {(c, y, n) for c, y in [('LEP', 2014), ('LEP', 2024), ('DNG0.5', 2024)] for n in [28, 84]}
ref = result[-1]
assert (ref['row_type'], ref['drug_class'], ref['year']) == (
    'reference_only',
    'gynecological_management',
    '2024'
)
assert math.isclose(float(ref['reference_fee_jpy']), 250 * 10 * 0.30 * 28 / (365 / 4), rel_tol=1e-12)
assert not ref['total_copay_jpy']
# Independently freeze all configuration points, including annotation alternatives.
fixed = {
    (2014, 'revisit'): 72,
    (2014, 'outpatient_management'): 52,
    (2014, 'prescription'): 68,
    (2014, 'pharmacy_basic'): 41,
    (2014, 'dispensing_21'): 71,
    (2014, 'dispensing_28'): 81,
    (2014, 'dispensing_84'): 89,
    (2014, 'history'): 41,
    (2014, 'history_alternative'): 34,
    (2024, 'revisit'): 75,
    (2024, 'outpatient_management'): 52,
    (2024, 'prescription'): 60,
    (2024, 'pharmacy_basic'): 45,
    (2024, 'preparation'): 24,
    (2024, 'management_28'): 50,
    (2024, 'management_84'): 60,
    (2024, 'guidance'): 45,
    (2024, 'guidance_alternative'): 59,
    (2024, 'gynecological_management'): 250
}
assert {(int(r['year']), r['item']): float(r['points']) for r in read('fee_points_scenario_v14.csv')} == fixed
print('PASS independent fixed-point recalculation: six scenarios, two changes, reference-only fee, configuration')
