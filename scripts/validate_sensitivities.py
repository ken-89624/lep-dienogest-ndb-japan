"""Separate checks of new outputs, including direct public-source extraction.
Does not import run_all or sensitivity_additions, and never rewrites expectations.
"""
import hashlib
import re

import numpy as np
import pandas as pd
import openpyxl

from paths import ROOT as B, TABLES as T, NDB as S, INPUTS

a = pd.read_csv(T / 'long_product_age.csv')
a = a[a.population == 'main']
t9 = pd.read_csv(T / 't9_fy2024_public_expense_sensitivity.csv')
t10 = pd.read_csv(T / 't10_masking_sensitivity.csv')
# Classify public source rows by exact names in the independently reviewed main product list.
lookup = a[a.year == 2024][['drug_name', 'class', 'tablets_28days']].drop_duplicates().set_index('drug_name')
assert lookup.index.is_unique
pub = []
paths = sorted(S / f for f in INPUTS["ndb"] if f.startswith("r11_FY2024_内服_公費含む/") and "性年齢別" in f)
assert len(paths) == 2 and len(t9) == 57
for path in paths:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    it = ws.iter_rows(values_only=True)
    next(it)
    next(it)
    h = list(next(it))
    ages = list(next(it))
    name = h.index('医薬品名')
    price = h.index('薬価')
    start = next(i for i, v in enumerate(h) if v in ['女', '女性'])
    female = [i for i in range(start, len(h)) if ages[i] is not None and '歳' in str(ages[i])]
    assert len(female) == 21
    for row in it:
        if row[name] not in lookup.index:
            continue
        z = lookup.loc[row[name]]
        for i in female:
            try:
                q = float(str(row[i]).replace(',', ''))
            except(ValueError, TypeError):
                q = 0
            pub.append(dict(
                setting='院外' if '院外' in path.name else '院内',
                age=str(ages[i]).replace('～', '-').replace('〜', '-').replace('~', '-').replace(' ', ''),
                **{'class': z['class']},
                person_months=q / z.tablets_28days,
                expenditure=q * float(row[price])
            ))
    wb.close()
pub = pd.DataFrame(pub)
for _, r in t9.iterrows():
    z = pub if r.scope == 'combined' else pub[pub.setting == r.scope]
    main = a[a.year == 2024]
    main = main if r.scope == 'combined' else main[main.setting == r.scope]

    def calc(z):
        by = z.groupby('class').person_months.sum()
        cl = r['class']
        if r.metric == 'person_months':
            return by[cl]
        if r.metric == 'share_all':
            return by[cl] / by.sum()
        if r.metric == 'share_LEP_DNG05':
            return by[cl] / (by.LEP + by['DNG0.5'])
        if r.metric == 'mean_cost_28days':
            return z.loc[z['class'] == cl, 'expenditure'].sum() / by[cl]
        b = z[z.age == r.age].groupby('class').person_months.sum()
        return b['DNG0.5'] / (b.LEP + b['DNG0.5'])
    assert np.isclose(calc(z), r.including_public), r
    assert np.isclose(calc(main), r.main_excluding_public), r
    assert np.isclose(r.including_public - r.main_excluding_public, r.difference), r
for _, r in t10.iterrows():
    z = a[(a.year == r.year) & (a.age == r.age)]
    z = z if r.scope == 'combined' else z[z.setting == r.scope]
    by = {}
    for cl in ['LEP', 'DNG0.5']:
        v = z[z['class'] == cl]
        by[cl] = (v.quantity / v.tablets_28days).sum(), (v.masked * 999 / v.tablets_28days).sum()
    l, lm = by['LEP']
    d, dm = by['DNG0.5']
    corners = [(d + x) / (d + x + l + y) for x in [0, dm] for y in [0, lm] if d + x + l + y]
    assert np.isclose(min(corners), r.lower_share) and np.isclose(max(corners), r.upper_share)
    assert np.isclose(100 * (max(corners) - min(corners)), r.width_pp)
    assert r.lower_share <= r.zero_share + 1e-12 <= r.upper_share + 1e-12
assert len(t10) == 11 * 3 * 9
assert set(t10.age) == {f'{x}-{x+4}歳' for x in range(10, 55, 5)}
qc = pd.read_csv(T / 'qc_price_basis.csv')
for y, b in qc[~ qc.source.str.contains('r12_')].groupby('year'):
    assert set(b.price_basis) == {'unspecified' if y <= 2015 else 'start_of_period' if y <= 2019 else 'post_change'}
for _, r in pd.read_csv(T / 'source_manifest_public_expense.csv').iterrows():
    assert hashlib.sha256((S / r.file).read_bytes()).hexdigest() == r.sha256
# The four original independent expectations remain unchanged; source population now explicit.
code = re.sub(r"\s+", "", (B / "scripts/run_all.py").read_text(encoding="utf-8"))
for token in [
    'abs(v-47794629)<=1',
    "('DNG0.5','10-14歳',1064578)",
    "('DNG0.5','45-49歳',7222239)",
    "('LEP','20-24歳',33502297)"
]:
    assert token in code, token
assert "q.population=='fy2023_public_included'" in code
assert "a.population=='fy2023_public_included'" in code
print('PASS: t9 direct-source checks; t10 four corners (297 rows); A1 basis; public hashes; four original expectations retained')


def check_fixed_schedule(products, costs):
    """Reproduce the separate all-fixed scenario from the main product rows."""
    for year in (2023, 2024):
        lep = products[(products.year == year) & (products['class'] == 'LEP')].copy()
        dng = products[(products.year == year) & (products['class'] == 'DNG0.5')]
        flexible = (lep.ingredient == 'DRSP/EE') & (lep.regimen == 'flexible')
        assert flexible.any() and (lep.loc[flexible, 'tablets_28days'] == 28).all()
        lep.loc[flexible, 'tablets_28days'] = 24
        lep['fixed_months'] = lep.quantity / lep.tablets_28days
        share = 100 * dng.person_months.sum() / (dng.person_months.sum() + lep.fixed_months.sum())
        original = costs.loc[
            (costs.year == year) & (costs.scope == 'combined')
            & (costs.ingredient == 'all') & (costs.regimen == 'all')
        ].set_index('class')
        for flag, field in [(None, 'copay_30pct'), (0, 'originator_copay_30pct'), (1, 'generic_copay_30pct')]:
            subset = lep if flag is None else lep[lep.generic == flag]
            revised = 0.30 * subset.expenditure.sum() / subset.fixed_months.sum()
            baseline = original.loc['LEP', field]
            comparator = original.loc['DNG0.5', field]
            assert np.sign(revised - comparator) == np.sign(baseline - comparator), (year, field)
            if flag is None:
                if year == 2024:
                    assert round(share, 2) == 13.67 and round(revised) == 942
                print(f"FY{year} all-fixed scenario: DNG 0.5 mg share {share:.2f}%, LEP JPY {revised:.0f}")
    print("PASS: fixed-schedule sensitivity and six class comparisons.")


check_fixed_schedule(a, pd.read_csv(T / 't4_cost.csv'))
