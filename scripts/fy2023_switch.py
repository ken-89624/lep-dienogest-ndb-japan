"""FY2023 population sensitivity and baseline comparison, offline only."""
import csv
import hashlib
import io
import json

import numpy as np
import pandas as pd

from paths import REFERENCE


def other_years_digest(path):
    """Match every archived field, preserving duplicate rows but ignoring row order."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        header = next(rows)
        # Files with no year or source columns are compared in full.
        if "year" in header:
            index = header.index("year")
            rows = (row for row in rows if row[index] != "2023")
        elif "file" in header or "source" in header:
            index = header.index("file" if "file" in header else "source")
            rows = (row for row in rows if "FY2023" not in row[index])
        payload = json.dumps([header, sorted(rows)], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compare_other_years(tables, log):
    expected = REFERENCE["historical_except_fy2023"]
    assert len(expected) == 20
    for name, digest in expected.items():
        assert other_years_digest(tables / name) == digest, name
    log("PASS: all 20 historical CSVs agree outside FY2023")


def run(a, main, save, scopes, aggregate_class, annual_tables, tables, log):
    ages = [f"{x}-{x+4}歳" for x in range(10, 55, 5)]
    inc = scopes(a[a.population == 'fy2023_public_included'])
    base = main[main.year == 2023]
    records = []
    for scope in ['combined', '院外', '院内']:
        x = base[base.scope == scope]
        y = inc[inc.scope == scope]
        xx = aggregate_class(x).loc[lambda table: table.scope == scope].set_index('class')
        yy = aggregate_class(y).loc[lambda table: table.scope == scope].set_index('class')

        def add(metric, cl, age, unit, v, w):
            records.append(dict(
                year=2023,
                scope=scope,
                metric=metric,
                **{'class': cl},
                age=age,
                unit=unit,
                main_excluding_public=v,
                including_public=w,
                difference=w - v,
                difference_pct=100 * (w / v - 1) if v else np.nan
            ))
        for cl in ['LEP', 'DNG0.5', 'DNG1']:
            for metric, unit in [
                ('person_months', '28-day treatment equivalents'),
                ('share_LEP_DNG05', 'fraction'),
                ('share_all', 'fraction')
            ]:
                if cl == 'DNG1' and metric == 'share_LEP_DNG05':
                    continue
                add(metric, cl, 'all', unit, xx.loc[cl, metric], yy.loc[cl, metric])
        for age in ages:

            def share(z):
                b = z[z.age == age].groupby('class').person_months.sum()
                return b['DNG0.5'] / (b.LEP + b['DNG0.5'])
            add('DNG05_share', 'DNG0.5', age, 'fraction', share(x), share(y))
        for cl in ['LEP', 'DNG0.5']:

            def cost(z):
                b = z[z['class'] == cl]
                return b.expenditure.sum() / b.person_months.sum()
            add('mean_cost_28days', cl, 'all', 'JPY', cost(x), cost(y))
    save(pd.DataFrame(records), 't11_fy2023_public_expense_sensitivity')
    # Rebuild the historical inclusive series directly from the same input workbooks.
    # Retain the original row order and the CSV round trip used by the old comparison.
    historical = a[((a.population == "main") & (a.year != 2023)) |
                   (a.population == "fy2023_public_included")]
    before_tables = annual_tables(scopes(historical))
    comparison = []
    specs = {
        't1_class_by_year': (['class'], ['person_months', 'share_LEP_DNG05', 'share_all']),
        't2_age_share_by_year': (['age'], ['DNG05_share']),
        't3_generic_share': (['class', 'ingredient', 'regimen'], ['generic_share']),
        't4_cost': (['class', 'ingredient', 'regimen'], [
            'mean_cost_28days', 'copay_30pct', 'originator_mean_cost_28days',
            'originator_copay_30pct', 'generic_mean_cost_28days', 'generic_copay_30pct'
        ]),
        't7_lep_composition': (['ingredient', 'regimen'], ['share'])
    }
    assert set(REFERENCE["historical_with_fy2023"]) == {name + ".csv" for name in specs}
    for name, (keys, metrics) in specs.items():

        def pick(p):
            z = pd.read_csv(p)
            z = z[(z.year == 2023) & (z.scope == 'combined')]
            if name.startswith('t2_'):
                z = z[z.age.isin(ages)]
            if name.startswith('t4_'):
                z = z[(z.ingredient == 'all') & (z.regimen == 'all')]
            return z.set_index(keys)
        filename = name + ".csv"
        data = before_tables[name].to_csv(index=False, lineterminator="\n").encode("utf-8-sig")
        assert hashlib.sha256(data).hexdigest() == REFERENCE["historical_with_fy2023"][filename], name
        before = pick(io.BytesIO(data))
        after = pick(tables / filename)
        assert before.index.equals(after.index), (name, 'keys changed')
        for key, b in before.iterrows():
            key = key if isinstance(key, tuple) else (key,)
            v = after.loc[key if len(keys) > 1 else key[0]]
            for metric in metrics:
                # Originator/generic cost strata are requested for LEP only.
                if name.startswith('t4_') and key[0] != 'LEP' and metric.startswith(('originator_', 'generic_')):
                    continue
                comparison.append(dict(
                    table=name,
                    year=2023,
                    scope='combined',
                    **dict(zip(keys, key)),
                    metric=metric,
                    before=b[metric],
                    after=v[metric],
                    difference=v[metric] - b[metric]
                ))
    c = pd.DataFrame(comparison)
    save(c, 'qc_fy2023_switch_before_after')
    lep = c[(c.table == 't1_class_by_year') & (c['class'] == 'LEP') & (c.metric == 'person_months')].iloc[0]
    assert abs(lep.after / lep.before - 1) < 0.03, ('Possible FY2023 double counting', lep.to_dict())
    log(f'PASS: FY2023 LEP treatment equivalents change {100*(lep.after/lep.before-1):.6f}% (<3%; no doubling)')
    compare_other_years(tables, log)
    log('PASS: FY2023 t11 sensitivity and before/after comparison generated; all baseline tables checked outside FY2023')
