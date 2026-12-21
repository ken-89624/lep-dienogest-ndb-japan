"""Additional offline sensitivities. No changes to main aggregates or fixed assertions."""
import hashlib
import re
import pandas as pd
import numpy as np
import openpyxl

from paths import INPUTS


def run(source, save, norm, num, masked, classify, doses, scopes, main, aggregate_class, log):
    workbooks = sorted(source / name for name in INPUTS["ndb"])
    paths = [p for p in workbooks if p.parent.name == "r11_FY2024_内服_公費含む"]
    assert len(paths) == 4 and len(workbooks) == 36
    rows = []
    notes = []
    manifest = []
    # Inspect A1 mechanically, retaining exact text and source hash.
    for path in workbooks:
        rel = path.relative_to(source).as_posix()
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        note = str(ws.cell(1, 1).value or '')
        if 'r12_' in rel:
            year = 2025
        else:
            year = int(re.search(r'FY(\d{4})', rel).group(1))
        basis = 'start_of_period' if '集計対象期間当初' in norm(note) else ('post_change' if '変更後' in norm(note) else 'unspecified')
        notes.append(dict(year=year, source=rel, price_basis=basis, source_cell='A1', note=note))
        if path not in paths:
            wb.close()
            continue
        manifest.append(dict(file=rel, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        if '診療月別' in path.name:
            wb.close()
            continue  # monthly tables have no female breakdown
        it = ws.iter_rows(values_only=True)
        next(it)
        next(it)
        header = list(next(it))
        ages = list(next(it))
        hn = [norm(x) for x in header]

        def col(label):
            hit = [i for i, x in enumerate(hn) if x == label or (label == '総計' and x.startswith('総計'))]
            assert len(hit) == 1, (path, label, hit)
            return hit[0]
        ix = {x: col(x) for x in ['薬効分類', '医薬品名', '医薬品コード', '薬価', '総計']}
        female = []
        sex = None
        for i, x in enumerate(hn):
            if x in ['男', '男性']:
                sex = 'M'
            if x in ['女', '女性']:
                sex = 'F'
            if sex == 'F' and ages[i] is not None and '歳' in norm(ages[i]):
                female.append((i, norm(ages[i]).replace('~', '-').replace('〜', '-')))
        assert len(female) == 21
        drugclass = None
        for row in it:
            if row[ix['薬効分類']] is not None:
                drugclass = norm(row[ix['薬効分類']])
            if drugclass not in ['248', '249']:
                continue
            cl = classify(row[ix['医薬品名']])
            if cl is None:
                continue
            dose = doses[cl[1]]
            for i, age in female:
                q = num(row[i])
                rows.append(dict(
                    year=2024,
                    setting='院外' if '院外' in path.name else '院内',
                    source=rel,
                    drug_code=str(row[ix['医薬品コード']]),
                    drug_name=row[ix['医薬品名']],
                    age=age,
                    **{'class': cl[0]},
                    quantity=q,
                    masked=int(masked(row[i])),
                    tablets_28days=dose,
                    person_months=q / dose,
                    expenditure=q * num(row[ix['薬価']])
                ))
        wb.close()
    save(pd.DataFrame(notes), 'qc_price_basis')
    save(pd.DataFrame(manifest), 'source_manifest_public_expense')
    inc = pd.DataFrame(rows)
    save(inc, 'long_public_expense_fy2024')
    base = main[main.year == 2024]
    inc = scopes(inc)
    ages = [f'{x}-{x+4}歳' for x in range(10, 55, 5)]
    comparison = []

    def add(scope, metric, cl, age, unit, x, y):
        comparison.append(dict(
            year=2024,
            scope=scope,
            metric=metric,
            **{'class': cl},
            age=age,
            unit=unit,
            main_excluding_public=x,
            including_public=y,
            difference=y - x,
            difference_pct=100 * (y / x - 1) if x else np.nan
        ))
    for scope in ['combined', '院外', '院内']:
        x = base[base.scope == scope]
        y = inc[inc.scope == scope]
        xx = aggregate_class(x).loc[lambda table: table.scope == scope].set_index('class')
        yy = aggregate_class(y).loc[lambda table: table.scope == scope].set_index('class')
        for cl in ['LEP', 'DNG0.5', 'DNG1']:
            for metric, unit in [
                ('person_months', '28-day treatment equivalents'),
                ('share_LEP_DNG05', 'fraction'),
                ('share_all', 'fraction')
            ]:
                if cl == 'DNG1' and metric == 'share_LEP_DNG05':
                    continue
                add(scope, metric, cl, 'all', unit, xx.loc[cl, metric], yy.loc[cl, metric])
        for age in ages:

            def share(z):
                z = z[(z.age == age) & z['class'].isin(['LEP', 'DNG0.5'])]
                den = z.person_months.sum()
                return z.loc[z['class'] == 'DNG0.5', 'person_months'].sum() / den if den else np.nan
            add(scope, 'DNG05_share', 'DNG0.5', age, 'fraction', share(x), share(y))
        for cl in ['LEP', 'DNG0.5']:

            def cost(z):
                z = z[z['class'] == cl]
                return z.expenditure.sum() / z.person_months.sum()
            add(scope, 'mean_cost_28days', cl, 'all', 'JPY', cost(x), cost(y))
    save(pd.DataFrame(comparison), 't9_fy2024_public_expense_sensitivity')
    sensitivity = []
    for (year, scope, age), z in main[main.age.isin(ages)].groupby(['year', 'scope', 'age']):
        d = z[z['class'] == 'DNG0.5']
        l = z[z['class'] == 'LEP']
        d0 = d.person_months.sum()
        l0 = l.person_months.sum()
        dm = (d.masked * 999 / d.tablets_28days).sum()
        lm = (l.masked * 999 / l.tablets_28days).sum()

        def div(a, b):
            return a / b if b else np.nan
        low = div(d0, d0 + l0 + lm)
        high = div(d0 + dm, d0 + dm + l0)
        sensitivity.append(dict(
            year=year,
            scope=scope,
            age=age,
            DNG05_observed_pm=d0,
            LEP_observed_pm=l0,
            DNG05_masked_cells=d.masked.sum(),
            LEP_masked_cells=l.masked.sum(),
            DNG05_assumed_added_pm=dm,
            LEP_assumed_added_pm=lm,
            zero_share=div(d0, d0 + l0),
            all_999_share=div(d0 + dm, d0 + dm + l0 + lm),
            lower_share=low,
            upper_share=high,
            width_pp=100 * (high - low),
            scenario='0 or 999 tablets per suppressed cell; not guaranteed bounds'
        ))
    save(pd.DataFrame(sensitivity), 't10_masking_sensitivity')
    log('PASS: t9, t10 and mechanically extracted A1 price basis generated; 4 public-expense sources hashed')
