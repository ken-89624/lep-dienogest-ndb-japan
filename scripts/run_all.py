#!/usr/bin/env python3
"""Offline NDB descriptive analysis. Run from any directory with python3.
All quantities are published tablet quantities, not unique patient counts.
"""
import hashlib
import re
import unicodedata

import numpy as np
import openpyxl
import pandas as pd

import fy2023_switch
import sensitivity_additions
from paths import INPUTS, NDB as SOURCE, OUTPUT as OUT, TABLES as TABLE

DOSES = {
    'NET/EE 0.035': 21.0,
    'NET/EE 0.02': 21.0,
    'DRSP/EE': 28.0,
    'LNG/EE': 21.0,
    'E4/DRSP': 28.0,
    'DNG': 56.0
}
logs = []


def log(s):
    print(s, flush=True)
    logs.append(str(s))
    (OUT / 'run_log.txt').write_text('\n'.join(logs) + '\n', encoding='utf-8')


def norm(v):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', str(v or '')))


def masked(v):
    return isinstance(v, str) and norm(v) in ['-', '‐', '－', '−', '–', '—', '―']


def num(v):
    if masked(v) or v is None:
        return 0.0
    return float(str(v).replace(',', ''))


def classify(name):
    n = norm(name)
    if any(x in n for x in ['ジエノゲスト', 'ディナゲスト']):
        if '0.5mg' in n:
            return 'DNG0.5', 'DNG', 'continuous'
        if '1mg' in n:
            return 'DNG1', 'DNG', 'continuous'
    if any(x in n for x in ['ルナベル', 'フリウェル']):
        if 'ULD' in n:
            return 'LEP', 'NET/EE 0.02', 'cyclic'
        if 'LD' in n:
            return 'LEP', 'NET/EE 0.035', 'cyclic'
    if any(x in n for x in ['ヤーズ', 'ドロエチ']):
        return 'LEP', 'DRSP/EE', 'flexible' if 'フレックス' in n else 'cyclic'
    if 'ジェミーナ配合錠' in n:
        return 'LEP', 'LNG/EE', 'cyclic_or_extended'
    if 'アリッサ配合錠' in n:
        return 'LEP', 'E4/DRSP', 'cyclic'
    return None


def save(df, name):
    df.to_csv(TABLE / (name + '.csv'), index=False, encoding='utf-8-sig', lineterminator='\n')


def scopes(df):
    return pd.concat([df.assign(scope=df['setting']), df.assign(scope='combined')], ignore_index=True)


def aggregate_class(df):
    keys = ['year', 'scope']
    a = df.groupby(keys + ['class'], as_index=False)[['quantity', 'person_months']].sum()
    # Explicit zero rows for classes absent before launch.
    idx = pd.MultiIndex.from_product(
        [sorted(df.year.unique()), ['combined', '院外', '院内'], ['LEP', 'DNG0.5', 'DNG1']],
        names=keys + ['class']
    )
    a = a.set_index(keys + ['class']).reindex(idx, fill_value=0).reset_index()
    total = a.groupby(keys).person_months.transform('sum')
    den = a.person_months.where(
        a['class'].isin(['LEP', 'DNG0.5']),
        0
    ).groupby([a[k] for k in keys]).transform('sum')
    a['share_LEP_DNG05'] = np.where(a['class'] != 'DNG1', a.person_months / den, np.nan)
    a['share_all'] = a.person_months / total
    return a


