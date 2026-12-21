#!/usr/bin/env python3
"""Compute population denominators from Table 3 of the population estimates."""
from datetime import date
import hashlib
import re
import pandas as pd
import numpy as np
import openpyxl

from paths import INPUTS, TABLES as T, POPULATION as P

AGES = [f'{x}-{x+4}歳' for x in range(10, 55, 5)]
CLASSES = ['LEP', 'DNG0.5', 'DNG1']


def long_sheet(ws):
    rows = list(ws.values)
    header = next(r for r in rows if r[0] == 'Age groups')
    cols = {
        j: int(re.search(r'20[0-9]{2}', str(v))[0])
        for j, v in enumerate(header) if re.search(r'^20[0-9]{2}年?$', str(v))
    }
    out = {}
    for row in rows:
        m = re.fullmatch(r'\s*(\d+)\s*～\s*(\d+)\s*(?:歳)?\s*', str(row[0]))
        if m:
            age = f'{int(m[1])}-{int(m[2])}歳'
            if age in AGES:
                for j, y in cols.items():
                    out[y, age] = int(row[j]) * 1000  # published unit: thousand persons
    return out


def main():
    manifest = []
    for name, expected in sorted(INPUTS["population"].items()):
        p = P / name
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        assert digest == expected, p.name
        manifest.append(dict(
            file=p.name,
            sha256=digest,
            role='cross-check only' if p.name.startswith('pop2020') else 'denominator'
        ))
    pd.DataFrame(manifest).to_csv(T / 'source_manifest_population.csv', index=False, encoding='utf-8-sig', lineterminator='\n')
    w = openpyxl.load_workbook(
        P / 'pop_longterm2000-2020_t3_000013168603.xlsx',
        read_only=True,
        data_only=True
    )
    old = long_sheet(w['総人口　女（2000年～2015年）'])
    new = long_sheet(w['総人口　女（2015年～2020年）'])
    assert all(old[2015, a] == new[2015, a] for a in AGES)
    recent = {}
    wr = openpyxl.load_workbook(P / 'pop2024_t3_000040268912.xlsx', read_only=True, data_only=True)
    for row in wr['第３表'].values:
        if row[7:9] == ('総人口', '女') and row[10] == '人口':
            assert row[11] == '千人'
            m = re.fullmatch(r'(\d+)歳～(\d+)歳', str(row[9]))
            if m and f'{m[1]}-{m[2]}歳' in AGES:
                for j, y in enumerate(range(2020, 2025), 12):
                    recent[y, f'{m[1]}-{m[2]}歳'] = int(row[j]) * 1000
    assert all(new[2020, a] == recent[2020, a] for a in AGES)
    pop = {(y, a): (old if y == 2014 else new if y <= 2020 else recent)[y, a] for y in range(2014, 2025) for a in AGES}
    assert [pop[y, '10-14歳'] // 1000 for y in [2014, 2015, 2020, 2024]] == [2786, 2741, 2620, 2528]
    d = pd.read_csv(T / 't2_age_share_by_year.csv')
    d = d[d.scope == 'combined']
    assert not d.duplicated(['year', 'age']).any()
    out = []
    qc = []
    t1 = pd.read_csv(T / 't1_class_by_year.csv')
    t1 = t1[t1.scope == 'combined']
    for y in range(2014, 2025):
        x = d[d.year == y].set_index('age')
        assert set(AGES) <= set(x.index)
        days = (date(y + 1, 4, 1) - date(y, 4, 1)).days
        for age in ['10-54歳'] + AGES:
            n = sum(pop[y, a] for a in AGES) if age == '10-54歳' else pop[y, age]
            vals = {c: float(x.loc[AGES, c].sum()) if age == '10-54歳' else float(x.loc[age, c]) for c in CLASSES}
            vals['all'] = sum(vals.values())
            for c, v in vals.items():
                out.append(dict(
                    year=y,
                    age=age,
                    **{'class': c},
                    treatment_months=v,
                    female_population=n,
                    days_in_FY=days,
                    pop_equiv_use=v * 28 / (days * n)
                ))
        for c in CLASSES:
            total = float(t1[(t1.year == y) & (t1['class'] == c)].person_months.iloc[0])
            inside = float(x.loc[AGES, c].sum())
            outside = float(x.loc[~x.index.isin(AGES), c].sum())
            assert np.isclose(inside + outside, total, rtol=1e-12, atol=1e-8)
            qc.append(dict(
                year=y,
                **{'class': c},
                all_age_treatment_months=total,
                inside_10_54=inside,
                outside_10_54=outside,
                outside_fraction=outside / total if total else np.nan
            ))
    rates = pd.DataFrame(out)
    assert len(rates) == 440
    rates.to_csv(T / 't13_population_equivalent_use.csv', index=False, encoding='utf-8-sig', lineterminator='\n')
    pd.DataFrame(qc).to_csv(T / 'qc_t13_outside_10_54.csv', index=False, encoding='utf-8-sig', lineterminator='\n')
    w.close()
    wr.close()
    print("PASS: 440 rows, overlaps, population anchors, hashes and fiscal-year dates")


if __name__ == '__main__':
    main()
