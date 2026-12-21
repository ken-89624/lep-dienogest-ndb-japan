#!/usr/bin/env python3
"""Independent reconstruction; does not import production population code."""
import calendar
import csv
import hashlib
import json
import math

import numpy as np
import openpyxl

from paths import INPUTS, QC, POPULATION as P, TABLES as T


def read_table(name):
    with (T / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


ages = [f'{i}-{i+4}歳' for i in range(10, 55, 5)]
w = openpyxl.load_workbook(P / 'pop_longterm2000-2020_t3_000013168603.xlsx', read_only=True, data_only=True)
# Independent fixed-cell extraction, deliberately distinct from production label parser.
old = {
    (y, a): w['総人口　女（2000年～2015年）'].cell(19 + i, y - 1997).value * 1000
    for i, a in enumerate(ages) for y in [2014, 2015]
}
new = {
    (y, a): w['総人口　女（2015年～2020年）'].cell(18 + i, y - 2012).value * 1000
    for i, a in enumerate(ages) for y in range(2015, 2021)
}
s = openpyxl.load_workbook(P / 'pop2024_t3_000040268912.xlsx', read_only=True, data_only=True)['第３表']
assert [s.cell(7, j).value for j in range(8, 18)] == [
    '人口区分',
    '性別',
    '年齢階級',
    '区分',
    '単位',
    '2020年',
    '2021年',
    '2022年',
    '2023年',
    '2024年'
]
recent = {}
for i, a in enumerate(ages, 119):
    assert [s.cell(i, j).value for j in [8, 9, 10, 11, 12]] == ['総人口', '女', a.replace('-', '歳～'), '人口', '千人']
    for y in range(2020, 2025):
        recent[y, a] = s.cell(i, y - 2007).value * 1000
for a in ages:
    assert old[2015, a] == new[2015, a] and new[2020, a] == recent[2020, a]
pop = {**old, **new, **recent}
assert [pop[y, '10-14歳'] for y in [2014, 2015, 2020, 2024]] == [2786000, 2741000, 2620000, 2528000]
d = read_table('t2_age_share_by_year.csv')
d = [r for r in d if r['scope'] == 'combined']
num = {(int(r['year']), r['age'], c): float(r[c]) for r in d for c in ['LEP', 'DNG0.5', 'DNG1']}
rows = read_table('t13_population_equivalent_use.csv')
assert len(rows) == 440
keys = set()
for r in rows:
    y = int(r['year'])
    a = r['age']
    c = r['class']
    key = (y, a, c)
    assert key not in keys
    keys.add(key)
    aa = ages if a == '10-54歳' else [a]
    cc = ['LEP', 'DNG0.5', 'DNG1'] if c == 'all' else [c]
    n = sum(pop[y, x] for x in aa)
    v = sum(num[y, x, k] for x in aa for k in cc)
    # FY leap day occurs in next calendar year (Jan-Mar).
    days = 365 + int(calendar.isleap(y + 1))
    for field, expected in [
        ('treatment_months', v),
        ('female_population', n),
        ('days_in_FY', days),
        ('pop_equiv_use', v / n * 28 / days)
    ]:
        assert math.isclose(float(r[field]), expected, rel_tol=1e-12, abs_tol=1e-12), (key, field)
assert keys == {(y, a, c) for y in range(2014, 2025) for a in ['10-54歳'] + ages for c in [
    'LEP',
    'DNG0.5',
    'DNG1',
    'all'
]}
qc = read_table('qc_t13_outside_10_54.csv')
assert len(qc) == 33
for r in qc:
    y = int(r['year'])
    c = r['class']
    inside = sum(num[y, a, c] for a in ages)
    outside = sum(float(x[c]) for x in d if int(x['year']) == y and x['age'] not in ages)
    for k, v in [
        ('inside_10_54', inside),
        ('outside_10_54', outside),
        ('all_age_treatment_months', inside + outside)
    ]:
        assert math.isclose(float(r[k]), v, rel_tol=1e-12, abs_tol=1e-8)
    if inside + outside:
        assert math.isclose(float(r['outside_fraction']), outside / (inside + outside), rel_tol=1e-12)
    else:
        assert r['outside_fraction'] == ''
w.close()
s.parent.close()
with (T / "source_manifest_population.csv").open(encoding="utf-8-sig") as stream:
    manifest = list(csv.DictReader(stream))
assert len(manifest) == 3
assert {r["file"]: r["sha256"] for r in manifest} == INPUTS["population"]
for row in manifest:
    assert hashlib.sha256((P / row["file"]).read_bytes()).hexdigest() == row["sha256"]

# Check the actual final Figure 2A lines, independently reconstructed from t2.
plotted = json.loads((QC / "figure_values_v14.json").read_text(encoding="utf-8"))["series"]
for year in range(2020, 2025):
    expected = [float(next(x for x in d if int(x["year"]) == year and x["age"] == age)["DNG05_share"]) * 100
                for age in ages]
    line = plotted[f"F2A/{year}"]
    np.testing.assert_array_equal(line["x"], range(9))
    np.testing.assert_array_equal(line["y"], expected)
print("PASS: 440 rows x 4 fields, 33 QC rows, overlaps, hashes and 45 final Figure 2A points.")