def annual_tables(main):
    """Create the same five annual tables for either FY2023 source definition."""
    t1 = aggregate_class(main)
    t2 = main.pivot_table(
        index=['year', 'scope', 'age'],
        columns='class',
        values='person_months',
        aggfunc='sum',
        fill_value=0
    ).reset_index()
    t2.columns.name = None
    t2['DNG05_share'] = t2['DNG0.5'] / (t2.LEP + t2['DNG0.5'])
    t2['P_monotherapy_share_all'] = (t2['DNG0.5'] + t2.DNG1) / (t2.LEP + t2['DNG0.5'] + t2.DNG1)
    gen = []
    cost = []
    for (year, scope), block in main.groupby(['year', 'scope']):
        groups = [(c, 'all', 'all', b) for c, b in block.groupby('class')]
        lep = block[block['class'] == 'LEP']
        groups += [('LEP', i, 'all', b) for i, b in lep.groupby('ingredient')]
        groups += [('LEP', i, r, b) for (i, r), b in lep.groupby(['ingredient', 'regimen'])]
        for c, i, r, b in groups:
            pm = b.person_months.sum()
            gpm = b.loc[b.generic == 1, 'person_months'].sum()
            gen.append(dict(
                year=year,
                scope=scope,
                **{'class': c},
                ingredient=i,
                regimen=r,
                generic_share=gpm / pm if pm else np.nan,
                person_months=pm
            ))
            rec = dict(
                year=year,
                scope=scope,
                **{'class': c},
                ingredient=i,
                regimen=r,
                person_months=pm,
                mean_cost_28days=b.expenditure.sum() / pm if pm else np.nan
            )
            rec['copay_30pct'] = 0.3 * rec['mean_cost_28days']
            for flag, label in [(0, 'originator'), (1, 'generic')]:
                sub = b[b.generic == flag]
                p = sub.person_months.sum()
                rec[label + '_mean_cost_28days'] = sub.expenditure.sum() / p if p else np.nan
                rec[label + '_copay_30pct'] = 0.3 * rec[label + '_mean_cost_28days']
            prices = (b.price * b.tablets_28days)
            rec['product_min_cost_28days'] = prices.min()
            rec['product_max_cost_28days'] = prices.max()
            cost.append(rec)
    t4 = pd.DataFrame(cost)
    t7 = main[main['class'] == 'LEP'].groupby(
        ['year', 'scope', 'ingredient', 'regimen'],
        as_index=False
    ).person_months.sum()
    t7['share'] = t7.person_months / t7.groupby(['year', 'scope']).person_months.transform('sum')
    return {
        "t1_class_by_year": t1,
        "t2_age_share_by_year": t2,
        "t3_generic_share": pd.DataFrame(gen),
        "t4_cost": t4,
        "t7_lep_composition": t7,
    }


def run():
    logs.clear()
    rows = []
    monthly = []
    excluded = []
    checks = []
    manifest = []
    TABLE.mkdir(parents=True, exist_ok=True)
    # Explicit source roles: 22 annual main + 2 monthly + 6 reference + 2 FY2023 sensitivity.
    main_files = [SOURCE / f'r{y-2013:02d}_FY{y}_{setting}.xlsx' for y in range(2014, 2023) for setting in ['院内', '院外']]
    main_files += [SOURCE / 'r10_FY2023_公費含まない' / f'r10_FY2023_{setting}_公費含まない.xlsx' for setting in ['院内', '院外']]
    main_files += sorted(SOURCE / name for name in INPUTS["ndb"] if name.startswith("r11_FY2024_内服_公費含まない/"))
    reference_files = sorted(SOURCE / name for name in INPUTS["ndb"] if name.startswith("r12_"))
    fy2023_included_files = [SOURCE / f'r10_FY2023_{setting}.xlsx' for setting in ['院内', '院外']]
    assert len(main_files) == 24 and len(reference_files) == 6
    files = sorted(main_files + reference_files + fy2023_included_files)
    assert len(files) == 32 and len(set(files)) == 32, f'Expected 32 distinct selected files, found {len(files)}'
    assert all(p.is_file() for p in files)
    log("FY2023 main series excludes public-expense-only claims. The parallel inclusive release is used for sensitivity checks.")
    for path in files:
        rel = path.relative_to(SOURCE).as_posix()
        is_month = '診療月別' in rel
        ref = 'r12_' in rel
        year = int(re.search(r'FY(\d{4})', rel).group(1)) if not ref else 2025
        period = re.search(r'2025-\d{2}', rel).group(0) if ref else f'FY{year}'
        setting = '院外' if '院外' in rel else '院内'
        manifest.append({'file': rel, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        if path in main_files and year == 2023:
            assert '※公費レセプトは除く' in str(ws.cell(1, 1).value), rel
            log(f'{rel}: A1 exclusion note confirmed')
        it = ws.iter_rows(values_only=True)
        next(it)
        next(it)
        h = list(next(it))
        ages = list(next(it))
        hn = [norm(x) for x in h]

        def col(label):
            matches = [i for i, x in enumerate(hn) if x == label or (label == '総計' and x.startswith('総計'))]
            assert len(matches) == 1, (rel, label, matches)
            return matches[0]
        cols = {k: col(k) for k in ['薬効分類', '医薬品コード', '医薬品名', '薬価基準収載医薬品コード', '薬価', '後発品区分', '総計']}
        female = []
        male = []
        sex = None
        for i, x in enumerate(hn):
            if x in ['男', '男性']:
                sex = 'M'
            if x in ['女', '女性']:
                sex = 'F'
            if ages[i] is not None and '歳' in norm(ages[i]):
                assert sex is not None
                (female if sex == 'F' else male).append((
                    i,
                    norm(ages[i]).replace('~', '-').replace('〜', '-')
                ))
        if not is_month:
            assert len(female) == len(male) == (19 if year <= 2015 else 21), (rel, female)
        monthcols = [
            (i, int(re.fullmatch(r'(\d+)月', x).group(1)))
            for i, x in enumerate(hn) if re.fullmatch(r'\d+月', x)
        ]
        if is_month:
            assert len(monthcols) == 12
        drugclass = None
        count = 0
        selected = 0
        for row in it:
            if row[cols['薬効分類']] is not None:
                drugclass = norm(row[cols['薬効分類']])
            if not row[cols['医薬品名']]:
                continue
            count += 1
            if drugclass not in ['248', '249']:
                continue
            name = row[cols['医薬品名']]
            cl = classify(name)
            d = {
                'year': year,
                'period': period,
                'population': 'public_expense_included_3months' if ref else ('fy2023_public_included' if path in fy2023_included_files else 'main'),
                'setting': setting,
                'source': rel,
                'drug_class': drugclass,
                'drug_code': str(row[cols['医薬品コード']]),
                'drug_name': name,
                'price_code': str(row[cols['薬価基準収載医薬品コード']]),
                'price': num(row[cols['薬価']]),
                'generic': int(num(row[cols['後発品区分']])),
                'selective': int('(選)' in norm(name))
            }
            assert d['generic'] in [0, 1]
            if cl is None:
                excluded.append({
                    **d,
                    'table_type': 'monthly' if is_month else 'age',
                    'potential_combination': int('配合錠' in norm(name))
                })
                continue
            selected += 1
            d.update(zip(['class', 'ingredient', 'regimen'], cl))
            d['tablets_28days'] = DOSES[cl[1]]
            if is_month:
                for i, m in monthcols:
                    monthly.append({
                        **d,
                        'month': f'{2024 if m>=4 else 2025}-{m:02d}',
                        'quantity': num(row[i]),
                        'masked': int(masked(row[i]))
                    })
            else:
                total = num(row[cols['総計']])
                sexsum = sum(num(row[i]) for i, _ in female + male)
                checks.append({
                    **d,
                    'published_total': total,
                    'total_masked': int(masked(row[cols['総計']])),
                    'female_sum': sum(num(row[i]) for i, _ in female),
                    'male_sum': sum(num(row[i]) for i, _ in male),
                    'sex_sum': sexsum,
                    'difference': total - sexsum,
                    'female_masked_cells': sum(masked(row[i]) for i, _ in female),
                    'male_masked_cells': sum(masked(row[i]) for i, _ in male)
                })
                for i, age in female:
                    rows.append({**d, 'age': age, 'quantity': num(row[i]), 'masked': int(masked(row[i]))})
        log(f'{rel}: rows={count}, classified_product_rows={selected}, female_age_groups={len(female)}')
        wb.close()
    a = pd.DataFrame(rows)
    q = pd.DataFrame(checks)
    m = pd.DataFrame(monthly)
    a['person_months'] = a.quantity / a.tablets_28days
    a['expenditure'] = a.quantity * a.price
    save(a, 'long_product_age')
    save(pd.DataFrame(excluded), 'qc_excluded_248_249')
    save(q, 'qc_total_check')
    save(pd.DataFrame(manifest), 'source_manifest')
    mask = a.groupby(['year', 'period', 'population', 'setting', 'drug_code', 'drug_name', 'selective'], as_index=False).agg(
        female_masked_cells=('masked', 'sum'),
        female_cells=('masked', 'size'),
        observed_female_quantity=('quantity', 'sum')
    )
    save(mask, 'qc_masked_cells')
    save(
        m.groupby(
            ['year', 'setting', 'drug_code', 'drug_name', 'selective'],
            as_index=False
        ).agg(monthly_masked_cells=('masked', 'sum')),
        'qc_monthly_masked_cells'
    )

    # Four fixed checks on the FY2023 inclusive release.
    z = q[(q.population == 'fy2023_public_included') & (q.setting == '院外')]
    v = z[z.drug_name.map(norm).isin(['ジエノゲスト錠0.5mg「モチダ」', 'ディナゲスト錠0.5mg'])].published_total.sum()
    assert abs(v - 47794629) <= 1, ('FY2023 total', v)
    z = a[(a.population == 'fy2023_public_included') & (a.setting == '院外')]
    for cls, age, expected in [
        ('DNG0.5', '10-14歳', 1064578),
        ('DNG0.5', '45-49歳', 7222239),
        ('LEP', '20-24歳', 33502297)
    ]:
        v = z[(z['class'] == cls) & (z.age == age)].quantity.sum()
        assert abs(v - expected) < 0.01, (cls, age, v, expected)
    log('PASS: all four fixed FY2023 assertions (inclusive release)')
    for setting, expected in [('院外', 47137026), ('院内', 21827170)]:
        z = q[(q.year == 2023) & (q.population == 'main') & (q.setting == setting)]
        v = z[z.drug_name.map(norm).isin(['ジエノゲスト錠0.5mg「モチダ」', 'ディナゲスト錠0.5mg'])].published_total.sum()
        assert abs(v - expected) <= 1, ('FY2023 excluding public independent total', setting, v, expected)
        log(f'PASS: FY2023 excluding public independent DNG0.5 total {setting}={v}')
    names = sorted(a[(a.year == 2014) & (a['class'] == 'LEP')].drug_name.unique())
    assert set(map(norm, names)) == {'ルナベル配合錠LD', 'ルナベル配合錠ULD', 'ヤーズ配合錠'}, names
    assert a[a['class'] == 'DNG0.5'].year.min() == 2020
    log(f'PASS: FY2014 LEP={names}; DNG0.5 first FY2020')

    # Keep the 2025 reference estimates outside the main annual series.
    main = scopes(a[a.population == 'main'])
    for name, frame in annual_tables(main).items():
        save(frame, name)
    ref = scopes(a[a.population == 'public_expense_included_3months'])
    r = aggregate_class(ref)
    r = r.drop(columns=['quantity', 'person_months'])
    r['population'] = '2025 Apr-Jun; public expense included'
    save(r, 'reference_2025AprJun_shares')
    keys = [
        'year',
        'scope',
        'drug_code',
        'drug_name',
        'price_code',
        'price',
        'generic',
        'selective',
        'class',
        'ingredient',
        'regimen',
        'tablets_28days'
    ]
    t5 = main.groupby(keys, as_index=False)[['quantity', 'person_months']].sum()
    t5['cost_28days'] = t5.price * t5.tablets_28days
    t5['copay_30pct'] = t5.cost_28days * 0.3
    save(t5, 't5_product_price')

    # Monthly tables have no sex breakdown. Retain the four comparison groups.
    m = m[
        m.ingredient.str.startswith('NET/EE')
        | ((m.ingredient == 'DRSP/EE') & (m.regimen == 'cyclic'))
        | m['class'].isin(['DNG0.5', 'DNG1'])
    ].copy()
    m['group'] = np.where(
        m.ingredient.str.startswith('NET/EE'),
        'NET/EE',
        np.where(m['class'] == 'LEP', 'DRSP/EE cyclic', m['class'])
    )
    m['status'] = np.where(
        m.selective == 1,
        'selective_originator',
        np.where(m.generic == 1, 'generic', 'originator')
    )
    ms = scopes(m)
    ms = ms[ms.scope.isin(['combined', '院外'])]
    t6 = ms.groupby(['scope', 'month', 'group', 'status'], as_index=False).agg(
        quantity=('quantity', 'sum'),
        masked_cells=('masked', 'sum')
    )
    share = ms.assign(originator_quantity=np.where(ms.generic == 0, ms.quantity, 0)).groupby(
        ['scope', 'month', 'group'],
        as_index=False
    )[['quantity', 'originator_quantity']].sum()
    share['originator_share'] = share.originator_quantity / share.quantity
    t6 = t6.merge(share.drop(columns='quantity'), on=['scope', 'month', 'group'])
    t6['sex_scope'] = 'all sexes; monthly source has no sex breakdown'
    save(t6, 't6_monthly_fy2024')

    # Recalculate under the alternative tablet-to-month conversions.
    sens = main.copy()
    sens.loc[sens.ingredient == 'LNG/EE', 'tablets_28days'] = 25.67
    sens.loc[(sens.ingredient == 'DRSP/EE') & (sens.regimen == 'flexible'), 'tablets_28days'] = 27.1
    sens['person_months'] = sens.quantity / sens.tablets_28days
    ts = aggregate_class(sens)
    ts['scenario'] = 'LNG/EE=25.67; DRSP/EE flexible=27.1'
    save(ts, 't8_sensitivity')

    sensitivity_additions.run(
        SOURCE,
        save,
        norm,
        num,
        masked,
        classify,
        DOSES,
        scopes,
        main,
        aggregate_class,
        log
    )
    fy2023_switch.run(a, main, save, scopes, aggregate_class, annual_tables, TABLE, log)
    log("PASS: main analysis and FY2023/FY2024 sensitivities")


if __name__ == "__main__":
    run()
